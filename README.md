# Kawoosh : vortex de Porte des étoiles dans Blender

Animation procédurale du « kawoosh », le vortex instable qui jaillit d'une Porte des étoiles à
son ouverture. Toute la scène est construite en Python (`kawoosh.py` et le paquet `vortex/`) avec
Geometry Nodes : aucun modèle ni texture externe, aucune simulation à précalculer.

- Horizon qui se forme depuis le bord de l'anneau, puis flash
- Tornade d'écume avec embruns et brume
- Une seule impulsion d'environ 3 s ; en option, pulsation de la tornade déployée, comme un cœur qui bat
- Crépitements électriques sur le vortex et l'anneau
- Aspiration du vortex, qui rentre en cône comme dans la série, puis dissipation de la brume
- Plan fixe de trois quarts ; en option, caméra qui réagit à l'action : secousses, recul, orbite, attraction vers la Porte
- Lueur (*bloom*) autour du flash, de l'horizon et des arcs
- Retour du vortex : l'horizon se creuse vers l'arrière de la Porte, revient une fois vers l'avant,
  puis redevient plat ; seules restent les ondes à sa surface

## Prérequis

- Blender 5.2 (développé avec la 5.2.1 LTS)
- `bash`
- `ffmpeg`, facultatif : sans lui, les images sont rendues mais pas assemblées en MP4

`render.sh` contient un chemin par défaut vers Blender. Pour en utiliser un autre :

```bash
export BLENDER=/chemin/vers/blender
```

## Démarrage rapide

```bash
./render_mini.sh                    # aperçu en 192×108
./render_mini.sh -p 25 -f 51-153    # aspiration et stabilisation, en 480×270
./render.sh                         # rendu complet en 1920×1080
```

`kawoosh.blend` n'est pas versionné : il est créé automatiquement au premier rendu.

**Après une modification de `kawoosh.py` ou de `vortex/`, ajouter `-r`** pour reconstruire la scène. Cette option
écrase `kawoosh.blend`, y compris les changements faits à la main dans Blender.

## Options de rendu

`render_mini.sh` appelle `render.sh` avec `-p 10 -s 4` ; les mêmes options sont acceptées par les deux.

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
| `-S` | vidéo sans bande sonore | avec son |
| `-h` | aide | |

Pendant le rendu, la progression affiche le temps moyen par image, le temps restant et l'heure
de fin prévue :

```
   image 50/153  3,2 s/image  reste 5 min 29 s  fin vers 14:32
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
./render_mini.sh -p 25 -G -f 1-105        # impulsion et premières ondes
mkdir -p docs && cp "$(ls -t renders/*/kawoosh.gif | head -n 1)" docs/kawoosh.gif   # le plus récent
```

Puis ajouter `![Kawoosh](docs/kawoosh.gif)` sous le titre de ce README.

Pour construire la scène sans rendu :

```bash
blender -b --python kawoosh.py
```

## Bande sonore

La vidéo MP4 inclut une bande sonore **entièrement synthétisée** par `sound.py` : aucun fichier
audio externe, donc aucun problème de droits. Elle suit le minutage de `vortex/timing.py`, et les
grésillements suivent un à un les arcs électriques de la scène.

| Moment | Son |
|---|---|
| Formation de l'horizon | souffle qui monte |
| Ouverture (flash) | « boum » grave et déferlante |
| Tornade | grondement et clapotis, plus aigus quand le tourbillon accélère |
| Battements, s'ils sont activés | coups sourds « poum-poum » |
| Arcs électriques | claquement et grésillement pour chaque arc |
| Aspiration | souffle aspiré qui accélère, puis « gloup » |
| Retour du vortex | choc, puis grondement qui suit le creux de l'horizon |
| Horizon calme | léger scintillement d'eau qui s'éteint |

Pour écouter le son seul, sans rendu (quelques secondes) :

```bash
blender -b kawoosh.blend --python sound.py -- kawoosh.wav
```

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

153 images à 24 images/s, soit environ 6,4 s avec les réglages par défaut.

Par défaut, la caméra est fixe. La dernière colonne décrit la caméra animée, en option (voir « Réglages »).

| Phase | Images | Durée | Caméra animée (option) |
|---|---|---|---|
| Formation de l'horizon | 1 à 12 | 0,5 s | immobile, secousse au flash |
| Jaillissement | 12 à 31 | 0,8 s | recule sous le souffle et vibre |
| Stabilisation du vortex | 31 à 39 | 0,3 s | se calme |
| Taille maximale | 39 à 51 | 0,5 s | commence son orbite vers la face |
| Aspiration | 51 à 81 | 1,25 s | termine son orbite, attirée vers la Porte en accélérant |
| Recul de l'horizon (81 à 87), retour vers l'avant (87 à 100), à plat dès 117, ondes | 81 à 129 | 2 s | arrêt net, léger rebond, puis plan fixe |
| Horizon calme | 129 à 153 | 1 s | plan fixe |

## Réglages

Les principaux paramètres sont dans `vortex/params.py`.

