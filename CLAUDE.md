# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Telluris est un RPG médiéval-fantastique jouable en navigateur. Backend FastAPI servant des templates Jinja2 ; base CouchDB. Pas de framework JS — tout l'interactif est du **JS vanilla embarqué dans les templates**.

## Running the app

```bash
docker compose up
```

FastAPI sur `http://localhost:8000`, CouchDB sur `http://localhost:5984`. Les dépendances (apt + pip) sont installées dans l'image par le **`Dockerfile`** (`build: .` du compose, code monté en volume, `command` = uvicorn seul), depuis **`requirements.txt`** (versions FIGÉES) — dont `piper-tts` et `ffmpeg` (audio du lore ; voix française téléchargée au premier ▶ Lire).

`.env` — ⚠️ **`SECRET_KEY` et `COUCHDB_PASSWORD` obligatoires** : FastAPI refuse de démarrer sans eux (les replis de `db/config.py` sont publics). CORS : seule l'origine `APP_BASE_URL` est admise (aucune sans elle). Courriel sortant (réinitialisation du mot de passe) : `SMTP_HOST` · `SMTP_PORT` · `SMTP_USER` · `SMTP_PASSWORD` · `SMTP_FROM` · `SMTP_SSL` · `SMTP_STARTTLS`, et `APP_BASE_URL` (origine des liens envoyés — à défaut l'en-tête `Host`, que le client choisit). Sans `SMTP_HOST`, le lien de réinitialisation est écrit dans le journal du serveur au lieu d'être posté. `GITHUB_TOKEN` (contenu + pull requests en écriture) : PR du dump ouverte ET fusionnée dans `main` depuis `/admin/exports` — sans lui, push avec les identifiants git du conteneur et lien « compare » à ouvrir à la main.

**Carte 🖥 Serveur de `/admin`** : ⬇ mise à jour de la branche courante sur son amont, ⟳ redémarrage de FastAPI (re-exec du process, même conteneur). Exige `git` dans l'image (apt-get du `Dockerfile`) ; git tourne sous l'identité du **propriétaire du dépôt**, jamais root. ⚠️ Une NOUVELLE dépendance pip, ou une version changée dans `requirements.txt`, exige toujours de reconstruire l'image (`docker compose up -d --build`) ; un dépôt privé, des identifiants git dans le conteneur. Détail : compétence **telluris-admin-tools**.

