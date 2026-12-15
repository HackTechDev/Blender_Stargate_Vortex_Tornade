# Kawoosh : vortex de Porte des étoiles dans Blender

Animation procédurale du « kawoosh », le vortex instable qui jaillit d'une Porte des étoiles à
son ouverture. Toute la scène est construite en Python (`kawoosh.py` et le paquet `vortex/`) avec
Geometry Nodes : aucun modèle ni texture externe, aucune simulation à précalculer.

- Horizon qui se forme depuis le bord de l'anneau, puis flash
- Tornade d'écume avec embruns et brume
- Tornade déployée pendant 11 s, qui pulse comme un cœur qui bat (7 battements)
- Crépitements électriques sur le vortex et l'anneau, qui éclairent l'écume autour d'eux, et
  micro-crépitements : de minuscules éclairs d'une image qui fourmillent sur l'écume
- Aspiration du vortex, qui rentre en cône comme dans la série, puis dissipation de la brume
- Caméra qui tourne de 160° autour de la Porte en la visant toujours, et réagit à l'action : secousses, recul, à-coups de zoom
- Lueur (*bloom*) autour du flash, de l'horizon et des arcs
- Étalonnage « film » : dominante bleue, vignettage, grain
- Flou de mouvement sur la caméra, l'écume qui tourne et les embruns
- Retour du vortex : l'horizon se creuse vers l'arrière de la Porte, revient une fois vers l'avant,
  puis redevient plat ; seules restent les ondes à sa surface
- Bande sonore synthétisée, en option
- Incrustation dans une vidéo filmée (*motion tracking*) : le kawoosh sort d'une vraie maquette,
  éclaire la table et y projette son ombre

## Prérequis

- Blender 5.2 (développé avec la 5.2.1 LTS)
- `bash`
- `ffmpeg` : facultatif pour la scène normale (sans lui, les images ne sont pas assemblées en MP4),
  indispensable pour l'incrustation dans une vidéo

`render.sh` contient un chemin par défaut vers Blender. Pour en utiliser un autre :

```bash
export BLENDER=/chemin/vers/blender
```

## Démarrage rapide

```bash
./render_mini.sh                    # aperçu en 192×108
./render_mini.sh -p 25 -f 330-430   # aspiration et retour de l'horizon, en 480×270
./render.sh                         # rendu complet en 1920×1080
```

`kawoosh.blend` n'est pas versionné : il est créé automatiquement au premier rendu.

**Après une modification de `kawoosh.py` ou de `vortex/`, ajouter `-r`** pour reconstruire la scène. Cette option
écrase `kawoosh.blend`, y compris les changements faits à la main dans Blender.

## Options de rendu

`render_mini.sh` appelle `render.sh` avec `-p 10 -s 4 -q` ; les mêmes options sont acceptées par les deux.

| Option | Effet | Défaut (`render.sh`) |
|---|---|---|
| `-p POURCENT` | résolution, en % de 1920×1080 | 100 |
| `-s SAMPLES` | échantillons de rendu | 64 |
| `-e MOTEUR` | `eevee` ou `cycles` | `eevee` |
| `-f DÉBUT-FIN` | plage d'images | toute l'animation |
| `-o DOSSIER` | dossier de sortie | `renders/AAAAMMJJ_HHMMSS` |
| `-g TYPE` | Cycles sur GPU : `OPTIX`, `CUDA` ou `HIP` | CPU |
| `-r` | reconstruire la scène avant le rendu | non |
| `-n` | ne pas encoder la vidéo | non |
| `-c` | reprendre un rendu interrompu, avec ses réglages d'origine | non |
| `-G` | produire aussi un GIF léger (480 px, 12 i/s) | non |
| `-S` | ajouter la bande sonore à la vidéo | vidéo muette |
| `-i` | rendre le kawoosh incrusté dans la vidéo filmée | non |
| `-q` | rendu rapide : sans flou de mouvement ni ombres des lampes des arcs (environ 40 % plus rapide) | non ; oui pour `render_mini.sh` |
| `-h` | aide | |

Pendant le rendu, la progression affiche le temps moyen par image, le temps restant et l'heure
de fin prévue :

```
   image 200/479  3,2 s/image  reste 14 min 53 s  fin vers 14:20
```

Le dossier de sortie contient `frames/` (images PNG), `kawoosh.mp4`, `render.log` et
`reglages.env` (réglages du rendu).

