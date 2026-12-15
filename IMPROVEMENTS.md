# Idées d'amélioration

Pistes classées par thème. Pour chacune : **effort** (faible, moyen, élevé) et **impact** attendu.
Les idées réalisées décrivent ce qui a été fait, avec le commit correspondant. Les idées restantes
sont regroupées à la fin.

**Bilan : 17 idées sur 22 réalisées.** Restent les idées 4 et 6 (image et lumière) et 12 à 14 (décor).
14 nouvelles idées (23 à 36) ont été ajoutées le 14 décembre 2026.
Le 15 décembre 2026, le motion tracking a été réalisé (idée 37) et a ouvert 6 autres pistes (38 à 43).

## Image et lumière

1. **Lueur des arcs électriques (bloom)** — *fait* (`227c1be`)
   Nœud *Glare* en mode *Bloom* dans le compositeur : le flash, l'horizon et les arcs rayonnent,
   l'écume garde son modelé. Réglages `BLOOM_STRENGTH`, `BLOOM_THRESHOLD`, `BLOOM_SIZE`.

2. **Les arcs éclairent l'écume** — *fait* (`bf45b77`)
   Deux lampes ponctuelles se posent, à chaque image, sur les deux plus grands arcs, juste
   au-dessus de l'écume. Leur puissance suit la taille de l'arc et scintille. Leur position est
   calculée à la construction, sur une copie des nœuds réduite aux arcs (quelques secondes).
   Réglage `ARC_LIGHT`.

3. **Flou de mouvement** — *fait* (`28f0028`)
   Obturation d'une demi-image, centrée : la caméra, l'écume qui tourne et les embruns sont
   légèrement flous. Les arcs restent nets, car leur forme change à chaque image ; seul le
   mouvement de la caméra les étire. Rendu Eevee de 12 à 22 % plus long selon les mesures
   (`render.sh -q` le coupe). Réglage `MOTION_BLUR`.

4. **Profondeur de champ**
   Mise au point qui glisse de la Porte vers la pointe pendant l'orbite.
   Effort faible ; demande plus d'échantillons.

5. **Étalonnage** — *fait* (`4ecf7fd`)
   Après la lueur, le compositeur bleuit légèrement les tons moyens (sans relever les noirs),
   assombrit les bords de l'image et ajoute un grain fin qui change à chaque image.
   Réglages `GRADE_BLUE`, `VIGNETTE`, `GRAIN`.

6. **Version Cycles soignée**
   `render.sh -e cycles` existe, mais les réglages n'ont été pensés que pour Eevee. La brume et
   l'écume gagneraient beaucoup en Cycles, au prix d'un rendu bien plus long.
   Effort moyen.

## Animation

7. **Les battements se voient sur l'horizon** — *fait* (`02cc800`)
   À chaque « poum », une onde concentrique part du centre de l'horizon, avec une crête lumineuse
   et un creux sombre, et une bouffée d'embruns s'échappe de la tornade.
   Réglages `BEAT_RIPPLE`, `BEAT_SPRAY`, `WAVE_SPEED`.

8. **Ondulations de l'horizon après l'aspiration** — *fait* (`0450545`, puis `8eb6938`)
   Onde de choc quand le vortex rentre, puis le tourbillon se dénoue et l'horizon devient une eau
   calme parcourue de vaguelettes. La merge request n°1 a ajouté un horizon déformable : il se
   creuse vers l'arrière, revient une fois vers l'avant, puis redevient plat.
   Réglages `SLAM_RIPPLE`, `CALM_RIPPLE`, `CALM_SECONDS`, `GATE_PUSH`, `GATE_REBOUND`.

9. **Arcs pendant l'aspiration** — *fait* (`48e9d5c`)
   Les arcs sont répartis sur toute la partie encore visible de la tornade, au lieu de s'entasser
   contre la Porte, et leur bout est projeté vers l'extérieur comme un coup de fouet.

