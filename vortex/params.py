"""Réglages de l'animation : dimensions, minutage, effets. C'est ici qu'on règle tout."""
import math  # noqa: F401  (utilisable dans les formules)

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
FPS = 24

# Timing (images), calé sur la série : formation de l'horizon depuis le bord (~0,4 s),
# flash, jaillissement (~0,6 s), maintien, retrait en s'évasant en cône (~1,25 s)
T_FORM = 2                                  # l'horizon commence à se former depuis le bord
T_OPEN = 12                                 # flash + début du jaillissement
EMERGE_SECONDS = 2.0                        # durée du jaillissement (sortie de l'anneau)
T_PEAK = T_OPEN + round(EMERGE_SECONDS * FPS)  # extension maximale (léger dépassement)
T_SETTLE = T_PEAK + 8                       # se stabilise à 1.0
HOLD_SECONDS = 10.0                         # durée du maintien en position déployée
T_HOLD = T_SETTLE + round(HOLD_SECONDS * FPS)  # fin du maintien
T_GONE = T_HOLD + 30                        # totalement rentré
PLUME_WIDTH = 1.0                           # largeur du vortex déployé (fraction du profil)
SWIRL_TWIST = -0.28                         # torsion (rad/m) ; < 0 : les spires filent vers la pointe
CONE_BASE = 0.9                             # retrait : rayon du cône au ras de la Porte (fraction de l'anneau)
CONE_SHAPE = 0.6                            # retrait : < 1 dôme arrondi, 1 cône droit, > 1 pointe effilée
BEAT_SECONDS = 1.5                          # durée minimale d'un battement (allongée pour remplir le maintien)
BEAT_SWELL = 0.13                           # gonflement du rayon à chaque battement (0 = aucun)
BEAT_GLOW = 0.9                             # surcroît de lumière à chaque battement
BEAT_DELAY = 0.25                           # retard de l'onde à la pointe (fraction de battement)
BEAT_COUNT = max(1, int((T_HOLD - T_SETTLE) / (BEAT_SECONDS * FPS) + 1e-6))   # nombre entier de battements
BEAT_FRAMES = (T_HOLD - T_SETTLE) / BEAT_COUNT   # durée réelle : le dernier finit à l'aspiration
CAM_ORBIT = 35.0                            # orbite pendant le maintien (degrés, vers la face du vortex)
CAM_RECOIL = 1.6                            # recul sous le souffle du jaillissement (m)
CAM_SHAKE = 1.0                             # force des secousses (0 = aucune)
CAM_BEAT = 0.03                             # à-coup de zoom à chaque battement (0 = aucun)
CAM_PULL = 1.0                              # attraction vers la Porte à l'aspiration (0 = aucune)
CAM_END_DIST = 14.0                         # distance finale à la Porte (m)
BLOOM_STRENGTH = 0.6                        # intensité de la lueur (0 = aucune)
BLOOM_THRESHOLD = 1.5                       # luminosité à partir de laquelle une zone rayonne
BLOOM_SIZE = 0.65                           # étendue de la lueur (0 à 1)
BEAT_RIPPLE = 1.0                           # onde sur l'horizon à chaque battement (0 = aucune)
BEAT_SPRAY = 0.3                            # bouffée d'embruns à chaque battement (0 = aucune)
CALM_RIPPLE = 1.0                           # ondulation de l'horizon redevenu calme (0 = aucune)
SLAM_RIPPLE = 2.0                           # onde quand le vortex rentre dans l'horizon (0 = aucune)
WAVE_SPEED = 5.0                            # vitesse des ondes sur l'horizon (m/s)
ARC_RATE = 1.0                              # quantité de crépitements électriques (0 = aucun)
ARC_WIDTH = 0.009                           # rayon du cœur des arcs (m)
SEED = 0                                    # graine de tout l'aléatoire : change d'entier pour une autre prise
FRAME_START = 1
FRAME_END = T_GONE + round(1.5 * FPS)       # 1,5 s : la brume se dissipe devant l'horizon

# « poum-poum » : (instant, largeur, force) de chaque coup, en fraction de battement
BEAT_THUMPS = ((0.20, 0.09, 1.0), (0.46, 0.09, 0.6))
