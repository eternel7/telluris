# Plan — page cadre : la musique ne se coupe plus au rechargement

**Statut** : plan seul (19/12/2026), rien de codé. À décider par l'Auteur.

## 1. Le problème

Tout changement de lieu recharge `/play` en entier : un déplacement, l'arrivée d'une traversée, un portail, l'embarquement, `colonisation.js`, `banc_test.js`. `/play` ↔ `/combat/{id}` change aussi de page. La musique appartient à la page : elle meurt avec elle.

Aujourd'hui (`templates/scripts/sons.js`), il y a deux palliatifs :
- au départ d'un lieu, un fondu sortant (`attenuerMusique`, `fondu_sortie`) ;
- à l'arrivée, une reprise à la même seconde (`MUSIQUE_REPRISE_CLE` en `sessionStorage`), pour un morceau unique seulement. Une liste de taverne repart sur un autre morceau.

On entend donc toujours une coupure, et la taverne change de morceau à chaque entrée.

## 2. Le principe

Une page **cadre** `/jeu` ne se recharge jamais. Elle contient une seule `<iframe>`, en plein écran, sans bordure, et c'est elle qui tient le lecteur de musique.

- `/play` et `/combat/{id}` se chargent **dans l'iframe** et s'y rechargent exactement comme aujourd'hui.
- Dans l'iframe, la page de jeu **demande** au cadre la musique de la scène, au lieu de la jouer elle-même.
- Le cadre compare cette demande avec ce qui joue déjà :
  - **même musique** ⇒ il ne fait rien, et le morceau continue sans coupure ;
  - **autre musique** ⇒ fondu enchaîné ;
  - **aucune** ⇒ fondu de sortie.
- Ouvertes seules (sans cadre), les pages gardent leur comportement d'aujourd'hui : le repli est le code actuel.

Le cadre et l'iframe ont la même origine. La page de jeu appelle donc directement `window.top`, sans `postMessage` ni contournement.

⚠️ L'objet `Audio` doit être **créé par le cadre** (`new top.Audio`, ou en appelant une fonction du cadre). Un élément audio créé par le document de l'iframe s'arrête quand ce document est déchargé.

## 3. Décisions à prendre (proposées)