10. **Retrait en cône** — *fait* (`ebad37c`)
    Comme dans la série, la tornade rentre en dôme puis en cône : large au ras de la Porte,
    effilée vers la pointe. Réglages `CONE_BASE`, `CONE_SHAPE`.

11. **Variations** — *fait* (`18927a4`)
    Une graine unique `SEED` pilote tout l'aléatoire : lobes, embruns, brume, arcs, ondulation de
    l'axe, secousses et textures. `SEED = 0` reproduit exactement l'animation de référence.

## Décor

12. **Une vraie Porte des étoiles**
    L'anneau est un simple tore. Ajouter les chevrons, l'anneau intérieur gravé de symboles et
    la séquence de composition avant l'ouverture : l'anneau tourne et les chevrons s'allument.
    Effort élevé, impact très fort. La formation de l'horizon dure désormais 2 s, ce qui laisse
    déjà la place à une partie de cette séquence.

13. **Une salle autour**
    La Porte flotte sur fond noir, sans sol ni murs. Une rampe, des murs ou une simple brume
    de fond donneraient de l'échelle.
    Effort moyen à élevé.

14. **L'horizon éclaire la salle**
    Des reflets d'eau qui dansent sur l'anneau et, avec une salle, sur le sol (texture animée
    projetée par une lampe), surtout pendant l'horizon ouvert à la fin.
    Effort moyen, impact fort.

## Son

15. **Bande sonore** — *fait* (`14f6d9d`, puis `c794858`)
    Entièrement synthétisée par `sound.py`, sans fichier audio externe, donc sans problème de
    droits : souffle de formation, « boum » du flash, grondement et clapotis, battements, un
    grésillement par arc, aspiration, choc du retour, puis bourdonnement de la Porte ouverte.
    `render.sh -S` l'ajoute au MP4 (vidéo muette par défaut). Réglage `GATE_HUM`.
    Elle n'a été contrôlée que par spectrogramme et mesures de niveau : reste à l'écouter.

## Rendu et outils

16. **Reprise d'un rendu interrompu** — *fait* (`af0833c`)
    `render.sh -c` reprend le rendu le plus récent avec ses réglages d'origine (`reglages.env`).
    Les images déjà présentes ne sont jamais recalculées ; la dernière écrite est refaite.

17. **Estimation du temps restant** — *fait* (`e95f86e`)
    La progression affiche le temps moyen par image, le temps restant et l'heure de fin prévue.

18. **Aperçu GIF pour le README** — *fait* (`06d8743`)
    `render.sh -G` (ou `render_mini.sh -G`) produit un GIF léger de 480 px. Le README explique
    comment l'y ajouter. Reste à faire : rendre un extrait et placer le GIF en tête du README.

19. **Découper `kawoosh.py`** — *fait* (`56d529e`)
    Le script est réparti dans le paquet `vortex/` : réglages (`params.py`), minutage, tornade,
    arcs, Porte, matériaux, caméra, compositeur et assemblage. La scène construite est identique.

20. **Vérifications automatiques** — *fait* (`a8e1032`)
    `./check.sh` contrôle la scène sans rendu : durée, longueur de la tornade, cadrage, distance
    de la caméra, battements, arcs, aspiration, creux de l'horizon et lueur. Il signale une scène
    périmée par rapport aux réglages.

## Dépôt

21. **Licence** — *fait* (`0b8ade0`)
    Code sous licence MIT (fichier `LICENSE`).

22. **Images de référence** — *fait* (`085a7a4`)
    Les images de `reference/`, tirées de la série, ne sont plus versionnées : elles restent en
    local et sont ignorées par Git. Elles subsistent dans l'historique des anciens commits.

## Nouvelles idées

### Image

23. **Fond étoilé**
    Depuis la suppression du sol, la Porte flotte sur un noir uniforme. Un ciel d'étoiles très
    discret, ou une nébuleuse lointaine, donnerait de la profondeur et rendrait la rotation de la
    caméra plus lisible, car le fond défilerait derrière la Porte.
    Effort faible, impact moyen.