| Réglage | Valeur | Effet |
|---|---|---|
| `EMERGE_SECONDS` | 0.8 | durée du jaillissement |
| `HOLD_SECONDS` | 0.5 | durée à taille maximale |
| `CALM_SECONDS` | 2.0 | durée de stabilisation de l'horizon après le retour du vortex |
| `PLUME_LEN` | 9.5 | longueur du vortex (m) |
| `PLUME_WIDTH` | 1.0 | largeur du vortex |
| `SWAY` | 0.35 | ondulation de l'axe (m) |
| `SWIRL_BANDS` | 3 | nombre de spires (entier) |
| `BEAT_SECONDS` | 1.5 | durée minimale d'un battement |
| `BEAT_SWELL` | 0.0 | gonflement à chaque battement (0 = aucun) |
| `BEAT_GLOW` | 0.0 | surcroît de lumière à chaque battement (0 = aucun) |
| `ARC_RATE` | 1.0 | quantité d'arcs électriques (0 = aucun) |
| `ARC_WIDTH` | 0.009 | épaisseur des arcs (m) |
| `SEED` | 0 | graine de tout l'aléatoire : un autre entier donne une autre prise |
| `CAM_ANGLE` | 42.6 | angle de départ de la caméra (degrés ; 0 = profil, 90 = face) |
| `CAM_DIST` | 18.0 | distance de la caméra au milieu du vortex (m) |
| `CAM_ORBIT` | 0.0 | orbite du maintien à la fin de l'aspiration (degrés, 0 = aucune) |
| `CAM_RECOIL` | 0.0 | recul au jaillissement (m, 0 = aucun) |
| `CAM_SHAKE` | 0.0 | force des secousses (0 = aucune) |
| `CAM_BEAT` | 0.0 | à-coup de zoom à chaque battement (0 = aucun) |
| `CAM_PULL` | 0.0 | attraction vers la Porte à l'aspiration (0 = aucune) |
| `CAM_END_DIST` | 14.0 | distance finale à la Porte (m), si `CAM_PULL` vaut 1 |
| `BLOOM_STRENGTH` | 0.6 | intensité de la lueur (0 = aucune) |
| `BLOOM_THRESHOLD` | 1.5 | luminosité à partir de laquelle une zone rayonne |
| `BLOOM_SIZE` | 0.65 | étendue du halo (0 à 1) |
| `BEAT_RIPPLE` | 0.0 | onde sur l'horizon à chaque battement (0 = aucune) |
| `BEAT_SPRAY` | 0.0 | bouffée d'embruns à chaque battement (0 = aucune) |
| `WAVE_SPEED` | 5.0 | vitesse des ondes sur l'horizon (m/s) |
| `SLAM_RIPPLE` | 2.0 | ondes quand le vortex rentre dans l'horizon : force de la première (0 = aucune) |
| `GATE_PUSH` | 2.5 | recul de l'horizon vers l'arrière au retour du vortex (m, au centre ; 0 = aucun) |
| `GATE_REBOUND` | 1.0 | unique retour vers l'avant qui suit le recul (m, au centre ; 0 = aucun) |
| `CALM_RIPPLE` | 1.0 | ondulation de l'horizon redevenu calme (0 = aucune) |
| `CONE_BASE` | 0.9 | retrait : rayon du cône au ras de la Porte (fraction de l'anneau) |
| `CONE_SHAPE` | 0.6 | retrait : < 1 dôme arrondi, 1 cône droit, > 1 pointe effilée |

Les battements sont désactivés par défaut. Pour retrouver une tornade qui bat longuement :
`EMERGE_SECONDS` 2.0, `HOLD_SECONDS` 10.0, `BEAT_SWELL` 0.13, `BEAT_GLOW` 0.9, `BEAT_RIPPLE` 1.0,
`BEAT_SPRAY` 0.3 et `CAM_BEAT` 0.03. Les battements s'étirent pour remplir exactement `HOLD_SECONDS` : avec 10 s, il y en a 6, de 1,67 s chacun.

Pour retrouver la caméra animée : `CAM_ANGLE` 7.6, `CAM_DIST` 21.2, `CAM_ORBIT` 35.0, `CAM_RECOIL` 1.6,
`CAM_SHAKE` 1.0 et `CAM_PULL` 1.0.

## Fichiers

| Fichier | Rôle |
|---|---|
| `kawoosh.py` | point d'entrée : construit la scène et enregistre `kawoosh.blend` |
| `vortex/params.py` | tous les réglages |
| `vortex/timing.py` | courbes d'animation (valeur de chaque effet à chaque image) |
| `vortex/plume.py` | la tornade : maillage et Geometry Nodes |
| `vortex/arcs.py` | crépitements électriques |
| `vortex/gate.py` | l'anneau et l'horizon |
| `vortex/materials.py` | matériaux de l'écume, des embruns et de la brume |
| `vortex/camera.py` | mouvement de la caméra |
| `vortex/compositor.py` | lueur (bloom) |
| `vortex/scene.py` | assemblage de la scène et animation |
| `vortex/utils.py` | petits utilitaires Blender |
| `render.sh` | rendu de l'animation et encodage MP4 |
| `sound.py` | bande sonore synthétisée |
| `check.sh`, `check.py` | vérifications automatiques, sans rendu |
| `render_mini.sh` | aperçu rapide en toute petite résolution |
| `LICENSE` | licence MIT |
| `reference/` | images de référence, locales uniquement (non versionnées) |

## Licence

Code sous licence MIT : voir [`LICENSE`](LICENSE).

Projet de fans, sans lien avec les ayants droit de *Stargate*. Le nom et l'univers de la série
appartiennent à leurs propriétaires respectifs.