⚠️ **`TRUST_PROXY_HOPS`** (défaut `0`) — nombre de proxies de confiance devant l'app. À `0`, les plafonds par IP (sceau oublié, connexion, inscription) comptent `request.client.host` : **derrière un reverse-proxy, c'est le proxy**, donc tous les joueurs partagent un seul seau. À `N`, le Nième maillon en partant de la FIN de `X-Forwarded-For` (les précédents viennent du client et s'inventent).

## Running tests

```bash
python -m pytest tests/            # logique Python pure, aucune dépendance base — SANS les `lent` (pytest.ini)
python -m pytest tests/ -m ""      # toute la suite, `lent` compris (vrai corpus du lore, vrais dépôts git)
node dev/check_js.js               # syntaxe du JS inline des templates ET de templates/scripts/*.js
node dev/test_<x>_client.js        # EXÉCUTION du JS client, sans dépendance, code 1 en échec
```

Harnais : `vocation` · `slots` · `resize` · `deplacement` · `voies` · `zones_effet` · `lot_lieux` · `lieu_form` · `donjon_form` · `connexions` · `dialogues` · `portes` · `guilde` · `gestion_lieux` · `jetons` · `vue_combat` · `saut` · `charge_magie` · `proprietes` · `graphe_recettes` · `provocation` · `echange` · `chronologie` · `lecture_lore` · `lore` · `passages` · `traversee` · `dos` · `fiche_objet` · `sons` · `session` · `guide` · `contenants` · `sorties` · `filtres_boutique` · `capacites_texte` · `conflit` · `partage` · `colonisation` · `exigence_arme` · `defauts_zones` · `aide_editeur` · `enigmes` · `transmettre` · `livres` · `filtre_lieux` · `voies_monde` · `banc` · `transaction` · `butin_tout` · `influence` · `attente` · `matieres` · `conversation` · `bulle_fiche` · `fetes` · `cycle` · `pieges` · `carte_vocations` · `murs` · `renom` · `archives`. Méthode (extraction par nom, `runInThisContext`, globales semées), portée de chacun, collecte pytest en local : compétence **telluris-tests**.

- ⚠️ **Aucune règle de marche côté serveur** (`move_character` ne valide que les bornes) : `scripts/deplacement.js` EST la règle, `test_deplacement_client.js` son seul test.
- **Environnement local de l'agent** : Node (`C:\Program Files\nodejs\`) et Python (`C:\Python314\`) souvent **hors `PATH`** — `"/c/Program Files/nodejs/node.exe"` depuis Bash, `python -m pytest`. CouchDB injoignable en local ; Docker et l'app tournent côté utilisateur.

## Inspecting live DB values

La CouchDB live est distante, NON joignable en local. Valeurs réelles des docs : lire le dump committé **`telluris-dump-*.json`** (`{"db","exported_at","doc_count","docs":[...]}`, sans `user:*`) — grep sur `"_id": "rules:races"`. ⚠️ Le dump **téléchargé** depuis `/admin/exports` **inclut les `user:*`** (restauration à l'identique : empreintes de mot de passe, jetons `reset:*`) → les retirer avant de committer ; celui qu'écrivent les outils de `/admin/lieux` les exclut. Exports ciblés, `/admin/table`, sémantique d'écriture, caches : compétence **telluris-db**.

## Gameplay Systems

```
main.py                  # FastAPI app, page routes (/play, /combat/{id}, /reinitialisation, /admin*, /admin/simulateur, /admin/recettes-graphe,
                         #   /admin/sorts, /admin/competences, /admin/matieres, /admin/vocations, /admin/zones, /admin/lore (+ /chronologie, /encyclopedie,
                         #   /carte, /livre(.epub), /recherche), /admin/roadmap (docs/roadmap.md), /admin/personnages-recents, /admin/cartes-monde,
                         #   /admin/evenements), static mounts
routers/
  user.py                # /api/* : auth (dont sceau oublié : mot-de-passe/oubli + /reinitialiser),
                         #   character CRUD (dont renommer_personnage), movement, equip/unequip, drop/pickup, spend_xp
  combat.py              # /api/combat/* : start, get, action, collect (loot)
  zones.py               # /api/* : zones d'influence + tables de rencontres/ressources/exclusions par lieu + GET /api/items ;
                         #   /api/zones-admin/* de /admin/zones (défauts, régions, aperçu d'un lieu)
  bestiaire.py           # /admin/* : CRUD espece:* / profil:* (+ éditeur)
  quetes.py              # /api/quetes/* : board, accepter, terminer, abandonner (guilde)
  recrutement.py         # /api/recrutement/* + /api/groupe/* : board de recrues, embaucher, congedier, engager
  montures.py            # /api/montures/* : étable, acheter, relacher
  guides.py              # /api/guides/* : guides locaux d'auberge : tableau, engager, congedier, dialogue, demander
  proprietes.py          # /api/proprietes/* : offre, acheter (zone habitable), louer (auberge),
                         #   ici, occuper/quitter, vendre/abandonner, installer, embauche/engager/renvoyer,
                         #   heberger/reprendre, coffre (+transferer, vol sans gardien),
                         #   atelier/donner|reprendre|choisir, caisse/relever,
                         #   employe/vente, negociant/livres|former
  auberge.py             # /api/auberge/* : salle commune (tables, tableau d'information), nuit,
                         #   services (compagnons-joueurs : s'inscrire, retirer, engager)
  scriptorium.py         # /api/scriptorium(/ecrire) : écrit personnel (papier+encre+plume → livre)
  commande.py            # /api/commande(/devis,/passer,/relancer,/retirer,/annuler) : commande chez un artisan
  animations.py          # /admin/animations/* : scan des feuilles de sprites, liaison au contenu
  banc_test.py           # 🧪 banc de quête (admin) : /api/banc/* — personnages de test (cloner, instantané, restaurer,
                         #   jouer) ; raccourcis aller / avancer / horloge / condition / victoire ; /admin/dialogues/apercu
  pnj.py                 # /api/pnj/dialogue (+ /choix, /recherche) : dialogues PNJ + services (dont `portail` de Notre-Dame, `enseignement` d'un maître, `vente` à prix fixe) ; /api/intro/raison
  traversee.py           # /api/traversee/avancer : une case de traversée maritime (rencontre, débarquement)
  renseignement.py       # /api/renseignement/* : offre, catalogue, chercher, lire (🔎 Se renseigner)
  contenants.py          # /api/contenant (+ /ranger, /sortir) : ouvrir un contenant du sac (porteur via _acteur, hors combat)
  transmission.py        # /api/transmettre : menu ⇄ — sac / contenant / sol → tout autre emplacement du groupe
  enigmes.py             # /api/enigme (+ /action) : panneau d'énigme — le SERVEUR tranche, ouverture revérifiée à chaque requête
  archives.py            # /api/archives/* (lire, emporter, voix, blanc, blanc/sortir) : Archives akashiques — livre revérifié à la travée,
                         #   échange REJOUÉ depuis ses réponses, voix bornée à ce qui est sous les yeux
  influence.py           # /api/influence (+ /accepter, /rendre, /silence, /faveur) : antichambre d'une personnalité (lieu + intermédiaire revérifiés)
  colonisation.py        # /api/colonisation/* : charte (bureau d'un maître de guilde), site, fonder (carte d'un pays),
                         #   colons (auberge d'une cité), puis DANS l'implantation : ici, donner, feu, construire, poser,
                         #   reparer, chantier/ouvrir|financer, palier, embauche/engager/renvoyer, caisse, negociant,
                         #   defendre, taniere, rangements, guilde/*, association/*
utils/
  auth.py                # JWT d'accès + get_current_user() ; ouvrir/fermer/révoquer la session
  session.py             # session (pur + middleware) : accès 15 min, rafraîchissement 30 j OPAQUE
                         #   (`refresh:<sha256>`), ROTATION à chaque usage, grâce 30 s (requêtes
                         #   parallèles), réutilisation → famille révoquée ; `RafraichissementMiddleware`
                         #   renouvelle AVANT tout endpoint et pose `x-session: aucune` sans session
  commun.py              # petites fonctions partagées (pur) : `now_epoch`, `entier`
  characters.py          # get/selected character, sync_equipment_bonus, grant_xp,
                         #   carried_weight, charge_max_of, références d'items (item_ref_*)
  musique.py             # musique de /play (pur) : UNE seule, intro > fête en cours > taverne > `musique` du lieu, fondus dans le payload
  aide.py                # aide au démarrage de /play (pur) : chiffres RELUS (facteur d'armure, dés, monnaie) ;
                         #   texte dans `#aide-overlay`, bouton « ? » = `aide=true` de la carte, masquable par ⚙️
  fiche.py               # source unique du contenu des onglets Stats et ⚡ (bloc_fiche, derived_de, stat_caps, race_de)
  vocations.py           # changement de vocation (pur) : graphe `rules:vocations_transitions` (nouvelles), retour libre,
                         #   prix exponentiel n + k (variables de monde VOC_*), rien ne se perd, on repart aspirant (niv. 0)
  palier_vocation.py     # palier de la montée de vocation (pur) : n → n+1 exige `VOC_TALENTS_MIN` talents du niveau n
                         #   appris (compétences + sorts de l'école native), plafonné au contenu du palier
  derniers_joues.py      # /admin/personnages-recents (pur) : tri sur `dernier_jeu`, emplacement (lieu + parents, combat, mer)
  superposition_monde.py # /admin/cartes-monde (pur) : cartes de pays posées en équirectangulaire, bornes AJUSTÉES sur
                         #   les repères du doc `georef:<slug>` (édités sur la page, PUT /admin/cartes-monde/reperes),
                         #   amorce `dev/georeferencement_cartes.REPERES` (les générateurs lisent TOUJOURS le fichier),
                         #   repli sur le cadre écrit ; calque de FONDS (`FONDS`) sous les pays ; masque des cases à 0 ;
                         #   VOIES DU MONDE (`donnees_voies`, masque d'eau lu sur l'image) → outil 🛤️ de la page,
                         #   `dev/verifier_voies_monde.py` (aucun trou : cartes de pays, liens, traversées)
  lieux.py               # lieu_router, movement logic, navigation bitmask
  combat.py              # logique de combat pure (snapshots, A*, résolution, loot, finalize)
  zones.py               # géométrie des zones d'influence + tirage d'événements + resolve_profil_weights ;
                         #   CONTENU PAR DÉFAUT des zones (par région, `rules:regions`) + compléments du lieu + contenu
                         #   des placements − exclusions : ⚠️ `peupler_lieu` = SEUL lecteur de rencontres/ressources
                         #   (copie jamais sauvée), placements comparés par `cles_actives`
  sorts.py               # sorts (pur) : normalisation, composants, écoles de magie, apprentissage,
                         #   familles exclues d'une vocation, bloc `invocation`, les TROIS notions
                         #   du temps magique (incantation PA / cout_pm / maintien), seuil de
                         #   concentration, clés d'effet drain / degats_pm / cout_pv / saut / lien_vie / partage_soin / provocation / echange / vol,
                         #   FORMULES À CARACTÉRISTIQUES (`1D{Int/5}`, chokepoints `resoudre_effets` + `resoudre_temps`),
                         #   et les prédicats d'éligibilité PARTAGÉS avec les compétences
                         #   (capacite_utilisable_combat / effets_agissent_sur_cible / _exploration)
  exigence_caract.py     # exigence de CARACTÉRISTIQUE d'une compétence HORS NORME (pur) : champ `exigences` {stat: seuil},
                         #   caract BRUTE, refus d'apprendre, compétence connue INACTIVE tant que non remplie (objets exempts)
  exigence_arme.py       # exigence d'ARME d'une compétence (pur) : champ `arme` {mode cac/jet/tir/bouclier/mains_nues/
                         #   deux_armes (OU), tags (OU, sous_categorie comprise)} ; armes portées FIGÉES au snapshot,
                         #   active refusée / passive inactive sans l'arme, profil emprunté aligné
  catalogue_capacites.py # /admin/sorts (par école) et /admin/competences (par vocation) (pur) : entrées au
                         #   format du payload ⚡ de /play + doc brut ; formules gardées en texte (aucun personnage)
  carte_vocations.py     # /admin/vocations (pur) : roue des changements de vocation, itinéraire, barème RELUS (docs + VOC_*) ;
                         #   portraits `resources/icons/vocations/<id>.webp`
  catalogue_matieres.py  # /admin/matieres (pur) : matières qui APPORTENT (`fabrication.apporte`), chiffres LUS comme le
                         #   façonnage (barème compris, dés en moyenne), colonnes dérivées des données, familles de pièces
                         #   d'un tag `fabrication_*` (`commande.tags_fabrication` + `famille_piece`) ; client : tableau/
                         #   cartes triables, chaleur, nuage de points, comparateur épinglé (≤ 4)
  chronologie.py         # /admin/lore/chronologie (pur) : source docs/lore/chronologie.json, bornes (ans / entre /
                         #   rang / inconnu / ouvert / dans) → TEMPS NORMALISÉ `t` ; le client ne fait que projeter `t` ;
                         #   vue en FLEUVES (`entites` : cités/ordres, paliers de largeur, rattachement par tags
                         #   = `rattacher`), `bandeaux`, cartes d'ères ; images d'origine
  lore.py                # /admin/lore (pur) : liste blanche docs/lore + Document maître, rendu Markdown
                         #   stdlib (texte ÉCHAPPÉ avant balisage), liens .md réécrits vers leur page ;
                         #   séance = RÉCIT d'abord (`?{…}?` = proposition), puis `## 🗂 Échanges de travail` repliés
  lore_outils.py         # parcours du lore (pur) : recherche PLEIN TEXTE (sans casse ni accents), durée, entités
                         #   ÉCRITES À LA MAIN (docs/lore/entites.json : liens croisés, thèmes, illustrations,
                         #   encyclopédie, carte par lat/lon), parcours guidé (docs/lore/parcours.json), quoi de neuf
  lore_livre.py          # le lore en livre (pur) : sélection, EPUB 3 stdlib (zipfile), page imprimable → PDF
  lore_audio.py          # ▶ Lire du lore en VRAI audio (Piper local + ffmpeg) : tronçons générés en fond, cache disque
                         #   par contenu (`.cache/lore_audio/`) ; un <audio> continue écran verrouillé, repli speechSynthesis
  grimoires.py           # grimoires manquants (pur) : grimoire UNIQUE + recette de scriptorium par sort ;
                         #   règle de couverture partagée par dev/gen_grimoires.py et l'alerte de /admin
  competences.py         # compétences de vocation (pur) : passives permanentes, AURAS (passive + zone :
                         #   tout le groupe hors combat, positionnelle en combat), actives, apprentissage ;
                         #   MÊME contrat que les sorts (incantation/maintien, saut, cout_pv,
                         #   lien_vie, zones, drain) — cf. combat._lancer_capacite
  cout_pm.py             # coût en PM d'une active (pur), COMMUN compétences + sorts : base du niveau × coef de forme ×
                         #   prime de famille × moyenne des rapports montant / standard (`ECHELLE`, source aussi de
                         #   dev/gen_competences_1_10), bornée ; non évaluable ⇒ None (coût gardé)
  charge_magie.py        # charge portée → canalisation (pur) : ratio, courbe, paliers,
                         #   sensibilité d'un sort, aide à la canalisation ; DEUX charges —
                         #   la PHYSIQUE (`charge_max_of`) reste brute, seule la MAGIQUE bouge
  tresor.py              # trésor d'un étage de donjon à étages (pur) : bloc `tresor` de salle, contenu garanti +
                         #   bourse + tirage, piège probable à l'OUVERTURE (dégâts / alarme / mimique)
  pieges.py              # pièges de combat (pur) : tag `pieges_<q>_<d>` de salle, placement loin du
                         #   départ, seuils détection/désamorçage/flair, pose (`pose_piege`), XP, outils de crochetage ;
                         #   ⚠️ `combat.vue_client` SEUL filtre des pièges cachés envoyés au client
  pieges_exploration.py  # pièges HORS COMBAT (pur) : lieu tagué `pieges_<q>_<d>` + `pieges_type_<cle>`, tirés à l'entrée
                         #   (`character.pieges_lieu`), repérage par le groupe, victime au hasard (plancher 1 PV), désamorçage ;
                         #   mêmes pièges en combat sur place ; ⚠️ sa `vue_client` SEUL filtre des cachés
  murs.py                # murs dressés en combat (pur) : bloc `mur` d'un sort/compétence, segments à PV et PA, 12 à 24 rounds,
                         #   grille MURÉE lue par tout le moteur (copie rendue par `combat.get_combat_grid`)
  murs_visuels.py        # planches des murs dressés (pur, présentation) : slug de la capacité → montée / tenue / chute,
                         #   images `icons/murs/` assemblées par `dev/gen_sprites_murs.py` (CC0) ; client : scripts/murs.js
  vol.py                 # vol magique (pur) : `effets.vol`, case d'atterrissage, chute en exploration ;
                         #   combat : `_can_fly` lit `vol_magique`, chute par `combat._atterrir`
  zones_effet.py         # zones d'effet des sorts/compétences (pur) : cercle, carré, rectangle, cône, ligne ;
                         #   ancre (lanceur/cible) + orientation ; miroir scripts/zones_effet.js
  jetons.py              # jetons de taille variable (pur) : emprise LxP selon le cap, distance entre
                         #   emprises, pas avec pivot, A* ; miroir scripts/jetons.js
  parties_corps.py       # parties du corps des boss 4x3/5x4/2x5 (pur) : tête/queue/ailes/flancs DÉRIVÉES du cap,
                         #   partie frappée selon le côté (PA modulés), ailes brisées, zone depuis la tête, coup de queue
  capacites_monstre.py   # magie et capacités des monstres (pur) : tags `magie_<école>_<niv>[_<profil>]`, compétences
                         #   innées `competence:monstre_*` (passives, venin à l'impact, actives à recharge), choix de l'IA
  bruit.py               # bruit du groupe (pur) : compagnons, montures, escortés, taux de charge → position dans la
                         #   fourchette d'effectif, chance du 2ᵉ groupe, fréquence des COMBATS de zone ; nature seule, indicateur /play
  equipement_monstre.py  # équipement d'un humanoïde selon son PROFIL (pur) : niveau, rareté, rôle — tirage ET potentiel
  variantes_monstre.py   # pièce portée → VARIANTE sur mesure fabriquée au spawn (pur) : matières qui apportent, acceptées par la famille,
                         #   rareté du palier du profil, thème + région ; une variante par (espèce, pièce, palier)
  ia_monstre.py          # types d'IA (pur) : tags `ia_<type>[_<n>][_<profil>]` — déplacement / cible / fuite ; maillon faible
  debuffs_monstre.py     # debuffs d'un humanoïde selon le RÔLE et le niveau de son profil (pur) : pools, chance par niveau ;
                         #   effets `marque` (plus de dissimulation) et `anti_soin` (`combat._soin_recu`)
  renfort_monstre.py     # renfort des HAUTS profils (pur) : PA naturels et compétence active de FAMILLE par niveau
                         #   de profil (`MONSTRE_ARMURE_PROFIL_NIVEAU`, `MONSTRE_COMPETENCE_PROBA_NIVEAU`), hors `unique`
  elites.py              # affixes d'élite (titre accordé, jumeaux, vengeur, mimétique…) et phases des boss (pur) ;
                         #   appliqués par `combat.preparer_monstres` / `combat._reactions_elites`
  consommables.py        # chokepoint des buffs : sources, cumul, effets_actifs
  pouvoirs_objets.py     # pouvoirs d'un objet PORTÉ (pur) : champ item `competences` (sorts/compétences existants),
                         #   actif équipé + `restriction` BRUTE, hors vocation ; `connait` = contrôle unique d'appartenance
  artisans_legende.py    # artisans de légende (pur) : bloc `artisan_legende` d'un lieu — toute pièce APPORTÉE de ses familles, même sans
                         #   recette, épreuve + offrande ; circuit de `routers/commande` sur une COPIE du lieu, jamais sauvée
  chasse_signee.py       # trophée signé (pur) : `chasse` sur la RÉFÉRENCE d'une dépouille rare+, suit découpe et commande
  images_relais.py       # relais WebP (pur) : un doc qui cite `x.png`/`x.jpg` converti est servi par `x.webp` (mounts
                         #   `statiques.RelaisWebp`) ; ⚠️ tout test d'existence ou ouverture d'une image nommée par la DONNÉE
                         #   passe par `existe`/`chemin`, jamais `os.path.exists` ; conversion : `dev/convertir_jpg_webp.py relais`
  kit_presse.py          # ZIP des logos de /presse (pur), assemblé depuis `icons/` : fichiers relus, jamais recopiés
  images_lieu.py         # image d'un lieu tirée au sort (pur) : liste EXPLICITE `images` du lieu (jamais le dossier), tirage
                         #   à l'ENTRÉE (`image_tiree`, comme `pnj_present`), fichier absent écarté ; sinon `image`
  enigmes.py             # énigmes (pur, docs/conception_enigmes.md) : doc `enigme:*`, six familles (déduction, crans, graphe,
                         #   association, placement, réseau), état sur `character.enigmes` (résolue pour toujours), échec sans
                         #   perte, condition `enigme_resolue` (dialogue + accès), aucun indice système : commentaires des escortés
                         #   et compagnons ; ⚠️ `vue_client` SEUL filtre de la solution ; `valider_enigme` / `cycles_prerequis`
  renom.py               # renom de cité (pur) : SOMME des (cote − 50) dans la cité, jamais stocké ; paliers → verrous et prime du
                         #   tableau, courses, prix (`bonus_renom`, jamais `value`), remises, condition `renom_min` (dialogue + accès)
  archives.py            # livres des Archives akashiques (pur) : lore LU dans docs/lore/redige/01-11 (jamais recopié), brouillons et livres du
                         #   personnage dans docs/livres_des_archives.md, conditions ici ; travées du bloc `archives` d'un lieu,
                         #   réflexion après lecture (**Après** / **Réflexion**) ; `fautes()` = adresses mortes
  archives_blanc.py      # l'échange du blanc (pur) : scène = générateur rejoué depuis les réponses, vitesse de lecture, quatre décisions ;
                         #   texte = docs/dialogue_du_blanc.md, phrase à phrase (test_archives_blanc)
  influence.py           # influence politique (pur) : six opinions CACHÉES sur `character.influence[pnj:*]`, étape
                         #   et rival DÉRIVÉS, deux indices, rendement décroissant par offre, aucune usure ; offres écrites du doc
                         #   bloc `influence` d'un `pnj:*` (la personnalité) tirées par passage ; réussite par `quetes.appliquer_recompenses` (donneur + perdant)
  transmission.py        # transmettre un objet (pur) : source et cible ∈ sol / sac d'un porteur / contenant porté ;
                         #   refus (charge, place, marée, même tas) ⇒ rien ne bouge ; réf du contenant visé figée avant retrait
  sacs_groupe.py         # sacs du groupe d'un panneau de rangement à deux colonnes (pur) : porteurs, contenants,
                         #   porteur / contenant visé — coffre d'une propriété ET rangements d'une implantation
  contenants.py          # contenants (pur) : capacité sur le doc item (`contenant`), CONTENU sur la RÉFÉRENCE
                         #   (`ref.contenu`) → suit l'objet partout, ne pèse rien (physique ET magique), INERTE
                         #   pour tout autre système ; aucun contenant dans un autre ; marée en temps réel
                         #   (Sac de Manannán) ; refus de vente / don plein, vol au poids réel
  slots_actions.py       # barre d'action de combat (pur) : entrées, invariante, migration à la lecture
  animations.py          # animations de combat (pur) : découpe d'une feuille, cascade de canaux, charge `vfx`
  quetes.py              # moteur de génération de quêtes (pur) + état joueur / progression / récompenses
  atteignable.py         # cases d'un lieu joignables À PIED depuis ses entrées (pur) : règle des flèches (case 1, murs nav), jamais l'eau ni
                         #   un îlot ; lu par `chasse.case_praticable_proche` (rendez-vous d'escorte / secours, élites, cartes 🗺️, tableau)
  recherche_personne.py  # origine d'une quête (« Donnée par … ») et « Je cherche quelqu'un… » (pur) : donneur posé à
                         #   l'acceptation ou relu, réponse selon la distance (lieu / cité / pays), croquis approximatif
  espece_source.py       # SEUL passage matière → espèce (pur) : `source_espece`, puis le nom, 1ʳᵉ existante ; focus,
                         #   rang de quête, guide, 🔎, banc 🧪 — jamais recopié (verrouillé par test_espece_source)
  rang_quete.py          # rang d'une quête kill/collect/chasse DÉDUIT de la menace de sa cible (pur) ; F stocké =
                         #   non renseigné à l'affichage (`rang_affiche`), rang écrit > F prioritaire
  transport.py           # quêtes de transport (pur) : cargaison, délai, géographie, courses authorées
  accord_espece.py       # accord d'une espèce (pur) : article/contraction/pronom d'après `genre`, `pluriel`,
                         #   `nom_propre`, `h_aspire` du doc `espece:*` (posés par `dev/gen_genres_especes.py`) ;
                         #   ⚠️ jamais de « le {nom} » en dur dans un titre généré
  chasse.py              # quêtes de chasse (pur) : élite à profil élevé, rang de guilde
  donjon.py              # donjons (pur) : salles curatées, plafond de grade, commissions d'éradication ;
                         #   donjon à ÉTAGES (`mode:"etages"`) : étages reliés par des connexions, un seul combat
  arene.py               # arène rejouable (pur) : doc `arene:*` (affiches par rang, étapes des grands jeux), service PNJ `arene`, un combat
                         #   par jour de Telluris (`character.arenes`), bourse sans dépouille ; bloc `arene` du combat, JAMAIS `salle_gardee`
  combat_arrivee.py      # gardien d'un lieu explorable (pur) : bloc `combat_arrivee` → combat dès l'arrivée par connexion,
                         #   sauf mort depuis < `reapparition_min` (délai GLOBAL, doc d'état `reapparition:*`) ; sommet du Mont
  recrutement.py         # recrutement (pur) : recrues, tableau, groupe, affinités, parts, compagnie
  montures.py            # montures (pur) : étable, charge multipliée, troupeau, harnachement (slots propres) ;
                         #   le Bagage (compagnon unique, capacité fixe, se ferme au lieu de mourir)
  guides.py              # guides locaux (pur) : `rules:guides`, métiers localisés, arrhes + question, départ à la sortie de la cité, savoir, cap posé par le guide
  proprietes.py          # propriétés résidentielles (pur) : type FIGÉ, aménagements contraints
                         #   par type (`rules:proprietes`), capacités dérivées, personnel à poste,
                         #   gardien/vol, location inviolable, zones habitables peintes ;
                         #   ATELIERS : PNJ marchands employés (flux du bien, jamais de la ville ; caisse) ;
                         #   EFFETS des aménagements (`effets` / `effets_poste`) : réveil à durée NON
                         #   cumulatif, médecin, écurie (plafond conservé), bibliothèque → scriptorium par vue
  colonisation.py        # voie de colonisation (pur) : implantation fondée sur une case de pays, sept paliers, fiche de
                         #   site LUE sur la carte, lieu modèle en LIEN PUR (grille posée par `db.config.get_doc`), bâtiments
                         #   posés sous les pieds, PNJ nommés, quatre stocks, sécurité et moral DÉRIVÉS, rattrapage paresseux
                         #   (menace, santé, population), chantiers, visiteur / soutien / associé
  echanges_cite.py       # échanges des ateliers d'un bien avec CHAQUE boutique de sa cité (pur) : rattrapage
                         #   paresseux (`echanges_at`, ~1 passe/h, 48 h max), prix du PROPRIÉTAIRE, refus à la
                         #   cible, plus offrant d'abord ; achats (négociant) aux seules boutiques en surplus ;
                         #   négociant à niveau dérivé, crieur, jardins autoproduits, récoltes, `vente_cite`
  auberge.py             # tavernes (pur) : tables-chatrooms, tableau d'information, nuit
  mercenaires.py         # compagnons-JOUEURS (pur) : offre `service:*` au tableau, clone synchronisé (progression +
                         #   équipement porté, sac propre), un seul recruteur, XP/part → original par compteurs, mort = sac au sol
  scriptorium.py         # scriptorium (pur) : écrit personnel transportable + livres de contenu générés au tick d'atelier ;
                         #   planches (`recettes_planches`) dans toute la famille du scriptorium (bibliothèques comprises),
                         #   TOUJOURS une en rayon (`garnir_planche`, posée par `marche.tick_detaille`)
  recits.py              # récits historiques (pur) : plafond de TITRES distincts en rayon (`RECITS_PLAFOND`, capitale),
                         #   tenu à la fabrication et à la vente d'un atelier de propriété ; contenu : dev/gen_ouvrages_historiques.py
  livres_images.py       # images des livres (mount /livres) : image à la RACINE = planche achetable sans import (carte_… / œuvre),
                         #   SOUS-DOSSIER nommé comme un item = ses illustrations, relues dans `resolve_item_ref`
  escorte.py             # escortes (pur) : personne à retrouver, à protéger, à déposer vivante
  secours.py             # secours (pur) : aventuriers en péril autour de la cité / dans un donjon proche, 4ᵉ source
                         #   d'escorte (comptoir), périmètre DÉRIVÉ opt-out, délai, rendez-vous EN COMBAT de donjon
                         #   refus (dit, ou départ après avoir entendu) et retard sanctionnés au comptoir
  offres.py              # PLUSIEURS offres écrites par service (`offres`, pur) : vue du PNJ réduite au bloc retenu
                         #   (quête active, sinon tirée à l'entrée), épreuve de rang au seul cran du dessous ; condition `offre`
  expedition.py          # capacités MISES EN COMMUN par le groupe (pur) : membres, outil partagé, négociateur
  formation.py           # formation de combat du groupe (pur) : case relative au principal par compagnon / monture / guide,
                         #   grille impaire ≥ 3×3 qui grandit avec le groupe, tournée vers les monstres ; ignorée en EMBUSCADE
                         #   (IA du monstre de plus fort `xp_reward`) — appliquée par `combat._place_actors`
  marche.py              # prix, stocks, tick atelier, relations de lieu
  filtres_boutique.py    # entonnoir du panneau marchand (pur) : typologie d'un objet → clés de pastilles
                         #   (armure, arme, prise, magie, conso, matière, fabrication, divers), RELUE dans la donnée
  negoce.py              # négociant, « marchand pur » (pur) : achète TOUT sans recette, commission
                         #   selon la relation, rayon au-dessus d'un seuil, sinon flux, sinon cuivre
  commande.py            # commande auprès d'un artisan (pur) : DEUX capacités — prendre une
                         #   commande (DÉRIVÉ : son catalogue épuré n'est pas vide) vs
                         #   fabriquer SUR MESURE (`LIEU_CATEGORIES_FUSION` OU tag
                         #   `sur_mesure`) ; sourçage des matières (sac / réserve d'atelier /
                         #   rayon), devis, cycle de vie à statut DÉRIVÉ de l'horloge.
                         #   ⚠️ Le catalogue écarte les matières (`marche.item_commandable`,
                         #   tag `commandable` pour déroger) ; le SUR-MESURE leur reste fermé
                         #   même dérogées, ainsi qu'aux livres, documents, munitions, pièges,
                         #   vivres (`marche.est_personnalisable`, tags `personnalisable` /
                         #   `non_personnalisable`)
  fabrication.py         # variantes sur mesure (pur) : modificateurs de matière pilotés par
                         #   la DONNÉE (bloc `fabrication` d'un doc item), identité
                         #   indépendante de l'ordre des matières, item + recette déterministes
                         #   et idempotents ; la recette porte `sur_commande` (hors tick)
  focalisation.py        # 🧭 lieu (BFS) / 🎯 quête (biais probabiliste)
  activites.py           # activité du moment (pur) : ⋮ d'« Attendre un tour » — chasser / bois / cueillir / prospecter /
                         #   pierres, offre lue à la CASE (zones actives du lieu PEUPLÉ), propre au lieu, champ `activite` à part de la focalisation ;
                         #   biais combat/ressource puis famille (catégorie, sous-catégorie, tags), un seul par type, 🎯 d'abord
  renseignement.py       # 🔎 se renseigner (pur) : méthodes par vocation (`rules:renseignement`), pistes DÉRIVÉES
                         #   (rencontres/ressources + zones, donjons, rayons), jet d100 à 3 niveaux, rumeur fausse,
                         #   ouï-dire 👂 au bestiaire, note de renseignement, délai par lieu × méthode, informateur
  localisation_donjons.py # « Où se trouve ce donjon ? » (pur), gratuit en taverne et guilde : route en cases sans portails magiques,
                         #   rayon = ville la plus proche × tolérance (≥ 15 cases), entrée gardée (parents compris) tue jusqu'à la visite
  traces.py              # traces de monstres (pur) : pire menace possible à la position (pool et grades du combat
                         #   de zone), libellé de rang ; forestier du groupe ⇒ espèce + grade
  enseignes.py           # noms d'enseigne (pur) : tournures par métier × toponymes de cité
  icones_cites.py        # icône d'une cité sur la carte d'un PAYS (pur) : au barycentre de ses points de connexion,
                         #   `cite_icon_<slug>` puis `cite_<sous_categorie>_icon_<region>` (images : dev/gen_images_cites.py)
  enseignes_icones.py    # marqueur d'une connexion sur la carte de /play (pur) : famille (couleur du halo),
                         #   pictogramme et métier (« une boucherie », toast) du lieu destination
  capacites.py           # capacités d'un lieu (pur) : catalogue taverne/étable/scriptorium/recrutement/guilde
  grille_image.py        # grille de terrain ET murs nav depuis l'image d'une carte (pur) : profils
                         #   ville/forêt/catacombes (`dev/calibrer_grille_image.py`), rues lues sur
                         #   sous-cases et squelettisées (Zhang-Suen), enceinte fermée (nav, ou terrain sans murs nav), coins de
                         #   maison, passages reliant les zones → 0/1/3/5 ; profil `pays` (catégorie
                         #   pays) : `cells` toutes à 1, murs nav de la CÔTE seule (fleuves non murés)
  grille_traits.py       # grille d'une ville à l'ENCRE (pur) : rue = pixel clair et beige entre les
                         #   traits, mur nav là où un trait sépare deux cases, anneau d'enceinte = rempart ;
                         #   CLI `dev/gen_grille_traits.py`, outil ✒️ de /admin/lieux
  grille_matieres.py     # grille d'une cité PEINTE lue par MATIÈRES (pur) : pierre/toits/roche → 0, herbe/terre → 1,
                         #   eau → 5 (rivière recousue, ponts) ; enceinte DÉCLARÉE (polygone de crête) → rempart
                         #   + chemin de ronde à 0, nav SEULEMENT sur un pas qui l'enjambe ; jouabilité vérifiée par
                         #   `dev/tracer_chemins.py` (chemins voies.js entre entrées et portes)
  graphe_recettes.py     # réseau item → recette → item (pur) pour /admin/recettes-graphe ; familles
                         #   `sc:<sous_categorie>`, nœuds `absent` — règles LUES dans `marche`, jamais recopiées
  bois.py                # découpe du bois (pur) : tier suivant par essence, conservation du poids, outil
  pnj.py                 # PNJ de lieu (pur) : tirage de présence, arbre de dialogue, services
  portails.py            # portail de Notre-Dame (pur) : tableau des seuils DÉRIVÉ des liens portail du monde (nœuds
                         #   d'arrivée), tiré par tranche de l'epoch (`PORTAIL_FENETRE_MINUTES`), cristal jaune par passage
  traversee.py           # traversées maritimes (pur) : route `traversee:*`, chemin case à case, danger
                         #   par segment, embarquer/avancer/débarquer, lieu « vu du navire » pour start_combat
  calendrier.py          # calendrier de Telluris + événements des cités (pur) : une année = un mois réel (12 × 30 jours,
                         #   jour = `CALENDRIER_HEURES_PAR_JOUR` h), date CALCULÉE (aucun tick), doc `event:*` (récurrence
                         #   annees / cycle / ponctuel), condition `event` PARTAGÉE barrières + dialogues (`event_ok` :
                         #   attendu, dans_jours, enigme de l'édition), forçage banc 🧪 (`events_forces`), service PNJ
                         #   `evenements`, affiches des tavernes, routes plus sûres, auberges pleines, souvenirs ;
                         #   CYCLE JOUR / NUIT calculé (`CYCLE_NUIT_FRACTION` du jour, centré sur minuit : 20:00 → 04:00) :
                         #   `etat_journee`, condition `periode: "jour"|"nuit"` PARTAGÉE dialogues + accès + présence PNJ,
                         #   placeholders {periode}/{moment}, forçage banc 🧪 (`periode_forcee`), voile des lieux à ciel ouvert
  horaires.py            # boutiques et nuit (pur) : comptoir CLOS la nuit (achat, vente, marchandage, commandes ;
                         #   `routers/user._comptoir_ouvert`) — sauf le GUICHET (`GESTES_GUICHET` : consulter ses
                         #   commandes, retirer une pièce terminée), commerces de garde + tags `ouvert_nuit`/`ferme_nuit`,
                         #   dialogue « à la porte » : choix vente/rachat masqués et refusés (`vente`/`rachat` hors boutique :
                         #   flag `vente_close`, comptoir du lieu), négociants ouverts, réplique générique
                         #   sauf dialogue écrit pour `boutique_fermee` (courses, escortes, quêtes inchangées),
                         #   image `images_nuit` (fête > nuit > ordinaire), marqueur `ferme_nuit` grisé par cycle.js
  fetes.py               # habillage d'un lieu en fête (pur) : image de l'événement sur une VUE du lieu, musique,
                         #   ambiance tirée à l'entrée, bulle d'annonce une fois par édition, date de /play
  evenements_admin.py    # /admin/evenements (pur) : calendrier, en cours, à venir (heure réelle), manques d'un événement
  passe_muraille.py      # réglage 🧱 du menu ⚙️ de /play (pur) : lien vers une porte de rempart (PAIRE ; une connexion
                         #   interne dehors ↔ dedans, préférée, n'en a pas besoin) ⇒ case de la cité
                         #   au bout de la paire (lue dans les connexions, indécidable ⇒ pas ordinaire) ; les deux portes restent éprouvées
  acces.py               # barrière d'accès à un lieu gardée par un PNJ (pur) : conditions, laissez-passer, cycle
  intro.py               # intro narrative (pur) : démarrage, overlay, raisons, conclusion en zone sûre
  simulateur.py          # duel 1D Monte Carlo (pur) : belligérants, politique de duel, équipement d'essai
  potentiel.py           # potentiels combat/survie/support (pur) : `REGLES_POTENTIEL` = le point d'édition
  xp_monstre.py          # XP d'un monstre (paliers sur la menace du SPÉCIMEN) et prix de sa DÉPOUILLE (puissance
                         #   de cette XP × poids d'instance) ; grade sur la réf de butin (`combat.ref_de_butin`)
  motdepasse.py          # sceau oublié (pur) : jeton `reset:<empreinte>` à usage unique, cadence max
                         #   par compte (lue sur les jetons en base), règle du sceau — celle de
                         #   l'inscription AUSSI (`verifier_force`) —, corps du courriel
  courriel.py            # envoi SMTP (stdlib) ; SANS `SMTP_HOST`, le message part dans le JOURNAL
                         #   et `/auth` NE PROPOSE PAS le volet « Sceau Secret oublié ? »
  origine.py             # garde anti-CSRF (pur + middleware) : écriture venue d'un AUTRE site → 403
                         #   (`Sec-Fetch-Site`, sinon `Origin` contre `Host` / `APP_BASE_URL`) ; exempt : retour Apple
  cadence.py             # plafonds de requêtes par `seau` : sceau oublié, inscription, ÉCHECS de connexion (par IP,
                         #   et par IP × compte), messages de taverne (par personnage) — état de PROCESS (dict), ni partagé entre
                         #   workers ni conservé au redémarrage ; `TRUST_PROXY_HOPS` pour X-Forwarded-For
  xlsx.py                # writer xlsx OOXML pur stdlib (zipfile) — partagé bestiaire + export tableau admin
  lint_dialogues.py      # contrôle des arbres de dialogue (pur) — partagé CLI dev + bouton /admin
  banc_test.py           # banc de quête 🧪 (pur) : garde UNIQUE `actif` (admin ET perso `test` à lui), clone sans liens
                         #   externes + instantané, destinations (arrivée RÉELLE `_effets_arrivee`), avancer par les hooks
                         #   `maj_progress_*`, horloge = dates des quêtes VIEILLIES (rien de global), conditions forcées,
                         #   victoire puis VRAIE `finalize_combat` (sans `reapparition:*` global) ; chaque raccourci
                         #   noté 🧪 au carnet ; perso de test exclu du monde partagé (`REFUS_MONDE_PARTAGE` : vente,
                         #   compagnons-joueurs, biens, colonisation)
  apercu_dialogue.py     # aperçu pas à pas de /admin/dialogues (pur) : personnage FICTIF des cases cochées,
                         #   verdicts `pnj.condition_ok` / rendu `pnj.noeud_client`, choix masqués montrés
  dev_tools.py           # catalogue + lanceur des scripts de dev/ (liste blanche) — /admin/dev-tools,
                         #   et outils PARAMÉTRÉS (ville, lieux, spec JSON) de /admin/lieux
  serveur.py             # carte 🖥 Serveur de /admin : mise à jour `fetch` + `merge --ff-only` NON destructive
                         #   (instantané stash + refus si fichier local touché), redémarrage par re-exec d'uvicorn
db/
  config.py              # CouchDB connection, get_doc / save_doc / find_docs helpers, cache de requête ;
                         #   point unique du lien `modele` (`suivre_modele` / `sans_modele`, suivi aussi par `find_docs`) :
                         #   implantation → lieu modèle, et lieu → lieu (grille seule : espace de l'Enfer ↔ salle du gardien ;
                         #   retouche depuis l'éditeur ⇒ écrite sur le modèle après confirmation, `vers_modele`)
models/
  character_stats.py     # BaseStats, DerivedStats, EquipmentBonus, compute_derived_stats(), variables de monde
  character_document.py  # Pydantic spec d'un doc personnage (référence seule — cf. note ci-dessous)
templates/
  *.html                 # Jinja2 pages (play_town, combat, fiche perso, admin, éditeurs)
  part-*.html            # fragments partagés : {% include %} de markup OU macros paramétrées
                         #   (part-character-card, part-slot-bar-css, part-move-panel,
                         #    part-lieux-{js,css,markup} : mode Lieux partagé /admin/editor ↔ /admin/lieux,
                         #    part-auth-css : carte de parchemin partagée /auth ↔ /reinitialisation,
                         #    part-logo : macro `dragon(nom, …)` du logo animé (`icons/logo/dragon_<nom>.webp` + `_fixe` si animations réduites),
                         #    introuvable_telluris : 404 d'une NAVIGATION seule (`main.page_introuvable`, le reste garde son JSON),
                         #    part-polices : polices HÉBERGÉES (mount /polices), jamais Google Fonts,
                         #    part-defilement : barre de défilement UNIQUE, dans le <head> de CHAQUE page — n'en redéfinir aucune),
                         #    part-jeton-css : cadrage UNIQUE d'un petit jeton à portrait `.portrait-jeton` (rond, cover, calé en HAUT ; inclus par part-defilement),
                         #    part-retour-css : symbole de retour UNIQUE `.chevron-retour` « ‹ » (inclus par part-defilement), jamais ← ni ⟵)
  scripts/               # JS partagé, servi par le mount /scripts — ⚠️ toujours `{{ script_url('x.js') }}`
                         #   (URL versionnée par mtime : sinon Chrome garde l'ancien fichier en cache)
                         #   nav.js (bitmask nav) · deplacement.js (règles de marche)
                         #   voies.js (tracé des voies de l'éditeur : régions, goulots, passage)
                         #   voies_monde.js (voies du MONDE : cartes de pays + liens orientés + traversées, trous, chemin A→B ; après voies.js)
                         #   zones_effet.js (géométrie des zones d'effet : APERÇU, le serveur tranche)
                         #   jetons.js (emprise des grands jetons : portée, cases prises, dessin)
                         #   sceau_visuel.js (icône du mot de passe : /auth ↔ /reinitialisation)
                         #   deplacable.js (panneaux flottants à glisser : éditeur, 🔗 connexion ↔ pavé flottant de /play)
                         #   capacites_texte.js (texte d'un sort/compétence connu : onglet ⚡ de /play ↔ /admin/sorts, /admin/competences)
                         #   bulle_fiche.js (bulle d'aide de la fiche : origine d'une caract ET d'une dérivée, ancrée, défilante ;
                         #     détail des dérivées = `fiche.derivees_detail`, dans `derived_stats.detail`)
                         #   session.js (session morte : 401 / `x-session: aucune` → /auth ; <head> des pages connectées)
                         #   attente.js (attente du serveur : bouton cliqué `aria-busy`, barre + curseur après 250 ms ;
                         #     enveloppe fetch, <head> de /play, /combat, /auth, accueil ; sondage = en-tête `x-attente: non` ;
                         #     page en partance (`beforeunload`) : tout clic de bouton avalé jusqu'au déchargement)
                         #   partage.js (bouton `data-partager`, icône SVG sans libellé, couleur `--muted` de la page : partage natif, sinon copie de l'URL ; pages du lore)
                         #   echapper.js (`escapeHtml` : SEULE fonction d'échappement, chargée juste après session.js)
                         #   conditions_editeur.js (constructeur de conditions à menus : présence d'un PNJ ↔ choix de /admin/dialogues)
                         #   conflit.js (409 « Conflit de sauvegarde » dit en douceur : bulle unique via `showToast`, /play ↔ /combat)
                         #   colonisation.js (panneau de l'implantation : fonder, onglets Site / Population / Bâtiments / Défense)
                         #   accordeon.js (accordéon PARTAGÉ, avant colonisation.js : sections titrées d'un onglet → volets, un seul ouvert,
                         #     mémorisé par onglet, `data-alerte` ouvre d'office ; groupes triés d'une liste longue — bâtiments par type)
                         #   transmettre.js (menu contextuel ⇄ Transmettre au point du clic : remplace « Poser », le 🤝 du sol, le ⬇ des contenants ;
                         #     sacs de la fiche, fiche d'objet, panneau 👥, fenêtre 👜, colonne gauche des rangements)
                         #   enigmes.js (panneau d'énigme de /play : scène illustrée `/enigmes` + commandes parchemin/SVG ; hook `enigme` d'un choix)
                         #   archives.js (livres des rayonnages, réplique du personnage après la page, voix, échange du blanc)
                         #   influence.js (antichambre d'une personnalité : étape, indices, offres, rapport ; hook `influence` d'un choix)
                         #   sons.js (sons d'action : chokepoint `installerSonsApi` des POST, coupe-son /play ↔ /combat, musique de donjon)
                         #   lecture.js (lecture à voix haute : fonctions pures du lore ↔ ▶ Lire et images d'un livre dans la fiche d'objet de /play)
                         #   conversation.js (couche commune des dialogues de /play — PNJ, guide, intro : réplique écrite au fil
                         #     en rendu stable, fil des répliques + écho de la réponse, choix numérotés au clavier 1–9 ; ⚙️ 💬)
                         #   banc_test.js (panneau 🧪 de /play, bouton 🏆 de /combat ; part-banc-test.html, sous `{% if banc_test %}`)
                         #   cycle.js (jour / nuit : heure ☀/🌙 de l'en-tête de /play, aube 🌅 / crépuscule 🌇 visuels de /play, voile de nuit /play ↔ /combat, refait le
                         #     calcul de `calendrier.cycle_payload` sans requête ; miroir verrouillé par test_cycle_client)
  resources/sounds/      # sonothèque À PLAT (mount /sounds, URL par `urlSon`) sauf `taverne/` (musiques tirées au hasard,
                         #   sous-dossier par région de `rules:regions`) ; crédits `license.txt` affichés sur /mentions ;
                         #   détail : telluris-social-ui § Sons
  resources/             # assets statiques (characters, towns, maps, monsters, icons, pnj, sounds)
dev/
  gen_*.py               # générateurs de contenu → jsons/*_a_importer.json (catalogue : docs/catalogue_contenu.md)
  dumps.py               # dernier dump committé (`dernier_dump`, `dump_demande`) — jamais un glob recopié
  lint_dialogues.py · export_bestiaire.py · gen_grille_image.py
  retires/               # scripts à ne plus lancer (historique), hors de /admin/dev-tools : retires/README.md
  calibrer_grille_image.py
  check_js.js · test_*_client.js   # contrôle syntaxique + harnais d'exécution du JS client
tests/                   # tests purs, un fichier par système
```

## Compétences — où vit le détail

Chaque mécanique est documentée dans une compétence `.claude/skills/telluris-*` ; un renvoi « CLAUDE.md § <titre> » dans le code désigne la section homonyme de la compétence.

| Sujet | Compétence |
|---|---|
| caractéristiques, combat, dégâts, barre de slots, effets à durée, animations, simulateur | `telluris-combat` |
| bitmask `nav`, règles de marche, animation de carte/jetons, pavé partagé, mode test de déplacement | `telluris-map-movement` |
| `/admin/editor` : mode Lieux, formulaires de lieu/connexion, portes de rempart, maison de guilde, lot de lieux, voies, redimensionnement ; `/admin/lieux` et le contrat `LIEUX_HOTE` des parts partagées | `telluris-editeur-carte` |
| items, poids, marché, recettes, grandes maisons, portée des recettes, flux de cité, commande chez un artisan et variantes sur mesure, graphe des recettes | `telluris-economie` |
| quêtes (guilde, transport, chasse, escorte), PNJ et dialogues, `/admin/dialogues`, accès, donjons, intro | `telluris-quetes-pnj` |
| conception narrative : quête, série, arc, intrigue — intention, structure, choix, indices, fiche de scénario, méthode cadrage → développement | `telluris-scenarios` |
| recrutement, groupe, compagnie, contrat de mission, montures | `telluris-recrutement` |
| propriétés du joueur (achat, location, aménagements, personnel, coffre, zones habitables) | `telluris-proprietes` |
| voie de colonisation (fonder, paliers, lieux modèles, bâtiments, stocks, sécurité, moral, menace, associés) | `telluris-colonisation` |
| sorts, compétences de vocation, zones d'effet, focalisation | `telluris-magie` |
| renseignement : 🔎 où trouver une espèce/ressource, méthodes par vocation, informateur, note de renseignement, ouï-dire 👂 | `telluris-renseignement` |
| pièges (cases piégées, détection, désamorçage, pose) | `telluris-combat` § Pièges |
| journal, relations, cartes/portraits, listes scrollables, tavernes, scriptorium, toasts, sons d'action et musique | `telluris-social-ui` |
| dump, exports, `/admin/table`, écritures PUT complet, cache de requête, caches process | `telluris-db` |
| lanceur `dev/`, générateurs de contenu, variables de monde | `telluris-admin-tools` |
| harnais Node, `check_js`, collecte pytest | `telluris-tests` |
| lore : canon vs propositions (`docs/lore/`), règles d'écriture de l'Auteur, cités, PNJ, trame par rang | `telluris-lore` |
| relecture, audit et validation d'un texte de lore (huit contrôles, gravité, rapport, sources qui font foi) | `telluris-lore-quality-control` |

## Conventions transverses

Règles qui valent **partout** ; les compétences ne répètent que ce qui leur est propre.

**1. Chokepoint `_acteur(current_user, body)`** (`routers/user.py`) → `(porteur, principal)`. Sans `compagnon_id` les deux sont le même dict ; avec, le porteur est le doc `aventurier:*` ou `monture:*`. ⚠️ Ces docs **n'ont pas de `user_id`** : leur appartenance se prouve par le statut + le lien vers CE personnage (`groupe_effectif`/`montures_effectives`) → **403** sinon. Client : **`_actionBody(extra)`** injecte le `compagnon_id`. Sauvegarde **`_save_acteur`** : porteur **autoritatif d'abord** (409), le reste best-effort. ⚠️ **Toute action doit porter le `compagnon_id` de l'ACTEUR COURANT** — sans lui, `_acteur` retombe **en silence** sur le principal : il écrit le mauvais doc *et* renvoie son état, que le client affiche comme celui du compagnon. C'est la classe de bug la plus coûteuse du projet.

**2. Modules purs `utils/*`** : DB injectée (`get_doc_fn`/`save_doc_fn`/`find_docs`), **mutent sans sauver** (l'appelant persiste), testés sans base. Un helper partagé par plusieurs routers vit dans `utils/`, **jamais dans un router** — `routers/recrutement` importe `routers/user`, l'inverse créerait un cycle.

**3. Anti-exploit des buffs** : `charge_max_of`, les plafonds et coûts d'XP (`compute_stat_cap`, `compute_xp_cost`) et `restriction_satisfaite` lisent `caracteristiques_current` **BRUT**. Un buff n'ouvre jamais un plafond, n'abaisse jamais un tarif, ne débloque jamais une arme.

**4. Aucune migration de base.** Champ absent ⇒ comportement d'avant ; une forme neuve est reconstruite **À LA LECTURE** (`slots_effectifs`, `_slots_derives`, replis `.get(..., 0)` sur les snapshots). Un doc déjà en base doit toujours continuer de tourner.

**5. Péremption et vérification PARESSEUSES** — **aucun tick de fond n'existe**. Tout ce qui expire est contrôlé au passage : tableaux de quêtes et de recrues (`purger_*`), délais de course (`traiter_expirations` : `/play`, les **deux** branches de `move_character`, entrée du dialogue PNJ), départs volontaires de compagnons, laissez-passer. ⚠️ Un sort appris ne se purge JAMAIS (changement de vocation compris) : seul l'apprentissage suit la vocation courante.

**5 bis. Trois domaines de temps — toute mécanique annonce le sien.** Référence unique : l'heure réelle UTC.
- **Temps réel** (PAR DÉFAUT pour tout délai) : échéance en epoch — commandes, courses, secours, renseignement, réapparitions, portail, marée. Un réglage du calendrier ne la déplace jamais.
- **Temps du monde** (`utils/calendrier.py`) : date, période jour/nuit, fêtes, sessions du conseil des cités, validité des décisions et mandats politiques (à venir), limites « par jour de Telluris » (une nuit à l'auberge, `nuit_cite:*`). Seul ce domaine bouge avec `CALENDRIER_ORIGINE` / `CALENDRIER_HEURES_PAR_JOUR`.
- **Temps local** : PA et tours de combat, mécanismes propres à une instance.
- ⚠️ **Unité dans le nom** de toute nouvelle variable de durée : `_S`, `_MIN`, `_H` (réel), `_JOURS_TELLURIS`, `_HEURES_TELLURIS` (calendrier). Ex. `CYCLE_TRANSITION_HEURES` est en heures DE TELLURIS (1 h = 5 min réelles sur un jour de 2 h).
- ⚠️ La `_rev` CouchDB protège UN document : un traitement qui en écrit plusieurs n'est pas atomique (porteur autoritatif d'abord, le reste au mieux, convention 1) ; un traitement collectif se RÉCLAME par l'écriture d'un doc d'état avant le travail (`nuit_cite:*`).

**6. Champs transitoires du personnage** : `pnj_present`, `transport_offert`, `rang_offert`, `ressource_recoltable`, `objets_au_sol`, `pieges_lieu` (gardé, lui, jusqu'à la sortie du lieu). Tirés à l'**ENTRÉE** dans le lieu et persistés (un refresh ne re-tire pas ; ressortir/rentrer re-tire), vidés dès un déplacement réel.

**7. Porteurs vs membres.** `recrutement.porteurs_effectifs(character, get_doc)` = SOURCE UNIQUE de qui **porte** (compagnons + montures). `expedition.membres(character, get_doc)` = qui **agit** (principal EN TÊTE puis compagnons) — ⚠️ **JAMAIS de monture**. L'ordre compte : les ex æquo se départagent par « le premier gagne », et c'est le joueur qui doit gagner.

**8. Overlays de décision bloquante** (`#clauses-overlay`, `#engagement-overlay`, `#max-bonus-overlay`, `#cible-allie-overlay`…) : ⚠️ **✕ / Échap / clic sur le backdrop = ANNULER sans rien engager**. Quand un appel attend la réponse, l'annulation **résout la promesse à `null`**, sinon le lancement reste suspendu et son bouton désactivé pour toujours.

**9. XSS — on BORNE au serveur, on ÉCHAPPE au rendu.** Les nettoyages serveur (`recrutement.nettoyer_nom_compagnie`…) valident et bornent sans échapper (double échappement sinon) ; `escapeHtml` est obligatoire dès qu'une chaîne saisie part dans un template literal `innerHTML`. ⚠️ **Jamais dans un `onclick="…('${x}')"`** (`'` → `&#39;` casse la chaîne JS) : lire la valeur depuis l'`<input>` en JS. ⚠️ **Jamais pour `showToast`**, qui écrit en `textContent`.

**9 bis. Les toasts s'EMPILENT** : un appel à `showToast(msg)` = une bulle, pile plafonnée ; `{major:true}` est réservé aux moments de jeu. Détail : `telluris-social-ui`.

**10. Resync de payload.** Tout endpoint qui bouge un état **renvoie le bloc recalculé** (`slots`, `relations_lieux`, `caracts_detail`, `inventaire_payload`, `links`…). Fiche (XP, points, « 📖 Apprendre ») : bloc `fiche` (`fiche.fiche_resync`) → client `_appliquerFiche`, qui ne l'applique qu'à la fiche de SON `id`. Le client ne reconstruit jamais un état ; sans le bloc, l'onglet reste figé sur le dernier chargement de `/play` — symptôme difficile à relier à sa cause.

**11. Import et écriture de contenu.** Docs de contenu dans `jsons/*_a_importer.json`, chargés par la carte d'import de `/admin`. ⚠️ **`admin_import_bulk` et `PUT /admin/doc` font un PUT COMPLET, jamais un merge, et ne refusent rien** (`_rev` réattaché depuis la base) : un `_id` réutilisé écrase en silence, une clé absente disparaît. D'où les générateurs `dev/gen_*.py`, qui relisent le **dump** et n'injectent que le champ ajouté (régénération **idempotente**), et les formulaires d'admin qui fusionnent le doc **relu**. ⚠️ Avant de livrer un générateur : aucune collision d'`_id`, rejeu contre un export récent.

**11 bis. Label d'un nœud de connexion = le bouton lu à l'AUTRE bout** (le jeu affiche le label du nœud destination) : à Bruges, « L'arche vers Nidaros » se pose sur le nœud de **Nidaros**. Erreur répétée (25/10, 04/12) : tout test de générateur qui pose des liens appelle `tests/libelles_liens.libelles_inverses`. Détail : `telluris-editeur-carte`.

**12. Écriture de fichiers — jamais de heredoc shell.** Toujours Write/Edit : l'échappement casse sur l'Unicode, les tabulations et les apostrophes. ⚠️ **Fins de ligne MIXTES selon le fichier** (pas de `.gitattributes`) : ne jamais normaliser CRLF↔LF au passage d'une édition.

**13. Discipline de périmètre.** Implémenter exactement ce qui est demandé : pas de repli, de nouvel opérateur de condition, ni de lecture défensive depuis un autre type de doc sans demande explicite. Un mécanisme jugé nécessaire se propose et attend une réponse.

**13 bis. Avis demandé ⇒ questionnaire interactif.** Dès que l'utilisateur demande un avis, une proposition ou des choix à trancher, passer PAR DÉFAUT par l'outil de questionnaire (`AskUserQuestion`, 4 questions max par appel, enchaîner les appels), option recommandée en tête — jamais une liste de questions en prose.

**14. La suite de tests clôt la tâche.** Après toute modification du moteur, du simulateur ou d'un payload client, relancer `pytest` (et les harnais Node concernés si du JS a bougé) et annoncer le nombre de tests passés — passe par défaut, **sans les `lent`** ; `-m ""` seulement si la modif touche ce qu'ils couvrent (`utils/lore.py`, `utils/chronologie.py`, `docs/lore/`, `utils/serveur.py`) ; si le comportement change, les tests sont mis à jour dans la même passe. ⚠️ Pièges déjà pris : un `random` non contrôlé dans un test (le hasard passe par un `rand_fn`/`des_fn` injecté), un compagnon de fixture sans `caracteristiques_current`, et un test de générateur qui lit sa sortie hors `tests/vue_generee.py` (`VueGeneree`) — il casse dès l'import, le doc ayant quitté le delta. ⚠️ **Aucune valeur en dur sans justification** : une taille de catalogue, un seuil ou un compte dérivé du contenu se RELIT depuis le module (`len(enseignes.TOURNURES[…])`) — sinon enrichir le contenu casse le test, ou pire le fait passer à vide ; une constante voulue porte son commentaire.

**14 bis. ⛔ RÈGLE ABSOLUE — l'import d'un lot ne casse JAMAIS un test.** Un test qui porte sur un générateur ou un fichier à importer passe **avant comme après** l'import de son lot et l'export du dump suivant. Le dump le plus récent peut déjà contenir le lot : jamais de comparaison à lui comme à l'« avant », jamais `delta == X` ; affirmer l'état final (dump + lot), comparer l'intact au dump **privé de ce que le lot ajoute**, vérifier les deux états avant de livrer. Rappelé à plusieurs reprises par l'utilisateur (11/12 Auxerre, 16/12 fêtes). Méthode : `telluris-tests` § Tester un générateur.

**15. Vérifier le rendu après une modif template/CSS/JS**, pas seulement la relire. Pièges déjà pris : un calque `pointer-events:none` qui avale les clics d'un enfant (`telluris-combat` § Sur un ALLIÉ) ; un `const` capturé par `getElementById` avant que son markup existe (`telluris-map-movement` § mode test de déplacement) ; un sondage qui redessine un champ en cours de frappe (`telluris-social-ui` § Tavernes).

**16. Documentation compacte.** Listes courtes, pas de prose ; ne pas restituer ce que le code dit déjà ni ce qu'un test verrouille (une ligne « verrouillé par … » suffit). Le détail d'un système va dans sa compétence, pas ici.

**17. Rendu stable.** Sans action de l'utilisateur, deux rendus ou ticks successifs ne font varier aucune dimension : une taille calculée depuis une mesure du DOM est idempotente — sa propre écriture ne doit jamais relancer sa mesure (verrouillé pour le combat par `test_vue_combat_client`).

**18. Un seul fichier à importer par demande.** Quand l'utilisateur demande de générer du contenu à importer, produire **UN SEUL** `jsons/*_a_importer.json` (fusionner les générateurs/lots dans ce fichier), jamais plusieurs à charger l'un après l'autre. ⚠️ **Il ne porte QUE le delta de la demande** : les docs neufs ou modifiés qu'elle exige, comparés au dump le plus récent — jamais les docs d'une demande antérieure qu'un générateur partagé ressort aussi (filtrer sa sortie, fichier propre à la demande).

**19. Lien de téléchargement systématique.** Tout fichier à importer généré est **envoyé dans l'interface** (`SendUserFile`, `display:"attach"`) ET cité dans la réponse avec son lien GitHub brut `https://github.com/eternel7/telluris/raw/<sha>/jsons/<fichier>` (sha du commit poussé) — l'utilisateur doit pouvoir le télécharger en un clic. ⚠️ Sans commit poussé (règle 21), pas de lien GitHub : donner le chemin local et proposer le commit.

**20. `jsons/` est TEMPORAIRE — aucun test n'en dépend.** Les `*_a_importer.json` ne vivent que jusqu'à leur import, les dumps environ deux mois (nettoyage périodique par l'auteur). ⚠️ Un test ne lit **jamais** un `*_a_importer.json` (ni un dump NOMMÉ ; « le plus récent » par glob est toléré) : un contrôle de contenu à livrer (validité, collision d'`_id`, sortie conforme au générateur) se fait au lancement du générateur, pas en test ; une donnée nécessaire au moteur va **dans le test** (constante) ou, si elle est volumineuse, en copie figée sous `tests/donnees/` (ex. `proprietes.json`, 6 docs tirés d'un dump).

**21. Jamais de commit (ni de push) sans demande explicite de l'utilisateur.** Une tâche terminée, un lien de téléchargement à fournir ou une règle qui le suggère ne valent pas demande : proposer le commit en une ligne, attendre le « oui ». **Exception — session cloud** (claude.ai/code, conteneur distant) : commit et push autorisés sans demande sur une branche **autre que `main`** (la branche de développement de la session) ; jamais sur `main`.

**22. Images Gemini : toujours en mode batch.** Toute génération d'image par l'API Gemini passe par l'API batch (−50 %), via les fonctions de `dev/gen_images_magasins.py` (`soumettre_lot`, `statut_lot`, `reponses_lot`) et le modèle par défaut `MODELE_GEMINI` ; modèle de départ : `dev/gen_images_mu.py` (compter → avancer). Jamais d'appel interactif `generateContent` ni d'autre modèle (Nano Banana…) sans demande explicite de l'utilisateur pour cette génération. Annoncer le coût estimé avant de soumettre un lot. ⚠️ Dès qu'un prompt parle d'une **naine**, il écrit « **sans barbe** » (Auteur, 23/12/2026 ; `docs/prompts_images.md` § 0.2 ter).

## Core Design Patterns

### CouchDB document IDs
Pattern `type:identifier` — `user:email@example.com`, `lieu:lutecia`, `rules:races`. Personnages = `character:<user_id>_<uuid>`.

### Derived stats are never stored
`DerivedStats` recalculées par `compute_derived_stats()` à chaque requête. Ne jamais persister une valeur dérivée.

### Character document vs. Pydantic model
`models/character_document.py` = spec de référence. **Vérité = le code de création dans `routers/user.py`.** Les noms de champs diffèrent : `voc`, `sex`, `caracteristiques_standard`/`current`, `cite`.

### Capacités d'un lieu — « le type » n'est pas un champ
Résolues **à la lecture** par six prédicats `categorie == X` **OU** tag `Y` (le OU évite toute migration) : `auberge.lieu_est_taverne` · `montures.lieu_vend_montures` · `scriptorium.lieu_est_scriptorium` · `recrutement.lieu_recrute` · `recrutement.lieu_de_guilde` · `commande.lieu_fabrique_sur_mesure`. ⚠️ `utils/capacites.py` les **RECOPIE** pour l'éditeur (les importer tirerait `marche`/`expedition`/`quetes`) ; la recopie est verrouillée par `tests/test_capacites.py` — modifier un prédicat, c'est modifier les deux. ⚠️ Les catégories accordantes du sur-mesure sont **relues** dans `LIEU_CATEGORIES_FUSION` (`capacites.categories_de`, sérialisées résolues par `capacites.catalogue()`), jamais recopiées.

⚠️ **Toute capacité n'est pas de cette forme.** `commande.lieu_prend_commandes` (« cet atelier refait-il ce qu'il sait faire ? ») est **entièrement DÉRIVÉ** — son catalogue épuré des matières n'est pas vide : ni catégorie, ni tag, donc **hors de la table** — `tags_apres` ne sait poser que des tags, une case à cocher n'y donnerait rien (verrouillé par `test_prendre_une_commande_nest_pas_une_capacite_de_la_table`).

### Cache de documents
`get_doc` mémorise les préfixes de contenu (`_CACHEABLE_PREFIXES`) **par requête ET par process** (TTL, invalidé par `save_doc`/`delete_doc`)  — ainsi que les `find_docs` sur un type de contenu ; les docs d'état par requête seule, en copie profonde. Un nouveau préfixe se classe explicitement. Recettes, fusion de catégories et portée sont mémoïsées par process et vidées par `marche.reset_prix_cache()`. Détail : `telluris-db`.