24. **Effets d'objectif au flash**
    Une aberration chromatique (franges colorées sur les bords) et des reflets d'objectif, actifs
    seulement pendant le flash et le retour du vortex. Tout se fait dans le compositeur.
    Effort faible, impact moyen ; à doser pour ne pas faire « effet de démo ».

25. **Onde de choc visible**
    Une distorsion de l'image, comme de l'air chaud, qui part de la Porte au jaillissement et au
    retour du vortex. Elle donnerait de la force aux deux chocs, déjà marqués par le son et les
    secousses.
    Effort moyen, impact fort.

26. **Écume translucide**
    La lumière interne du vortex pourrait traverser les bords fins de l'écume (diffusion sous la
    surface), comme de l'eau lumineuse. Le coût de rendu est à mesurer avant de l'adopter.
    Effort moyen, impact moyen.

### Animation

27. **Fermeture de la Porte**
    La vidéo s'arrête sur l'horizon ouvert. Une fermeture compléterait l'histoire : l'horizon se
    rétracte vers le bord de l'anneau, dernier éclair, puis l'anneau redevient sombre. La vidéo
    s'allongerait de 2 à 3 s.
    Effort moyen, impact fort.

28. **Les arcs touchent l'horizon**
    Quand un arc de l'anneau atteint l'horizon, il ferait naître une petite onde à cet endroit,
    comme les battements font naître des ondes au centre.
    Effort moyen, impact moyen.

29. **Vitesse d'orbite variable**
    La rotation de 160° est régulière. Elle pourrait ralentir quand la caméra passe devant la
    tornade, le moment le plus spectaculaire, et accélérer sur les profils.
    Effort faible.

### Son

30. **Son qui suit la caméra**
    Avec l'orbite de 160°, la tornade passe d'un côté à l'autre de l'image. Le son pourrait la
    suivre en stéréo : la Porte et la tornade se déplaceraient de gauche à droite à l'oreille.
    Effort faible, impact fort au casque.

31. **Réverbération de salle**
    Une réverbération synthétique, calculée dans `sound.py`, donnerait l'impression d'un grand
    espace autour de la Porte, sans fichier audio externe.
    Effort faible.

32. **Vérification automatique du son**
    Comme `check.sh` pour l'image : contrôler l'absence de clics et de saturation, et les niveaux
    de chaque moment, après chaque changement de `sound.py`.
    Effort faible.

### Rendu et outils

33. **Cache de la tornade pour les aperçus**
    En petite résolution, le recalcul de la scène (2,5 à 3,8 s mesurés par image) pèse plus que
    le rendu lui-même. Enregistrer une fois la géométrie de la tornade sur le disque (*bake*)
    rendrait `render_mini.sh` nettement plus rapide. Il faudrait refaire le cache après chaque
    changement de réglage, et prévoir de la place sur le disque.
    Effort moyen, très utile pour les essais.

34. **Rendu partagé entre plusieurs machines**
    `render.sh -f` permet déjà de rendre une plage d'images. Un petit script qui découpe
    l'animation en morceaux, puis rassemble les images et encode la vidéo, permettrait de répartir
    un rendu complet sur plusieurs ordinateurs.
    Effort faible.

35. **Formats pour les réseaux sociaux**
    Grâce à l'orbite, la Porte reste au centre de l'image : un recadrage carré ou vertical (9:16)
    est possible. De profil, la tornade s'étend sur le côté et serait coupée : il faudrait
    reculer la caméra pour ces formats.
    Effort faible.

36. **GIF en tête du README**
    L'option `-G` existe déjà (idée 18) : reste à rendre un extrait, à ajouter le GIF au dépôt et
    à l'afficher en haut du README.
    Effort faible, impact fort sur la page GitHub.

### Incrustation dans une vidéo filmée