| # | Question | Proposition |
|---|---|---|
| 1 | Comment entre-t-on dans le cadre ? | **Auto-encadrement** : `/play` ou `/combat` chargé en page principale redirige vers `/jeu?p=<chemin>` (`location.replace`). Tous les chemins existants vers `/play` (lien de l'accueil, `RedirectResponse`, banc 🧪, fin de combat) marchent sans retouche. |
| 2 | Échappatoire | `?seul=1` sur `/play` ou `/combat` : pas d'auto-encadrement (débogage, comparaison). |
| 3 | Sons d'action (porte, pas, coffre…) | Joués aussi par le cadre : le bruit de porte ne sera plus coupé net par le rechargement (commentaire de `moveTo`). |
| 4 | Fondu de sortie au clic (`_musiqueFonduSortie`) | Supprimé dans le cadre : on ne connaît la musique d'arrivée qu'une fois la nouvelle page chargée ; c'est elle qui décide (garder, enchaîner, éteindre). Conservé hors cadre. |
| 5 | Taverne (liste de lecture) | Revenir dans la même taverne, ou passer d'une taverne de la même région à une autre qui a la même liste, **garde le morceau en cours**. |

## 4. Étapes

### Étape 1 — la page cadre
- Route `GET /jeu` dans `main.py` (connectée, même garde que `/play`). Template `templates/jeu_cadre.html` : `<head>` avec `session.js` et `sons.js` ; `<body>` sans marge, fond de la couleur du jeu ; une `<iframe id="jeu" src="{{ p }}">` en `position: fixed; inset: 0; width: 100%; height: 100dvh; border: 0`.
- `p` est **validé au serveur** : un chemin interne qui commence par `/play` ou `/combat/`, sinon `/play` (pas de redirection ouverte, pas de page d'admin dans le cadre).
- Attributs de l'iframe : `allow="autoplay; fullscreen"`.

### Étape 2 — le lecteur dans le cadre (`sons.js`)
- Rendre `sons.js` **conscient du cadre** :
  - `_cadre()` renvoie `window.top` si `window.top !== window`, que la page parente est même origine et qu'elle expose `__cadreTelluris` ; sinon `null`.
  - `demarrerMusique`, `arreterMusique`, `attenuerMusique`, `retablirMusique`, `basculerMusique`, `musiqueCoupee`, `jouerSonUi` : avec un cadre ⇒ appel de la même fonction **dans le cadre** ; sans cadre ⇒ code actuel.
- Nouvelle fonction pure `memeMusique(enCours, demande)`, exportée pour le harnais :
  - même `fichier` ⇒ vrai ;
  - pour deux listes, même ensemble de `fichiers` ⇒ vrai ;
  - sinon faux.
- Dans le cadre, `demarrerMusique(m)` :
  - `memeMusique` ⇒ on ajuste le volume en douceur si `m.volume` a changé, puis rien d'autre ;
  - sinon fondu enchaîné : `_rampe` de l'ancien vers 0, puis le nouveau avec son `fondu` entrant.
- Nouvel appel **`musiqueDeLaScene(m)`** : la page déclare toujours sa musique, **`null` compris** (aujourd'hui `/play` n'appelle rien quand `PAGE_MUSIQUE` est nul). `null` ⇒ fondu de sortie dans le cadre.
- La reprise par `sessionStorage` reste pour le mode sans cadre ; inutile dans le cadre (rien ne s'interrompt).
- Blocage de lecture faute de geste : dans le cadre, l'écoute `pointerdown` / `keydown` se pose **aussi sur le document de l'iframe**, à chaque chargement, car le cadre ne reçoit jamais le clic.

### Étape 3 — brancher les pages de jeu
- `play_town_telluris.html` (≈ l. 7400) :
  - remplacer `demarrerMusique(PAGE_MUSIQUE)` par `musiqueDeLaScene(PAGE_MUSIQUE)` ;
  - dans `moveTo`, ne lancer le fondu au clic (`attenuerMusique`) que **hors cadre** ;
  - le menu 🎵 (`basculerMusiqueMenu`) passe par le cadre.
- `combat_telluris.html` : `demarrerMusique(MUSIQUE)` (l. 5843) devient `musiqueDeLaScene(MUSIQUE)` ; `arreterMusique(1500)` en fin de combat passe par le cadre ; bouton 🔊/🎵 (l. 3668) idem.
- Auto-encadrement (décision 1) : petit script en tête de `/play` et `/combat`. Si `window.top === window` et qu'il n'y a pas `?seul=1`, alors `location.replace('/jeu?p=' + encodeURIComponent(location.pathname + location.search))`. Il s'exécute **avant** tout le reste, pour éviter qu'une première musique ne démarre puis ne soit coupée.

### Étape 4 — sortir du cadre quand il le faut
- `session.js` : session morte ⇒ `window.top.location.href = '/auth'` (sinon `/auth` s'afficherait dans l'iframe).
- `/play` : la déconnexion (`window.location.href = '/'`, l. 5809) et `/embleme` (l. 5804) passent par `window.top.location`.
- Tout lien vers une page hors jeu (accueil, `/admin*`, lore, mentions) : `target="_top"`. Un garde-fou dans le cadre complète : à chaque `load` de l'iframe, si son chemin ne commence ni par `/play` ni par `/combat/`, le cadre se remplace par cette page (`top.location.replace`).

### Étape 5 — adresse, titre, clavier
- À chaque `load` de l'iframe, le cadre fait `history.replaceState(null, '', '/jeu?p=' + chemin)` et `document.title = iframe.contentDocument.title`. Un F5 recharge donc le cadre sur la bonne page, et l'onglet porte le bon titre.
- Le cadre donne le focus à l'iframe à chaque `load` (`iframe.focus()` puis `contentWindow.focus()`) : raccourcis clavier (choix de dialogue 1–9, flèches du pavé, Échap des overlays) actifs sans clic.
- `replaceState` et non `pushState` : le bouton Précédent ne remonte pas les lieux un par un (comportement d'aujourd'hui, où chaque rechargement est un `reload`).

### Étape 6 — le clignotement (facultatif, peu coûteux)
- Fond du cadre = fond du jeu : le blanc entre deux pages disparaît.
- Fondu de l'iframe : `opacity: 0` sur `beforeunload` de la page (l'enveloppe `attente.js` le connaît déjà), retour à 1 au `load`. Le changement de lieu devient un fondu au noir.

## 5. Cas à vérifier

- **Combat** : `/play` → `/combat` → `/play`, avec la musique de donjon puis celle du lieu ; fin de combat (fondu puis jingle de victoire ou défaite).
- **Taverne** : entrer, sortir, rentrer ; même liste ⇒ même morceau.
- **Fête** : musique de la fête dans ses lieux, puis sortie vers un lieu sans musique (fondu de sortie).
- **Intro** : sa musique, puis `arreterMusique(2500)` à la conclusion.
- **Musique coupée** (🎵 éteint) : rien ne joue, partout ; la réactiver joue la musique de la scène courante.
- **Premier chargement sans geste** : la musique démarre au premier clic dans le jeu.
- **Session expirée** : `/auth` occupe tout l'onglet.
- **F5 dans le cadre, lien partagé `/play`, `?seul=1`** : chacun arrive au bon endroit.
- **Mobile** (si tu joues sur téléphone) : hauteur `100dvh`, barre d'adresse, rotation, plein écran, écran verrouillé (la musique continue, comme le ▶ Lire du lore).
- **Deux onglets** : chacun son cadre, sa musique ; rien de partagé à part `localStorage` (coupe-son), comme aujourd'hui.

## 6. Tests

- `dev/test_sons_client.js` (harnais existant) :
  - `memeMusique` (morceau, liste, volume, null) ;
  - délégation au cadre : un faux `window.top` exposant `__cadreTelluris` reçoit les appels, et sans lui, le code actuel joue ;
  - `musiqueDeLaScene(null)` ⇒ fondu de sortie.
- Nouveau harnais `dev/test_cadre_client.js` : validation de `p` côté client (chemins admis), synchronisation de l'adresse et du titre, garde-fou « page hors jeu ⇒ sortie du cadre ».
- `tests/` : la route `/jeu` (chemin `p` validé : `/play`, `/combat/x` admis ; `//evil`, `/admin`, URL absolue ⇒ `/play`).
- `node dev/check_js.js` et la suite pytest.

## 7. Ce que ça ne règle pas

- Le rechargement lui-même (clignotement, adouci par l'étape 6 ; remise à zéro de l'écran, du défilement et des panneaux ouverts) : c'est la « solution B », zéro rechargement par requêtes, beaucoup plus lourde (plusieurs longues sessions, gros risque de régression).
- Les pages hors jeu (accueil, admin, lore) restent hors du cadre : la musique s'y arrête, comme aujourd'hui.

## 8. Effort

- Code : une session de travail. Étapes 1 à 5 obligatoires, étape 6 facultative.
- Vérification en jeu : de ton côté, avec la liste du § 5. Ni la base ni les appareils ne sont joignables depuis ici.
