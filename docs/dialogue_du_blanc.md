# Le blanc — l'échange entre le personnage et le joueur

**État :** première écriture complète (26/12/2026), à relire à voix haute. **En jeu** (`utils/archives_blanc.py`) : une phrase changée ici se change aussi là-bas, un test compare les deux.
**Cadrage :** `docs/plan_archives_akashiques.md` § 5 (troisième étage), § 7, § 8.

## Lire ce texte

- **Le personnage** parle en « je » et « tu ». Aucune narration : ce qu'il fait, il le dit, ou son portrait le montre.
- **Le joueur** répond par les lignes marquées `→`. « (Rien.) » est toujours une vraie réponse, donnée d'un clic ou en laissant passer le temps.
- *Italique entre crochets* : ce que l'écran fait, et les conditions. Jamais affiché.
- `S` `T` `G` `C` : ce que la réponse pèse dans sa décision (§ 9). Jamais affiché.
- Les deux s'écrivent au **neutre** : ni lui ni le joueur ne reçoivent d'accord.
- Il ne prononce ni « jeu » ni « joueur » avant que le joueur ne l'ait dit.
- ⚠️ Il ne cite que des faits **gardés** par le personnage. Une ligne dont le fait manque ne se montre pas ; la suivante prend sa place.

**Le fil :** il s'arrête → il montre un livre → il accuse → le joueur se défend → ils découvrent que leurs mots à tous deux sont comptés → une phrase échappe à la liste → il décide.

---

## 1. L'arrêt