37. **Motion tracking** — *fait* (`0afce43`)
    Le kawoosh sort d'une maquette de Porte filmée au téléphone, caméra en mouvement. `suivi.sh`
    suit des points fixes dans la vidéo, reconstruit la caméra (0,6 pixel d'erreur moyenne sur
    1099 images) et place la Porte d'après ses chevrons. La tornade passe devant l'anneau, la
    rampe devant l'horizon. L'horizon et les arcs éclairent la table et la rampe, la tornade y
    projette son ombre. Rendu avec `render.sh -i`. Réglages `HORIZON_W`, `FOAM_GLOW`,
    `SHADOW_SOFT`, `SHADOW_LAMP`, `LIGHT_GAIN`, `ROOM_FLASH`.
    Contrôlé sur des images fixes seulement : reste à vérifier le mouvement sur un aperçu animé.

38. **Taille de la tornade adaptée à la vidéo**
    De face, la tornade cache presque toute la Porte. Une longueur et une largeur propres à
    l'incrustation laisseraient voir la maquette, sans toucher à la scène normale.
    Effort faible, impact fort.

39. **Lumière sur toute la pièce**
    Seules la table, la rampe et la maquette reçoivent la lumière du kawoosh ; le reste s'éclaircit
    uniformément pendant le flash. Placer grossièrement les murs et les meubles en 3D ferait
    baisser la lumière avec la distance.
    Effort moyen, impact moyen.

40. **Même grain et même netteté que la vidéo**
    L'image du téléphone est bruitée et un peu molle ; le kawoosh est plus propre. Mesurer le
    grain et la netteté de la vidéo, puis les appliquer au kawoosh, fondrait mieux les deux.
    Effort faible, impact moyen.

41. **Chevrons qui s'allument**
    Sur la maquette filmée, une lueur orange s'allumerait chevron après chevron avant l'ouverture.
    Leur position en 3D est déjà connue, et l'extrait peut commencer plus tôt dans la vidéo.
    Effort moyen, impact fort.

42. **Réaction de la pièce**
    Le rideau bouge, l'image tremble au jaillissement, quelques gouttes restent sur la table. Le
    tremblement est simple à faire ; le rideau demande de déformer la vidéo.
    Effort faible à élevé selon l'effet.

43. **Relevé des chevrons sans toucher au code**
    Pour une autre vidéo, il faut noter à la main, dans les scripts, la pointe des chevrons, la
    rampe et la table. Cliquer ces points dans Blender, ou lire un petit fichier par vidéo,
    rendrait `suivi.sh` réutilisable directement.
    Effort moyen, très utile pour d'autres vidéos.

## Réalisé en dehors de cette liste

- **Horizon déformable et impulsion unique**, par la merge request n°1 (`8eb6938`).
- **Vidéo de 20 s** (`4ddf1f1`, puis raccourcie) : formation de 2 s, 11 s à taille maximale avec
  7 battements, 2,5 s d'horizon ouvert à la fin. Réglages `FORM_SECONDS`, `HOLD_SECONDS`, `OPEN_SECONDS`.
- **Caméra animée réactivée** (`af13330`), après son passage en plan fixe par la merge request n°1,
  puis rotation de 160° autour de la Porte sur toute la vidéo, en la visant toujours.
- **Micro-crépitements** : de minuscules éclairs de 15 à 40 cm, d'une seule image, qui fourmillent
  sur l'écume et le bord de l'anneau, avec un léger fourmillement aigu dans la bande sonore.
  Les grands arcs restent identiques. Réglage `MICRO_ARC_RATE`.

## Par où continuer

| Idée | Effort | Impact |
|---|---|---|
| 38. Taille de la tornade adaptée à la vidéo | faible | fort |
| 36. GIF en tête du README | faible | fort sur la page GitHub |
| 30. Son qui suit la caméra | faible | fort au casque |
| 23. Fond étoilé | faible | moyen |
| 33. Cache de la tornade pour les aperçus | moyen | très utile pour les essais |
| 41. Chevrons qui s'allument (vidéo filmée) | moyen | fort |
| 27. Fermeture de la Porte | moyen | fort |
| 25. Onde de choc visible | moyen | fort |
| 14. L'horizon éclaire la salle | moyen | fort |
| 13. Une salle autour | moyen à élevé | fort |
| 12. Vraie Porte des étoiles | élevé | très fort |
