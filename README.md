# Kawoosh : vortex de Porte des étoiles dans Blender

Animation procédurale du « kawoosh », le vortex instable qui jaillit d'une Porte des étoiles à
son ouverture. Toute la scène est construite en Python (`kawoosh.py` et le paquet `vortex/`) avec
Geometry Nodes : aucun modèle ni texture externe, aucune simulation à précalculer.

- Horizon qui se forme depuis le bord de l'anneau, puis flash
- Tornade d'écume avec embruns et brume
- Pulsation de la tornade déployée, comme un cœur qui bat
- Crépitements électriques sur le vortex et l'anneau
- Aspiration du vortex, qui rentre en cône comme dans la série, puis dissipation de la brume
- Caméra qui réagit à l'action : secousses, orbite, attraction vers la Porte
- Lueur (*bloom*) autour du flash, de l'horizon et des arcs
- Ondes sur l'horizon et bouffées d'embruns à chaque battement
- Onde de choc quand le vortex rentre, puis horizon calme qui ondule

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
./render_mini.sh -p 25 -f 300-374   # aspiration seule, en 480×270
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
| `-h` | aide | |

Pendant le rendu, la progression affiche le temps moyen par image, le temps restant et l'heure
de fin prévue :

```
   image 120/374  3,2 s/image  reste 13 min 32 s  fin vers 14:32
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
./render_mini.sh -p 25 -G -f 290-374      # derniers battements, aspiration et fin
mkdir -p docs && cp "$(ls -t renders/*/kawoosh.gif | head -n 1)" docs/kawoosh.gif   # le plus récent
```

Puis ajouter `![Kawoosh](docs/kawoosh.gif)` sous le titre de ce README.

Pour construire la scène sans rendu :

```bash
blender -b --python kawoosh.py
```

## Déroulé

374 images à 24 images/s, soit environ 15,6 s avec les réglages par défaut.

| Phase | Images | Durée | Caméra |
|---|---|---|---|
| Formation de l'horizon | 1 à 12 | 0,5 s | immobile, secousse au flash |
| Jaillissement | 12 à 60 | 2 s | recule sous le souffle et vibre |
| Stabilisation | 60 à 68 | 0,3 s | se calme |
| Taille maximale, 6 battements | 68 à 308 | 10 s | orbite vers la face, à-coup de zoom à chaque battement |
| Aspiration | 308 à 338 | 1,25 s | attirée vers la Porte en accélérant |
| Dissipation de la brume | 338 à 374 | 1,5 s | arrêt net, léger rebond, puis plan fixe |

## Réglages

Les principaux paramètres sont dans `vortex/params.py`.

| Réglage | Valeur | Effet |
|---|---|---|
| `EMERGE_SECONDS` | 2.0 | durée du jaillissement |
| `HOLD_SECONDS` | 10.0 | durée à taille maximale |
| `PLUME_LEN` | 9.5 | longueur du vortex (m) |
| `PLUME_WIDTH` | 1.0 | largeur du vortex |
| `SWAY` | 0.35 | ondulation de l'axe (m) |
| `SWIRL_BANDS` | 3 | nombre de spires (entier) |
| `BEAT_SECONDS` | 1.5 | durée minimale d'un battement |
| `BEAT_SWELL` | 0.13 | gonflement à chaque battement (0 = aucun) |
| `BEAT_GLOW` | 0.9 | surcroît de lumière à chaque battement |
| `ARC_RATE` | 1.0 | quantité d'arcs électriques (0 = aucun) |
| `ARC_WIDTH` | 0.009 | épaisseur des arcs (m) |
| `SEED` | 0 | graine de tout l'aléatoire : un autre entier donne une autre prise |
| `CAM_ORBIT` | 35.0 | orbite à taille maximale (degrés) |
| `CAM_RECOIL` | 1.6 | recul au jaillissement (m) |
| `CAM_SHAKE` | 1.0 | force des secousses |
| `CAM_BEAT` | 0.03 | à-coup de zoom à chaque battement |
| `CAM_PULL` | 1.0 | attraction vers la Porte à l'aspiration |
| `CAM_END_DIST` | 14.0 | distance finale à la Porte (m) |
| `BLOOM_STRENGTH` | 0.6 | intensité de la lueur (0 = aucune) |
| `BLOOM_THRESHOLD` | 1.5 | luminosité à partir de laquelle une zone rayonne |
| `BLOOM_SIZE` | 0.65 | étendue du halo (0 à 1) |
| `BEAT_RIPPLE` | 1.0 | onde sur l'horizon à chaque battement (0 = aucune) |
| `BEAT_SPRAY` | 0.3 | bouffée d'embruns à chaque battement (0 = aucune) |
| `WAVE_SPEED` | 5.0 | vitesse des ondes sur l'horizon (m/s) |
| `SLAM_RIPPLE` | 2.0 | onde quand le vortex rentre dans l'horizon (0 = aucune) |
| `CALM_RIPPLE` | 1.0 | ondulation de l'horizon redevenu calme (0 = aucune) |
| `CONE_BASE` | 0.9 | retrait : rayon du cône au ras de la Porte (fraction de l'anneau) |
| `CONE_SHAPE` | 0.6 | retrait : < 1 dôme arrondi, 1 cône droit, > 1 pointe effilée |

Les battements s'étirent pour remplir exactement `HOLD_SECONDS` : avec 10 s, il y en a 6, de 1,67 s chacun.

Pour une caméra fixe, mettre à 0 `CAM_ORBIT`, `CAM_RECOIL`, `CAM_SHAKE`, `CAM_BEAT` et `CAM_PULL`.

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
| `render_mini.sh` | aperçu rapide en toute petite résolution |
| `LICENSE` | licence MIT |
| `reference/` | images de référence, locales uniquement (non versionnées) |

## Licence

Code sous licence MIT : voir [`LICENSE`](LICENSE).

Projet de fans, sans lien avec les ayants droit de *Stargate*. Le nom et l'univers de la série
appartiennent à leurs propriétaires respectifs.
