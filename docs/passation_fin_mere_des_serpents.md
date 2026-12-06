# Passation — fin de « La mère des serpents » devant la porte (29/11/2026)

À lire AVANT de toucher à Ana, à la chambre du sceau, à Échidna ou à la musique de `/play`.
Tout ce qui suit est verrouillé par des tests : `python -m pytest tests/test_quetes_de_mu.py tests/test_musique.py`.

## 1. Ce qui a changé

### Quête (100 % donnée, générée)
| Avant | Maintenant |
|---|---|
| Échidna confie l'écaille → remise à Ana **à l'Institut**, un seul nœud de texte | Transport vers **`lieu:chambre_du_sceau`** (`duree` 30 j : sans elle, un transport écrit expire en 1 h) |
| Ana tenait `services.transport` (livre/incomplet) à l'Institut | Ana (Institut) n'a PLUS de transport ; elle offre l'**escorte** `quete:ana_jusqu_a_la_porte` (choix `ecaille_porte`, nœuds `porte_01`, `porte_02`, `porte_accepte`) |
| — | Voix d'Ana pendant l'escorte : `pnj:ana_hereheretue_escorte` (`voix_protege`) |
| — | À la porte, 3 PNJ neufs, présents **pendant le transport seulement** : `pnj:ana_hereheretue_porte` (+ escorte réussie), `pnj:echidna_porte`, `pnj:aelis_de_montfaucon_porte` |
| — | Énigme `reseau` **`enigme:passage_de_cerbere`** (l'écaille = la pierre d'ancrage) |
| — | Salle **`lieu:combat_devant_la_porte_scellee`** + `donjon:devant_la_porte_scellee` (2 Naga + 1 murène, grade 4-5), ouverte par Ana-porte (`services.acces`) |
| — | « Poser l'écaille sur le seuil » (`transport_a_livrer` + `acces_libere`) → nœuds `passage_01..04` = quête réussie ; Échidna-porte remet la copie du relevé (`don`) |
| — | Répliques APRÈS : Hemi (`porte_respire`), Aélis au fare (`fresques_chien`) |