**Reprise après une coupure** : `./render.sh -c` reprend le rendu le plus récent avec ses réglages
d'origine (`-c -o DOSSIER` pour en choisir un autre). Les images déjà présentes ne sont jamais
recalculées ; seule la dernière écrite est refaite, au cas où elle aurait été coupée.
Les aperçus de `render_mini.sh` vont dans `renders/mini_AAAAMMJJ_HHMMSS`.

### GIF d'aperçu pour ce README

Le GIF pèse environ 0,5 Mo par seconde d'animation : mieux vaut un extrait de quelques secondes.

```bash
./render_mini.sh -p 25 -G -f 40-130       # flash, jaillissement et premiers battements
mkdir -p docs && cp "$(ls -t renders/*/kawoosh.gif | head -n 1)" docs/kawoosh.gif   # le plus récent
```

Puis ajouter `![Kawoosh](docs/kawoosh.gif)` sous le titre de ce README.

Pour construire la scène sans rendu :

```bash
blender -b --python kawoosh.py
```

## Bande sonore

Avec l'option `-S`, la vidéo MP4 inclut une bande sonore **entièrement synthétisée** par `sound.py` : aucun fichier
audio externe, donc aucun problème de droits. Elle suit le minutage de `vortex/timing.py`, et les
grésillements suivent un à un les arcs électriques de la scène.

| Moment | Son |
|---|---|
| Formation de l'horizon | souffle qui monte |
| Ouverture (flash) | « boum » grave et déferlante |
| Tornade | grondement et clapotis, plus aigus quand le tourbillon accélère |
| Battements, s'ils sont activés | coups sourds « poum-poum » |
| Arcs électriques | claquement et grésillement pour chaque arc ; léger fourmillement aigu pour les micro-crépitements |
| Aspiration | souffle aspiré qui accélère, puis « gloup » |
| Retour du vortex | choc, puis grondement qui suit le creux de l'horizon |
| Horizon calme, Porte ouverte | bourdonnement grave de la Porte, qui ondule lentement, et léger scintillement d'eau |

Pour écouter le son seul, sans rendu (quelques secondes) :

```bash
blender -b kawoosh.blend --python sound.py -- kawoosh.wav
```

## Incrustation dans une vidéo filmée

Le kawoosh peut sortir d'une maquette de Porte filmée au téléphone, caméra en mouvement :

```bash
./suivi.sh MA_VIDEO.mp4 180     # suivi, caméra, scène (environ 10 min) ; 180 = image de départ
./render_mini.sh -i -p 25       # aperçu
./render.sh -i                  # rendu complet (-S pour le son)
```

| Étape | Script | Rôle |
|---|---|---|
| 1 | `suivi/1_pistes.py` | suit des points fixes d'image en image |
| 2 | `suivi/2_camera.py` | écarte les points faux, reconstruit la caméra et sa focale |
| 3 | `suivi/3_porte.py` | place la Porte en 3D à partir de ses chevrons |
| 4 | `incrustation.py` | assemble la scène : caches (anneau, rampe, table), caméra, vidéo |
| | `suivi/eclairage.py` | lumière de l'horizon et des arcs sur le décor, ombre de la tornade |

La vidéo d'origine n'est pas dans le dépôt. Elle et les images extraites restent en local
(`renders/suivi/`, ignoré par Git) ; `incrustation.blend` a besoin de ces images pour le rendu.

L'animation garde son déroulé habituel, à la cadence de la vidéo. La maquette est d'abord visible
seule pendant 1,5 s (`LEAD_SECONDS`). Avec la vidéo d'origine : 632 images à 30 images/s, soit 21 s.

### Réglages de l'incrustation

| Réglage | Valeur | Fichier | Effet |
|---|---|---|---|
| `LIGHT_GAIN` | 1.0 | `incrustation.py` | force de la lumière du kawoosh sur le décor (0 = aucune) |
| `ROOM_FLASH` | 0.10 | `incrustation.py` | éclaircissement de toute la pièce au flash |
| `LEAD_SECONDS` | 1.5 | `incrustation.py` | durée où la maquette est seule, avant l'horizon |
| `HORIZON_W` | 2600 | `suivi/eclairage.py` | puissance de la lumière de l'horizon (W) |
| `FOAM_GLOW` | 0.35 | `suivi/eclairage.py` | lumière renvoyée par l'écume autour d'elle |
| `SHADOW_SOFT` | 0.95 | `suivi/eclairage.py` | ombre diffuse sous la tornade |
| `SHADOW_LAMP` | 0.60 | `suivi/eclairage.py` | ombre portée par le plafonnier |

Après un changement de ces réglages ou de ceux de `vortex/`, reconstruire la scène (environ 3 min) ;
inutile de refaire le suivi :