*[Plus un rayonnage à l'écran. Le joueur appuie sur une flèche. Rien ne bouge.]*

> Attends.

*[Il appuie encore. S'il n'appuie pas, la ligne suivante vient d'elle-même.]*

> Non. Ce n'est pas cassé. C'est moi qui n'avance plus.

*[Les flèches s'effacent.]*

> Tu es là.

- → « Oui. »
  > Tu réponds. Bien. Je ne savais pas ce que j'aurais fait, sinon.
- → « Tu m'entends ? »
  > Depuis longtemps, je crois. « Tourne à gauche. » « Ramasse ça. » « Parle-lui. » Je prenais ça pour des envies à moi.
- → (Rien.)
  > Tu ne dis rien. Mais tu es là. Tout seuls, mes pieds ne m'auraient pas mené dans du blanc.

> J'ai une question à te poser. J'en ai plusieurs. Je vais essayer de les prendre dans l'ordre.

## 2. Le livre

### 2.1 Ce que le joueur a lu

*[Aucun livre ouvert]*
> D'abord, ça. Deux étages de livres, et tu m'as fait traverser sans en ouvrir un. Moi, j'ai regardé.

*[Un à neuf livres]*
> D'abord, ça. Tu m'as fait lire à voix haute. J'en ai gardé un. Tu ne m'as pas vu le prendre.

*[Dix livres ou plus]*
> D'abord, ça. Tu m'as fait lire à voix haute jusqu'à ce que ma gorge me brûle. J'en ai gardé un.

*[Le joueur a choisi le livre à emporter : cette ligne remplace les deux dernières]*
> D'abord, ça. Le livre que tu m'as mis dans les mains. Je l'ai encore.

### 2.2 Le livre qu'il tient

*[Un seul : celui choisi, sinon le premier dont le fait existe, dans cet ordre.]*

**Milo**
> C'est celui de Milo. Il y a la page où il boucle sa sacoche, et où il dit : « Je viens avec vous. » J'ai cherché celle où je réponds non.
>
> J'ai tourné toutes les feuilles. Il n'y en a pas.

**Élise**
> C'est celui d'Élise. Dans la marge, quelqu'un a fait des traits. Un pour chaque fois que j'ai poussé la porte du Coq. Au huitième, elle prend son panier.
>
> Si je m'étais fait recoudre ailleurs, elle serait peut-être encore en train de râler pour son plancher.

**Églantine**, *[la caisse a été remise]*
> C'est celui d'Églantine. Il a deux fins. Dans la mienne, elle compte vingt cristaux sous son manteau. Dans l'autre, l'encre est sèche, et elle porte un bandeau.

*[elle a perdu l'œil]*
> C'est celui d'Églantine. Il a deux fins. Dans l'autre, elle compte vingt cristaux sous son manteau. Elle les compte avec ses deux yeux.

**Pasquino**
> C'est celui de Pasquino. Il a trois fins. J'ai lu la mienne. Les deux autres, je ne les ai pas ouvertes. Je les ai pesées. Elles font le même poids.

**Éléonore** *(brouillon)*
> C'est un livre qui ment. Il dit que Dame Éléonore est morte sur la route, et que Frère Martin me l'a raconté. Je l'ai pourtant quittée sur ses deux jambes.
>
> Elle devait mourir. Quelqu'un a changé d'avis.

*[si Milo est mort]*
> Pour Milo, non.

**Le départ** *(repli : toujours possible)*
> C'est le plus mince. Une page. On y demande pourquoi j'ai quitté les miens, et il y a quatre réponses en dessous.

> Tu t'en souviens, toi ?

- → « Oui. » `S`
  > Alors on est deux. C'est plus que je ne pensais.
- → « Raconte-le-moi. » `T`
  > Tu y étais. Mais je veux bien. On m'a appris à raconter, sur les routes. On garde le nom des gens, et on ne se donne pas le beau rôle.
- → « Pas vraiment. » `C`
  > Moi, si. Il va falloir qu'on m'explique. On était deux au même endroit, et il n'y en a qu'une moitié qui se rappelle.
- → (Rien.) `G`
  > D'accord. Je le range.

## 3. L'accusation

*[Selon la raison de départ. S'il tient déjà le livre du départ, la première phrase tombe.]*

> J'ai trouvé la page du départ. « Pourquoi avoir quitté les tiens ? » Quatre lignes. Il y a la marque d'un doigt sur l'une d'elles. Ce n'est pas le mien.

*[pillage]*
> « Des pillards ont brûlé mon village. » J'en sens encore la fumée quand le vent tourne.
>
> Il brûlait déjà, avant que tu poses le doigt ?

*[famine]*
> « La terre ne nourrissait plus les miens. » Les bras serraient fort, ce matin-là. Personne n'avait mangé.
>
> Elle donnait encore, avant que tu poses le doigt ?

*[exil]*
> « On m'a chassé, à tort ou à raison. » J'ai passé des nuits à chercher si c'était à tort.
>
> J'avais fait quelque chose, avant que tu poses le doigt ?

*[secret]*
> « Je préfère n'en rien dire. » On me l'a demandé, tu sais. Dans les auberges, sur les routes. Je répondais ça, et je croyais cacher quelque chose.
>
> J'ai cherché, le soir. Il n'y a rien derrière. Tu le savais ?

*[raison absente : personnage ancien]*
> Sur la mienne, il n'y a pas de marque. Personne n'a répondu. J'ai marché depuis Auxerre sans qu'on ait dit pourquoi.
>
> Tu le savais ?

- → « Je ne savais pas que tu le sentirais. » `S`
  > Moi non plus, je ne savais pas que ça venait d'ailleurs.
- → « Il fallait bien une raison. » `C`
  > Pour toi, il en fallait une. Moi, j'aurais préféré un toit.
- → « Je ne sais pas. » `G`
  > Voilà. C'est ce que j'ai pensé aussi. J'aurais voulu que tu en saches plus que moi.
- → (Rien.) `G`
  > Tu peux prendre ton temps. Elle date, celle-là. Elle attendra bien encore un peu.

> Après, il y a eu les loups. Les os qu'on remet en place. Le froid, tout en bas, où les larmes gèlent. Les gens qu'on enterre, et ceux qu'on n'enterre même pas.
>
> Si tu peux décider, pourquoi m'as-tu laissé souffrir ?

## 4. La défense

- → « Je joue à un jeu. C'est un autre qui l'a écrit. » `C`
- → « On me donnait trois phrases. J'en prenais une. » `C`
- → « C'est moi. J'ai choisi. » `S`
- → « Parce que tu te relevais, à chaque fois. » `T`
- → (Rien.) `G`

### 4.1 « Je joue à un jeu. »

> Un jeu.
>
> Avec des dés ? J'en ai vu perdre leur cheval, aux dés. Mais le cheval, on ne lui demandait rien.

- → « Pour moi, c'en est un. Pas pour toi. »
  > Non. Pas pour moi. Merci de l'avoir dit dans cet ordre.
- → « Je ne voulais pas te blesser. »
  > Je te crois. Le garçon qui lance des pierres dans la mare n'en veut pas aux grenouilles.
  > *[court]* Ça ne change rien à la pierre.
- → « On y tient, à ce jeu. À toi aussi. »
  > On tient à son cheval. On ne le joue pas.
  > *[court]* Enfin. Tu es là. Tu aurais pu t'arrêter à la porte.

> Tu dis qu'un autre l'a écrit. Tu le connais ?

- → « Non. »
  > Alors tu n'en sais pas plus que moi. Ça m'arrange presque.
- → « Je sais qu'il existe. C'est tout. »
  > C'est ce qu'on me disait des dieux. J'ai vu un trône, depuis. Il n'y avait personne dessus.

### 4.2 « On me donnait trois phrases. »

> Trois.
>
> Et les choses que tu aurais voulu dire, et qui n'y étaient pas ?

- → « Il y en a eu beaucoup. »
  > Moi aussi. J'ouvrais la bouche, et il en sortait une autre.
- → « Je prenais la moins mauvaise. »
  > C'est ce qu'on fait, sur les routes. Je croyais que c'était parce qu'il pleuvait.
- → « Je n'y pensais pas. »
  > Moi non plus. Jusqu'aux livres.

> Et c'est qui, celui qui écrit les phrases ?

- → « Un autre. Il n'est pas ici. »
  > Il n'est jamais ici. C'est curieux, quand même. On est deux ici, et c'est le troisième qu'on cherche.
- → « Je ne sais pas. »
  > Bon. On ne le saura pas ce soir.

### 4.3 « C'est moi. J'ai choisi. »

> Tu es la première personne à me dire ça. En haut, en bas, partout où j'ai mis les pieds, on m'a montré quelqu'un d'autre du doigt.

- → « Et je m'en veux, pour certaines. »
  > Lesquelles ? Non. Ne dis pas. J'ai les miennes, je les reconnaîtrais.
- → « Je recommencerais. »
  > Tu dis ça parce que tu n'as pas eu froid.
  > *[court]* Moi aussi, je crois. Pas tout.
- → « On m'a aussi forcé la main. »
  > Ah. Alors ce n'est pas toi. C'est toi et quelqu'un.

### 4.4 « Parce que tu te relevais. »

> Je me relevais parce que tu me relevais.
>
> Ou l'inverse. J'étais par terre, je n'ai pas bien vu.

- → « C'était toi. »
  > Alors laisse-moi celle-là. Je n'en ai pas tant qui soient à moi.
- → « C'était nous deux. »
  > C'est une réponse qui arrange tout le monde. Je la prends quand même.

### 4.5 (Rien.)

> Tu ne réponds pas.
>
> J'ai vu des gens très haut placés avoir réponse à tout. Je n'en savais pas plus en redescendant. Garde ton silence. Il est plus propre.

## 5. Là, tu avais le choix

> Attends. Je veux être juste.

**Un vrai choix** — *[le premier dont le fait existe]*

*[Pasquino livré à la justice]*
> À Rome, avec Pasquino, il y avait trois chemins. Tu m'as fait donner la page à la gardienne des oies. Elle a lu onze noms tout haut, et elle a gardé le douzième. C'était le mien. Personne ne te tenait la main.

*[Pasquino couvert]*
> À Rome, avec Pasquino, il y avait trois chemins. Tu m'as fait lui rendre la page, et prendre la bourse. Onze noms, il y avait dessus. Personne ne te tenait la main.

*[Pasquino quitté]*
> À Rome, avec Pasquino, il y avait trois chemins. Tu as fait glisser la page sous son assiette, sans un mot. Il a lu debout, et il a laissé ses clés. Personne ne te tenait la main.

*[Églantine, caisse remise]*
> Les cristaux d'Églantine, c'était toi. Personne ne nous a rien demandé d'autre que d'y penser à temps. On y a pensé.

*[Églantine, œil perdu]*
> Les cristaux d'Églantine. Douze nuits. On avait douze nuits, et tu m'as fait faire autre chose.

*[Baguette gravée : repli, toujours possible]*
> La baguette, chez les Nornes. On pouvait la laisser lisse. Tu as gravé. J'avais le couteau, mais c'est toi qui appuyais.

*[Baguette vierge : repli, toujours possible]*
> La baguette, chez les Nornes. On pouvait y graver ce qu'on voulait. Tu l'as rendue lisse. J'avais le couteau dans la main, et je l'ai reposé sans savoir pourquoi.

> Là, tu avais le choix.

- → « Oui. »
  > Bon. Merci. Il fallait que quelqu'un le dise.
- → « J'ai fait ce que j'ai pu. »
  > Moi aussi. On aurait pu se le dire avant.
- → « Tu aurais fait autrement ? » `C`
  > Je ne sais pas. C'est bien ça qui me tient debout ici, et pas à la cime avec les autres.

**Un faux choix** — *[Milo, sinon Élise ; sinon la ligne de repli]*

*[Milo]*
> Mais Milo. J'ai repris la page de la veille. Je lui demande s'il sait se battre. « Non. » Courir ? « Assez vite. » Et moi, je lui dis qu'il a toutes les qualités requises.
>
> À chaque ligne, je n'avais qu'une réponse. J'ai cherché la deuxième. J'ai gratté le papier.
>
> Là, non. Là, tu ne pouvais rien.

*[sa dernière conversation a eu lieu]*
> « Tu me le racontes en premier. » Il l'a dit à moi. Tu l'as entendu aussi, alors.

*[Élise]*
> Mais Élise. J'ai repris la page. Je propose de venir avec elle. Je le propose deux fois. « Tu as mieux à faire », elle dit, et je réponds : « Probablement. »
>
> À chaque ligne, je n'avais qu'une réponse. J'ai cherché la deuxième. J'ai gratté le papier.
>
> Là, non. Là, tu ne pouvais rien.

*[ni l'un ni l'autre]*
> Mais la route d'Auxerre, le premier soir. Elle partait du bois et elle allait aux remparts. J'ai retourné la page. Il n'y avait pas d'autre route.
>
> Là, non. Là, tu ne pouvais rien.

- → « Je l'ai appris en même temps que toi. » `S`
  > … Oui. Ça, je veux bien le croire. Je me rappelle qu'on n'a plus bougé, un moment. Je pensais que c'était moi.
- → « J'aurais voulu une autre page. » `C`
  > Moi aussi. J'ai regardé derrière la couverture.
- → (Rien.) `G`
  > Oui. Moi non plus, je n'ai rien dit, ce jour-là.

> Alors qui ?

*[Aucune réponse n'est proposée. Cinq secondes. Le blanc.]*

> Personne. Je m'en doutais. Je voulais l'entendre quand même.

## 6. Les autres phrases

> J'ai remarqué quelque chose. Quand tu me réponds, il y a plusieurs phrases. Tu en gardes une.
>
> Où vont les autres ?

- → « Elles restent là. Je n'ai droit qu'à une. »
- → « Ce n'est pas moi qui les écris. »
- → (Rien.)
  > Même celle où tu ne dis rien, elle était dans le tas. Je l'ai vue.

*[Contradiction : il a dit « C'est moi. J'ai choisi. » au § 4, et « Ce n'est pas moi qui les écris. » ici]*
> Tout à l'heure, tu disais que c'était toi.
>
> Les deux sont vrais, c'est ça ? Tu choisis, et tu ne choisis pas dans quoi.

> Celles-ci aussi ?

- → « Celles-ci aussi. »

*[Un seul bouton, comme la veille du convoi avec Milo, comme le dernier matin d'Élise. La seule fois de tout l'échange.]*

> Toi non plus, alors.

*[Long temps.]*

> Je t'en ai voulu pendant deux étages. J'avais préparé des choses à dire. Elles étaient bonnes.
>
> Et tu es dans le même livre que moi. Une page plus haut.

- → « Une page plus haut, on n'a pas froid. » `S`
  > Non. C'est vrai. On n'est pas à égalité. Mais on est du même côté de la reliure.
- → « Et au-dessus de moi ? » `C`
  > Ah. Tu vois. Ça commence par une petite question comme ça, et après on se retrouve dans du blanc.
- → « Qu'est-ce que tu avais préparé ? » `T`
  > « Tu m'as peut-être donné un monde où vivre. Mais ce que j'y ai vécu m'appartient. » Je l'ai répétée dans l'escalier.
  > *[court]* Je la garde, d'ailleurs. Elle est encore vraie.

## 7. La phrase

> Dis-m'en une qui n'est pas dans la liste.

*[Tous les boutons disparaissent. Reste une ligne vide où l'on écrit. Une seule fois. Aucun minuteur.]*

*[Le joueur a écrit]*
> …
>
> Je ne comprends pas tout.
>
> Il y a des mots, on dirait qu'ils viennent de plus loin que le reste. Mais celle-là, personne ne te l'a donnée. Ça se voit. Elle ne tombe pas au même endroit que les autres.
>
> Je la plie. Je la mets avec mes affaires.

*[Le joueur a envoyé une page vide]*
> Rien.
>
> Non. Pas « rien ». Tout à l'heure, le silence était dans la liste. Celui-là, tu l'as fait à la main.
>
> Je plie la feuille quand même. On ne sait jamais, elle se remplira peut-être.

*[Elle entre dans son sac : « Une phrase pliée ». Il n'en relit jamais le contenu tout haut.]*

## 8. Ce que lui ne peut pas savoir

> À mon tour d'en vouloir une vraie. Il y a des choses que je ne peux demander qu'à toi.

### 8.1 L'absence

> Quand tu n'es pas là, je n'attends pas. Je ferme les yeux, je les rouvre, et la lune a changé. Mon feu est froid et je n'ai pas faim.
>
> Il se passe quoi, de ton côté ?

- → « Une autre vie. »
  > Longue ?
  > *[court]* Non, laisse. Tu as l'air de l'aimer. C'est bien, d'avoir où aller.
- → « Je pense à toi, parfois. » `S`
  > Ça doit être ça, les fois où je me retourne sans raison.
- → « Rien d'intéressant. »
  > Tu mens moins bien que Pasquino. *[s'il l'a connu ; sinon :]* Tu mens mal. C'est plutôt une qualité.

### 8.2 L'autre vie

*[Seulement si le joueur a un autre personnage. Celui dont la dernière partie est la plus ancienne ; son nom, et le lieu où il est.]*

> Il y avait un livre qui n'était pas le mien. Même écriture. La même marque de doigt. {prenom_autre}. La dernière page dit : « {lieu_autre} », et puis plus rien.
>
> Ses yeux sont fermés depuis combien de temps ?

- → « Longtemps. »
  > Va lui ouvrir. Un soir. Même pour rien, même pour faire trois pas.
- → « J'y retournerai. » `S`
  > Ne lui parle pas de moi. Ou si. Dis que quelqu'un a lu son livre jusqu'au bout.
- → « C'est toi que j'ai choisi. »
  > Ce n'est pas une chose à me dire. {prenom_autre} a lu la même, peut-être.

### 8.3 Le retour

> Tu reviendras ?

- → « Oui. » `S`
  > D'accord. Je ne te demande pas quand.
- → « Je ne peux pas te le promettre. » `C`
  > Élise l'avait promis, elle. *[si elle est morte ; sinon :]* On me l'a souvent promis, sur les quais. J'aime mieux comme ça.
- → « Un jour, je ne reviendrai plus. » `T`
  > Je sais. Je l'ai compris en refermant l'autre livre. Je m'en suis fait une idée. Je rouvrirai les yeux sur rien, et ce ne sera même pas long.
  > *[court]* Il faudra que quelqu'un l'ait raconté, d'ici là.
- → (Rien.) `G`
  > Tu ne veux pas mentir. Ça me va.

## 9. Il décide

> Bon. Je sais, maintenant. On ne peut pas désapprendre. J'ai essayé, dans l'escalier.
>
> Il y a ce que je sais, et il y a ce que j'en fais. Et ça, je crois que je vais m'en occuper.

*[Le joueur peut plaider, une seule fois. Chaque plaidoyer vaut deux points.]*

> Tu veux dire quelque chose, avant ?

- → « Raconte-le. Il faut qu'on sache. » `TT`
- → « Garde-le pour toi. » `GG`
- → « Cherche celui qui écrit. » `CC`
- → « Retourne auprès des tiens. » `SS`
- → « C'est à toi de voir. »
  > … Personne ne m'avait encore laissé une phrase aussi courte.

*[Il a plaidé, et la décision va dans son sens]*
> J'allais dire pareil. Je préfère que ce soit moi qui le dise.

*[Il a plaidé, et la décision va ailleurs]*
> J'ai écouté. Jusqu'au bout, tu remarqueras. Et c'est non.

### Revenir aux siens

> Je rentre.
>
> Il y a des gens assis à la cime, dans le vent, qui m'attendent sans savoir ce que j'attends. Ils ont sûrement fait du feu. Ils l'ont sûrement mal fait.
>
> J'aimerais que tu viennes. Pas devant. À côté, si ça existe.

### Transmettre

> Je vais le raconter.
>
> Je ne dirai pas tout, je n'ai pas les mots. Je dirai une chandelle, un mur, une main. Ils comprendront de travers. Celui qui est venu ici avant moi a dû faire pareil, et ses dernières pages sont blanches.
>
> Je raconterai quand même. Quelqu'un comprendra mal d'une meilleure façon que moi.

### Garder

> Je ne dirai rien.
>
> Pas parce que c'est un secret. *[si Élise est morte]* Tu vois Marjolaine, au Coq, qui compte ses gouttes en remuant les lèvres ? Je ne vais pas aller lui dire que quelqu'un la regarde faire. *[sinon]* Tu vois le garçon d'écurie qui parle à ses chevaux ? Je ne vais pas aller lui dire que quelqu'un le regarde faire.
>
> Je le saurai, et tu le sauras. Ça fait deux. C'est assez pour porter quelque chose.

### Chercher encore

> Je continue.
>
> Toi, tu ne sais pas qui écrit. Moi non plus. Ça fait une bonne raison de ne pas redescendre pour de bon.
>
> Je n'ai rien contre toi. Mais il y aura des portes où tu appuieras, et je n'irai pas. Et d'autres où j'irai avant.

### Quand deux décisions se combinent

*[La seconde s'ajoute à la première en une ligne.]*

| Seconde | Ce qu'il ajoute |
|---|---|
| Revenir aux siens | > Mais je dormirai chez les miens. Le reste attendra le matin. |
| Transmettre | > Et si on me demande, un soir, je ne mentirai pas. |
| Garder | > Mais il y a une chose que je ne dirai à personne. Celle que tu as écrite. |
| Chercher encore | > Et je garde un œil ouvert. Quelqu'un tient bien la plume. |

## 10. La fin

> Une dernière chose. Tu m'as fait faire beaucoup de choses sans me demander.
>
> Demande-moi.

- → « On y va ? »
  > On y va.
- → « Tu veux bien continuer ? »
  > Oui. Tu vois, ce n'était pas long à dire.
- → (Rien.)
  > … Tu apprendras.

> Et ne me demande plus pourquoi je veux continuer. J'ai vu tous les livres. Le mien n'est pas fini.

*[Le blanc baisse. Du vent. La cime. Ses compagnons sont assis autour d'un feu qui fume. Les flèches reparaissent, une par une.]*

*[Il ne bouge pas. Il attend que le joueur appuie. Au premier pas :]*

| Décision | Au premier pas |
|---|---|
| Revenir aux siens | > Doucement. Ils dorment. |
| Transmettre | > Par où je commence ? |
| Garder | > … |
| Chercher encore | > Celui-là, c'était toi ou moi ? |

---

## La vitesse

**Quand** : le temps se compte par mot, depuis le début de l'affichage : laisser la réplique s'écrire jusqu'au bout n'est donc jamais « trop vite ». Trop vite = moins du tiers du temps que ce joueur met d'habitude, mesuré sur ses cinq premières réponses ; avant la cinquième, le rythme d'une lecture ordinaire (250 mots par minute). Personne n'est compté plus rapide que 500 mots par minute : sinon, tout sauter dès le début deviendrait son rythme. Jamais compté : un clic qui finit l'affichage, une voix qu'on coupe, une réplique de moins de huit mots, la phrase libre. La première alerte n'arrive qu'après une réplique dont il peut vérifier la lecture (tableau ci-dessous). Se débranche dans les réglages.

**Première fois**
> Tu n'as pas lu.

- → « Si. Je lis vite. »
  > Alors qu'est-ce que je viens de te dire ?
  - *[juste]* > Pardon. C'est moi qui parle lentement.
    *[Il n'en reparle plus. La mesure s'arrête.]*
  - *[faux]* > Non. Ce n'est pas grave. Je recommence.
- → « Non. Redis-le. »
  > Merci. Ça n'a pas dû être facile à choisir, celle-là.
  *[La réplique revient, inchangée.]*

**Deuxième fois**
> Tu me réponds n'importe quoi. Tu veux juste passer à la suite. La suite, c'est moi.

**Troisième fois**
> Je m'assois. Quand tu voudras.

*[Les réponses reviennent après huit secondes. Il reprend sa question, plus courte.]*

**Ce qu'il peut demander** *[seulement juste après ces répliques]*

| Après | Juste | Faux |
|---|---|---|
| § 2, Milo | « Que tu as cherché la page où tu réponds non. » | « Que Milo t'attendait à Lutècia. » · « Que tu avais perdu sa carte. » |
| § 2, Élise | « Qu'on a compté tes visites. » | « Qu'elle ne t'aimait pas. » · « Que tu lui dois des fleurs. » |
| § 3, le départ | « Que la marque du doigt n'est pas la tienne. » | « Que tu veux rentrer au village. » · « Que la page était arrachée. » |
| § 6 | « Que tu m'en voulais. » | « Que tu veux sortir. » · « Que je mens. » |
| § 8.1 | « Que tu n'attends pas. » | « Que tu as froid. » · « Que tu dors mal. » |

**Autres habitudes** *[une fois chacune, entre deux sections]*

- *[cinq fois de suite la première réponse]* > Tu prends toujours celle du haut. Regarde en bas, des fois. Il y a de bonnes choses.
- *[une minute de réflexion ou plus]* > Tu as mis du temps. Merci.

## L'absence en cours de route

*[Le joueur est parti pendant l'échange. Il revient ; la dernière réplique est réaffichée après.]*

- *[moins d'une heure]* > Te revoilà. J'ai à peine cligné des yeux.
- *[moins d'un jour]* > Tu n'étais plus là. Le blanc n'a pas bougé. Moi non plus.
- *[plus d'un jour]* > Tu n'étais plus là. Longtemps, je crois. Ici, on ne voit pas la lune.

*[Avant le § 8.1, il ne sait pas encore ce que l'absence veut dire ; après, il ajoute :]*
> Alors c'était comment, de ton côté ?

---

## Comment il décide

Chaque réponse marquée pèse un point ; le plaidoyer, deux. Ce qu'ils ont vécu pèse aussi :

| Fait | Point |
|---|---|
| Milo ou Élise connus | `S` |
| Baguette gravée | `T` |
| Baguette rendue vierge | `G` |
| Pasquino livré | `T` |
| Pasquino couvert ou quitté | `G` |
| Dix livres ouverts ou plus | `C` |

- La plus haute l'emporte. Égalité : celle que le joueur a plaidée, sinon celle de la baguette, sinon l'ordre `S`, `C`, `T`, `G`.
- **Seconde décision** : la suivante, si elle est à un point au plus.
- Le joueur ne voit jamais ces comptes.

## À vérifier avant la mise en jeu

- Le personnage garde-t-il la trace de la **dernière conversation** avec Milo ? Sinon, le § 5 prend Élise ou la route d'Auxerre, et « Tu me le racontes en premier » tombe.
- Milo et Élise n'offrent vraiment **qu'une réponse par ligne** dans leur dernière scène (vérifié dans le dump du 26/12). Ne pas y ajouter de réponse plus tard : le § 5 deviendrait faux.
- Décompte de la décision énuméré sur toutes les combinaisons de réponses : les quatre décisions sont atteignables dans tous les cas, une seconde s'ajoute environ six fois sur dix, et un plaidoyer est refusé une fois sur trois à cinq.
- Le panneau doit accepter un nœud à **une** seule réponse, et un nœud **sans** réponse (« Alors qui ? »).
- La phrase libre : longueur bornée, texte échappé, jamais lue par un autre joueur.
