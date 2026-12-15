"""Réglages de l'animation : dimensions, minutage, effets. C'est ici qu'on règle tout."""
import math  # noqa: F401  (utilisable dans les formules)
import os

# ---------------------------------------------------------------- paramètres
R_INNER = 3.0          # rayon intérieur de l'anneau (m)
RING_MAJOR = 3.45
RING_MINOR = 0.45
PLUME_LEN = 9.5        # longueur du vortex déployé
PLUME_BASE_R = 2.0     # rayon du profil à la base (encore resserré par GATE_PINCH)
PLUME_TIP_R = 3.15     # rayon du profil au plus large, près de la pointe
GATE_PINCH = 0.5       # resserrement au ras de la Porte : rayon réel de la base = 2.0 x 0.5
GATE_PINCH_LEN = 7.5   # distance (m) à laquelle la tornade atteint sa pleine largeur
SWIRL_BANDS = 3        # nombre de bandes en hélice (entier)
SWIRL_PITCH = 0.65     # enroulement des bandes (rad/m), en plus de SWIRL_TWIST
SWAY = 0.35            # ondulation de l'axe de la tornade (m)
HEAD_START = 0.78      # fraction du profil (depuis la base) où commence le front rigide
FPS = int(os.environ.get('KAWOOSH_FPS', 24))   # incrustation.py l'aligne sur la vidéo filmée

# Timing (images), calé sur la série : formation de l'horizon depuis le bord (~0,4 s),
# flash, une seule impulsion de ~3 s : jaillissement (~0,8 s), bref maintien, retrait en
# s'évasant en cône (~1,25 s) ; puis l'horizon ondule et se stabilise (~2 s)
T_FORM = int(os.environ.get('KAWOOSH_T_FORM', 2))  # l'horizon commence à se former depuis le bord
FORM_SECONDS = 2.0                          # durée de formation de l'horizon, jusqu'au flash
T_OPEN = T_FORM + round(FORM_SECONDS * FPS)  # flash + début du jaillissement
EMERGE_SECONDS = 0.8                       # durée du jaillissement (sortie de l'anneau)
T_PEAK = T_OPEN + round(EMERGE_SECONDS * FPS)  # extension maximale (léger dépassement)
T_SETTLE = T_PEAK + 8                       # se stabilise à 1.0
HOLD_SECONDS = 11.0                         # durée du maintien en position déployée
T_HOLD = T_SETTLE + round(HOLD_SECONDS * FPS)  # fin du maintien
T_GONE = T_HOLD + 30                        # totalement rentré
PLUME_WIDTH = 1.0                           # largeur du vortex déployé (fraction du profil)
SWIRL_TWIST = -0.28                         # torsion (rad/m) ; < 0 : les spires filent vers la pointe
CONE_BASE = 0.9                             # retrait : rayon du cône au ras de la Porte (fraction de l'anneau)
CONE_SHAPE = 0.6                            # retrait : < 1 dôme arrondi, 1 cône droit, > 1 pointe effilée
BEAT_SECONDS = 1.5                          # durée minimale d'un battement (allongée pour remplir le maintien)
BEAT_SWELL = 0.13                         # gonflement du rayon à chaque battement (0 = aucun)
BEAT_GLOW = 0.9                             # surcroît de lumière à chaque battement (0 = aucun)
BEAT_DELAY = 0.25                           # retard de l'onde à la pointe (fraction de battement)
BEAT_COUNT = max(1, int((T_HOLD - T_SETTLE) / (BEAT_SECONDS * FPS) + 1e-6))   # nombre entier de battements
BEAT_FRAMES = (T_HOLD - T_SETTLE) / BEAT_COUNT   # durée réelle : le dernier finit à l'aspiration
# caméra : animée ; plan fixe si CAM_ORBIT, CAM_RECOIL, CAM_SHAKE, CAM_BEAT et CAM_PULL sont à 0
CAM_ANGLE = 10.0                            # angle de départ autour de la Porte (degrés ; 0 = profil, 90 = face)
CAM_DIST = 22.0                             # distance de la caméra au centre de la Porte (m)
CAM_FACE_BACK = 4.0                         # recul supplémentaire face à la Porte, quand la tornade arrive sur la caméra (m)
CAM_ORBIT = 160.0                           # rotation autour de la Porte sur toute la vidéo (degrés, par la face ; 0 = aucune)
CAM_RECOIL = 1.6                            # recul sous le souffle du jaillissement (m ; 0 = aucun)
CAM_SHAKE = 1.0                             # force des secousses (0 = aucune)
CAM_BEAT = 0.03                             # à-coup de zoom à chaque battement (0 = aucun)
CAM_PULL = 0.0                              # attraction vers la Porte à l'aspiration (0 = aucune)
CAM_END_DIST = 14.0                         # distance finale à la Porte (m), si CAM_PULL = 1
BLOOM_STRENGTH = 0.6                        # intensité de la lueur (0 = aucune)
BLOOM_THRESHOLD = 1.5                       # luminosité à partir de laquelle une zone rayonne
BLOOM_SIZE = 0.65                           # étendue de la lueur (0 à 1)
MOTION_BLUR = 0.5                           # flou de mouvement : durée d'obturation en images (0 = aucun)
GRADE_BLUE = 1.0                            # étalonnage : dominante bleue dans les ombres (0 = aucune)
VIGNETTE = 0.5                              # étalonnage : assombrissement des bords de l'image (0 = aucun)
GRAIN = 0.05                                # étalonnage : grain de pellicule, change à chaque image (0 = aucun)
BEAT_RIPPLE = 1.0                          # onde sur l'horizon à chaque battement (0 = aucune)
BEAT_SPRAY = 0.3                           # bouffée d'embruns à chaque battement (0 = aucune)
CALM_RIPPLE = 1.0                           # ondulation de l'horizon redevenu calme (0 = aucune)
SLAM_RIPPLE = 2.0                           # ondes quand le vortex rentre dans l'horizon : force de la première (0 = aucune)
CALM_SECONDS = 2.0                          # durée de stabilisation de l'horizon après le retour du vortex
GATE_PUSH = 2.5                            # recul de l'horizon vers l'arrière au retour du vortex (m, au centre ; 0 = aucun)
GATE_REBOUND = 1.0                          # unique retour vers l'avant qui suit le recul (m, au centre ; 0 = aucun)
WAVE_SPEED = 5.0                           # vitesse des ondes sur l'horizon (m/s)
ARC_RATE = 1.0                              # quantité de crépitements électriques (0 = aucun)
MICRO_ARC_RATE = 1.0                        # micro-crépitements : minuscules éclairs d'une image (0 = aucun)
ARC_LIGHT = 100.0                           # puissance (W) de la lampe posée sur un grand arc, qui éclaire l'écume (0 = aucune)
ARC_WIDTH = 0.009                           # rayon du cœur des arcs (m)
GATE_HUM = 1.0                              # bourdonnement de la Porte ouverte, à la fin (volume ; 0 = aucun)
SEED = 0                                    # graine de tout l'aléatoire : change d'entier pour une autre prise
FRAME_START = 1
OPEN_SECONDS = 2.5                          # horizon ouvert et calme à la fin, après sa stabilisation
FRAME_END = T_GONE + round((CALM_SECONDS + OPEN_SECONDS) * FPS)

# « poum-poum » : (instant, largeur, force) de chaque coup, en fraction de battement
BEAT_THUMPS = ((0.20, 0.09, 1.0), (0.46, 0.09, 0.6))