```bash
blender -b --python incrustation.py -- 180      # 180 = image de départ dans la vidéo
```

`./render.sh -i -r` fait la même chose juste avant le rendu, toujours avec l'image de départ 180.

### Utiliser une autre vidéo

Plusieurs mesures sont propres à la vidéo d'origine et doivent être refaites :

- la pointe des chevrons, en pixels : `CHEVRONS`, dans `suivi/3_porte.py` ;
- les deux images de référence de la caméra, dans `suivi/2_camera.py` : prises sous des angles
  bien différents, avec assez de points communs ;
- la rampe et la table : `RAMP`, `TABLE` et `table_z`, dans `incrustation.py` ;
- la direction du plafonnier : `TO_LAMP`, dans `suivi/eclairage.py` ;
- si la vidéo n'est pas à 30 images/s, ou si `LEAD_SECONDS` change : `KAWOOSH_FPS` et
  `KAWOOSH_T_FORM` (`LEAD_SECONDS` × cadence), dans `render.sh`, pour garder le son synchronisé.

Pour un bon suivi, filmer d'une traite et sans zoomer, en se déplaçant lentement autour de la
maquette, avec un décor fixe, bien éclairé et riche en détails.

`suivi.sh` affiche l'erreur de la caméra et l'écart des chevrons. À titre de repère, la vidéo
d'origine donne 0,6 et 3,6 pixels.

**Limites** : les murs et les meubles ne reçoivent que l'éclaircissement du flash, et `check.sh` ne
contrôle que la scène normale.

## Vérifications

`./check.sh` contrôle la scène sans aucun rendu, de 30 s à 3 min selon la durée de l'animation :

- la durée correspond aux réglages : sinon, la scène est périmée et il faut ajouter `-r` ;
- la tornade suit sa courbe d'extension ;
- l'anneau et la tornade restent dans le cadre, sans que la caméra s'en approche trop ;
- les battements gonflent la tornade, quand ils sont activés ;
- les arcs crépitent à taille maximale, et jamais avant l'ouverture ;
- la tornade est entièrement rentrée après l'aspiration ;
- l'horizon se creuse de `GATE_PUSH`, puis redevient plat ;
- la lueur est active si `BLOOM_STRENGTH` est supérieur à 0.

`./check.sh -r` reconstruit d'abord la scène. Le code de sortie vaut 1 si une vérification échoue.

## Déroulé

479 images à 24 images/s, soit environ 20 s avec les réglages par défaut. L'instant indiqué est
le début de l'image.

| N° | Moment | Images | Instant | Durée |
|---|---|---|---|---|
| 1 | **Formation de l'horizon** : il apparaît au bord de l'anneau et se referme lentement vers le centre ; l'anneau crépite, souffle qui monte | 2 → 50 | 0,04 → 2,04 s | 2 s |
| 2 | **Flash** : pic de lumière, « boum » grave | 49 | 2,00 s | |
| 3 | **Jaillissement** : la tornade sort, avec un léger dépassement (108 % de sa longueur) | 50 → 69 | 2,04 → 2,83 s | 0,8 s |
| 4 | **Stabilisation** : elle revient à sa longueur normale | 69 → 77 | 2,83 → 3,17 s | 0,3 s |
| 5 | **Taille maximale, 7 battements de cœur** : la tornade gonfle et s'illumine, onde sur l'horizon et bouffée d'embruns à chaque « poum-poum » | 77 → 341 | 3,17 → 14,17 s | 11 s |
| 6 | **Aspiration** : la tornade rentre en cône en accélérant, le tourbillon s'emballe | 341 → 371 | 14,17 → 15,42 s | 1,25 s |
| 7 | **Retour du vortex** : choc, onde de choc sur l'horizon | 371 | 15,42 s | |
| 8 | **Creux de l'horizon** : il recule jusqu'à 2,5 m vers l'arrière | 371 → 377 | 15,42 → 15,67 s | 0,25 s |
| 9 | **Retour vers l'avant** : l'horizon revient jusqu'à 1 m vers l'avant | 377 → 390 | 15,67 → 16,21 s | 0,55 s |
| 10 | **Retour à plat** | 390 → 407 | 16,21 → 16,92 s | 0,7 s |
| 11 | **Horizon ouvert et calme** : la Porte reste ouverte, l'horizon ondule doucement | 419 → 479 | 17,42 → 19,92 s | 2,5 s |

Effets qui couvrent plusieurs moments :

- **Arcs électriques** : sur l'anneau dès la formation (1), sur la tornade du jaillissement à
  l'aspiration (3 à 6), puis quelques dernières décharges jusqu'à l'image 390 (16,21 s).