Présences retouchées (clauses d'accès, PAS de ET dans un `ou` → deux `ou` liés par le ET de la liste) :
- Ana à l'Institut : absente pendant l'escorte et le passage (`ANA_A_L_INSTITUT`).
- Échidna dans l'antre, Aélis au fare : absentes pendant le transport.
- Salle de combat de l'antre : la clause `cible: lieu:institut_de_mu` est devenue `cible: lieu:chambre_du_sceau`.

### Code (moteur)
- **`utils/musique.py`** (neuf, pur) : `musique_de_page(intro, taverne, lieu)` → UNE musique par page, priorité intro > taverne > `musique` du doc lieu ; le payload porte `fondu`, `fondu_sortie`, `intro`.
- **`main.py`** : contexte `page_musique` (remplace `intro_musique` / `taverne_musique`).
- **`play_town_telluris.html`** : `const PAGE_MUSIQUE`, `var _musiqueFonduSortie` (ex-`_taverneFonduSortie`) ; le template ne CHOISIT plus rien.
- Musiques de lieu : antre `Iwan Gabovitch - Dark Ambience Loop.ogg`, chambre `Mystical Theme.mp3` (champ `musique` du doc `lieu:*`).

## 2. Où vit la vérité — ne jamais éditer le JSON à la main

- **Source unique** : `dev/gen_quetes_de_mu.py`, § « 5 bis. La fin de la parole, devant la porte ».
  - `fin_de_la_parole(docs)` applique `FIN_PAROLE_RETOUCHES` (retouches IDEMPOTENTES de docs relus) + `fin_parole_neufs()`.
  - Appelée par `generer()` du générateur complet ET par **`dev/gen_fin_mere_des_serpents.py`** (delta relu du dump).
- **Fichier à importer** : `jsons/fin_mere_des_serpents_a_importer.json` = SORTIE de :
  ```
  python dev/gen_fin_mere_des_serpents.py [--personnage character:…]
  ```
  `--personnage` ajoute un personnage remis juste après la parole (Zora Scarmouche pour le test). ⚠️ Sans l'option, le fichier ne contient plus le personnage.

## 3. Changer l'image d'Ana devant la porte — la bonne façon

Il y a DEUX images distinctes, ne pas les confondre :

| Image | Où | Sert à |
|---|---|---|
| Portrait du dialogue ET de la présence d'Ana à la porte | `PORTRAITS[ANA_PORTE]` (≈ l. 300, `pnj/…`) | `ana_porte()` (`portrait` du doc PNJ) et l'entrée `pnj[]` de la chambre (`_presence` → `present()` lit `PORTRAITS`) |
| Ana à l'Institut, en escorte (carte 👥, voix) | `PORTRAITS[ANA]`, `PORTRAITS[ANA_ESCORTE]` | **à ne pas toucher** pour la porte |

État actuel (vérifié) : `PORTRAITS[ANA_PORTE] = "architecte_elfe_f_porte_du_sceau01.webp"`, fichier présent dans `templates/resources/pnj/`. C'est EXACTEMENT le bon levier. Ensuite :
1. Relancer `python dev/gen_fin_mere_des_serpents.py --personnage <id>` (régénère le fichier d'import).
2. `python -m pytest tests/test_quetes_de_mu.py` (vérifie notamment que le portrait existe sur disque).

Une image de LIEU différente quand Ana est là (comme Milo à l'auberge) : clé `image` sur l'entrée `pnj[]`, image dans `towns/`. La poser dans `_fin_chambre`, après `_presence(...)` (même modèle que `portrait=`), JAMAIS sur `doc["image"]` de la chambre (elle resterait après le départ d'Ana).

## 4. Ce qui casse mes modifications (pièges constatés ou probables)

- ❌ **Retirer `reste_la_visite` des trois présences de la chambre** (`_fin_chambre`) : leur condition est « transport en cours » ; « Poser l'écaille » livre le transport, le serveur repasse la condition à chaque clic → « Regarder » répond « Personne à qui parler ici » et le relevé d'Échidna (après la quête) devient inobtenable (constaté le 29/11).
- ❌ **Aller de l'antre droit à la chambre après `--personnage`** : le personnage est remis APRÈS la parole, escorte effacée ; le transport vise la chambre, mais Ana n'y paraît qu'escorte réussie → passer d'abord par l'Institut (choix `ecaille_porte`). Personnage déjà à la chambre sans escorte : le replacer à l'Institut (`lieu`, `position`, `pnj_present` sur `pnj:ana_hereheretue`), rien d'autre.
- ❌ **Réimporter un ancien fichier** (`quetes_de_mu_a_importer.json`, un export d'Ana / d'Échidna / de la chambre antérieur au 29/11) : PUT complet → l'écaille repart à l'Institut, Ana perd l'escorte, les présences disparaissent.
- ❌ **Éditer `jsons/fin_mere_des_serpents_a_importer.json` à la main** : écrasé au prochain lancement du générateur ; corriger le générateur.
- ❌ **Remettre la remise de l'écaille à l'Institut** (choix `ecaille`, nœuds `ecaille_livree` / `ecaille_absente`, `services.transport` d'Ana) : `_fin_ana` les RETIRE exprès.
- ❌ **Mettre l'image de la porte dans `PORTRAITS[ANA]`** : change Ana partout (Institut, escorte, confiance).
- ❌ **Changer un id** (`ANA_PORTE`, `E_PASSAGE`, `COMBAT_PORTE`, `Q_ESCORTE_ANA`, `Q_PAROLE`) : les conditions sont fail-closed, le choix disparaît sans erreur.
- ❌ **Écrire `quete_active: {id: …}` dans une présence / un `acces` / une énigme** : ce vocabulaire ne connaît que `types` + `cible` (sous-filtre `id` ignoré = PERMISSIF). Les dialogues, eux, acceptent `id`.
- ❌ **Ajouter un ET dans un `ou`** : une clause = un dict d'UNE clé ; voir `ANA_A_L_INSTITUT` (De Morgan).
- ❌ **Rejouer `gen_quetes_de_mu.py` en pensant que c'est sans risque** : il réécrit DE ZÉRO plusieurs PNJ (cf. `docs/catalogue_contenu.md` § Les quêtes de Mu) ; pour la porte, préférer le delta `gen_fin_mere_des_serpents.py`.
- ❌ **Réintroduire `intro_musique` / `taverne_musique` / `lieu_musique`** dans `main.py` ou le template : un seul `page_musique`, choisi par `utils/musique.py`.
- ⚠️ La carte de combat de la porte est **PROVISOIRE** (celle de l'antre) : `IMAGE_COMBAT_PORTE` + `grille_antre` dans `CARTES_COMBAT`. La remplacer = changer les deux, puis relancer le test de grille d'un seul tenant.

## 5. Vérifier avant de rendre la main

```
python dev/gen_fin_mere_des_serpents.py --personnage character:user:…_797cf945-fd8b-4ae2-b138-a9e293e1b566
python -m pytest tests/test_quetes_de_mu.py tests/test_musique.py
python -m pytest tests/
node dev/check_js.js
```
Échec connu, sans rapport : `test_missions_rang_b_a_lutecia.py::test_le_cristal_jaune_ne_vient_que_des_coffres_de_donjon` (le dump du 29/11 contient une nouvelle source de cristal jaune, `lieu:siege_d_enmebulugga_de_mu`).

Doc des systèmes : `docs/catalogue_contenu.md` (§ Les quêtes de Mu, puce « Fin de la parole DEVANT LA PORTE »), compétence `telluris-social-ui` (§ Sons, musique de la page).