- **Ondes à la surface de l'horizon** : à chaque battement (5), puis de plus en plus faibles après le
  retour du vortex, de l'image 371 à environ l'image 419.

Pour changer le rythme : `FORM_SECONDS` (1, formation), `EMERGE_SECONDS` (3, jaillissement),
`HOLD_SECONDS` (5, taille maximale), `CALM_SECONDS` (8 à 10, stabilisation de l'horizon) et
`OPEN_SECONDS` (11, horizon ouvert), puis reconstruire la scène avec `-r`.

### Caméra

Pendant toute la vidéo, la caméra tourne lentement et régulièrement de 160° autour de la Porte,
en visant toujours son centre : d'un profil (10°) à l'autre (170°), en passant par la face vers
la 10e seconde. Elle s'éloigne de 4 m quand elle passe devant la Porte, car la tornade arrive alors
droit sur elle. Elle réagit aussi à l'action :

| Moments | Caméra |
|---|---|
| 2 | secousse au flash |
| 3 | recule de 1,6 m sous le souffle et vibre |
| 4 | se calme, puis revient doucement |
| 5 | léger à-coup de zoom à chaque battement |
| 6 | tremble de plus en plus pendant l'aspiration |
| 7 | choc au retour du vortex |

Pour un plan fixe, mettre à 0 `CAM_ORBIT`, `CAM_FACE_BACK`, `CAM_RECOIL`, `CAM_SHAKE` et `CAM_BEAT`.
`CAM_PULL` à 1 ajoute une attraction vers la Porte pendant l'aspiration.

## Réglages

Les principaux paramètres sont dans `vortex/params.py`.

| Réglage | Valeur | Effet |
|---|---|---|
| `FORM_SECONDS` | 2.0 | durée de formation de l'horizon, jusqu'au flash |
| `EMERGE_SECONDS` | 0.8 | durée du jaillissement |
| `HOLD_SECONDS` | 11.0 | durée à taille maximale |
| `CALM_SECONDS` | 2.0 | durée de stabilisation de l'horizon après le retour du vortex |
| `OPEN_SECONDS` | 2.5 | horizon ouvert et calme à la fin |
| `PLUME_LEN` | 9.5 | longueur du vortex (m) |
| `PLUME_WIDTH` | 1.0 | largeur du vortex |
| `SWAY` | 0.35 | ondulation de l'axe (m) |
| `SWIRL_BANDS` | 3 | nombre de spires (entier) |
| `BEAT_SECONDS` | 1.5 | durée minimale d'un battement |
| `BEAT_SWELL` | 0.13 | gonflement à chaque battement (0 = aucun) |
| `BEAT_GLOW` | 0.9 | surcroît de lumière à chaque battement (0 = aucun) |
| `ARC_RATE` | 1.0 | quantité d'arcs électriques (0 = aucun) |
| `MICRO_ARC_RATE` | 1.0 | quantité de micro-crépitements, minuscules éclairs d'une image (0 = aucun) |
| `ARC_LIGHT` | 100.0 | puissance (W) de la lumière d'un grand arc sur l'écume (0 = aucune) |
| `ARC_WIDTH` | 0.009 | épaisseur des arcs (m) |
| `GATE_HUM` | 1.0 | volume du bourdonnement de la Porte ouverte, à la fin (0 = aucun) |
| `SEED` | 0 | graine de tout l'aléatoire : un autre entier donne une autre prise |
| `CAM_ANGLE` | 10.0 | angle de départ de la caméra autour de la Porte (degrés ; 0 = profil, 90 = face) |
| `CAM_DIST` | 22.0 | distance de la caméra au centre de la Porte (m) |
| `CAM_FACE_BACK` | 4.0 | recul supplémentaire face à la Porte (m) |
| `CAM_ORBIT` | 160.0 | rotation autour de la Porte sur toute la vidéo (degrés, 0 = aucune) |
| `CAM_RECOIL` | 1.6 | recul au jaillissement (m, 0 = aucun) |
| `CAM_SHAKE` | 1.0 | force des secousses (0 = aucune) |
| `CAM_BEAT` | 0.03 | à-coup de zoom à chaque battement (0 = aucun) |
| `CAM_PULL` | 0.0 | attraction vers la Porte à l'aspiration (0 = aucune) |
| `CAM_END_DIST` | 14.0 | distance finale à la Porte (m), si `CAM_PULL` vaut 1 |
| `BLOOM_STRENGTH` | 0.6 | intensité de la lueur (0 = aucune) |
| `BLOOM_THRESHOLD` | 1.5 | luminosité à partir de laquelle une zone rayonne |
| `BLOOM_SIZE` | 0.65 | étendue du halo (0 à 1) |
| `MOTION_BLUR` | 0.5 | flou de mouvement : durée d'obturation en images (0 = aucun) |
| `GRADE_BLUE` | 1.0 | étalonnage : dominante bleue dans les tons moyens (0 = aucune) |
| `VIGNETTE` | 0.5 | étalonnage : assombrissement des bords (0 = aucun) |
| `GRAIN` | 0.05 | étalonnage : grain de pellicule, différent à chaque image (0 = aucun) |
| `BEAT_RIPPLE` | 1.0 | onde sur l'horizon à chaque battement (0 = aucune) |
| `BEAT_SPRAY` | 0.3 | bouffée d'embruns à chaque battement (0 = aucune) |
| `WAVE_SPEED` | 5.0 | vitesse des ondes sur l'horizon (m/s) |
| `SLAM_RIPPLE` | 2.0 | ondes quand le vortex rentre dans l'horizon : force de la première (0 = aucune) |
| `GATE_PUSH` | 2.5 | recul de l'horizon vers l'arrière au retour du vortex (m, au centre ; 0 = aucun) |
| `GATE_REBOUND` | 1.0 | unique retour vers l'avant qui suit le recul (m, au centre ; 0 = aucun) |
| `CALM_RIPPLE` | 1.0 | ondulation de l'horizon redevenu calme (0 = aucune) |
| `CONE_BASE` | 0.9 | retrait : rayon du cône au ras de la Porte (fraction de l'anneau) |
| `CONE_SHAPE` | 0.6 | retrait : < 1 dôme arrondi, 1 cône droit, > 1 pointe effilée |

Les battements s'étirent pour remplir exactement `HOLD_SECONDS` : avec 11 s, il y en a 7, de 1,57 s
chacun. Pour une impulsion unique et brève (6,4 s au total) : `FORM_SECONDS` 0.42, `HOLD_SECONDS` 0.5,
`OPEN_SECONDS` 1.0, et `BEAT_SWELL`, `BEAT_GLOW`, `BEAT_RIPPLE`, `BEAT_SPRAY` à 0.

Pour un plan fixe de trois quarts proche de celui de la version courte : `CAM_ANGLE` 54, `CAM_DIST`
22.7, et `CAM_ORBIT`, `CAM_FACE_BACK`, `CAM_RECOIL`, `CAM_SHAKE`, `CAM_BEAT`, `CAM_PULL` à 0
(la caméra vise désormais le centre de la Porte, et non plus le milieu de la tornade).

## Fichiers

| Fichier | Rôle |
|---|---|
| `kawoosh.py` | point d'entrée : construit la scène et enregistre `kawoosh.blend` |
| `vortex/params.py` | tous les réglages |
| `vortex/timing.py` | courbes d'animation (valeur de chaque effet à chaque image) |
| `vortex/plume.py` | la tornade : maillage et Geometry Nodes |
| `vortex/arcs.py` | crépitements électriques |
| `vortex/arclight.py` | lampes qui suivent les plus grands arcs |
| `vortex/gate.py` | l'anneau et l'horizon |
| `vortex/materials.py` | matériaux de l'écume, des embruns et de la brume |
| `vortex/camera.py` | mouvement de la caméra |
| `vortex/compositor.py` | lueur (bloom) et étalonnage |
| `vortex/scene.py` | assemblage de la scène et animation |
| `vortex/utils.py` | petits utilitaires Blender |
| `render.sh` | rendu de l'animation et encodage MP4 |
| `sound.py` | bande sonore synthétisée |
| `check.sh`, `check.py` | vérifications automatiques, sans rendu |
| `render_mini.sh` | aperçu rapide en toute petite résolution |
| `suivi.sh` | suivi d'une vidéo filmée, de l'extraction des images à la scène |
| `suivi/` | étapes du suivi (points, caméra, Porte) et éclairage du décor filmé |
| `incrustation.py` | construit la scène incrustée et enregistre `incrustation.blend` |
| `IMPROVEMENTS.md` | idées réalisées et pistes d'amélioration |
| `LICENSE` | licence MIT |
| `reference/` | images de référence, locales uniquement (non versionnées) |

## Licence

Code sous licence MIT : voir [`LICENSE`](LICENSE).

Projet de fans, sans lien avec les ayants droit de *Stargate*. Le nom et l'univers de la série
appartiennent à leurs propriétaires respectifs.
