"""Mouvement de la caméra : orbite autour de la Porte, recul, secousses, attraction vers la Porte."""
import math
from .params import (
    CAM_ANGLE, CAM_BEAT, CAM_DIST, CAM_END_DIST, CAM_FACE_BACK, CAM_ORBIT, CAM_PULL, CAM_RECOIL, CAM_SHAKE, FPS,
    FRAME_END, FRAME_START, SEED, T_GONE, T_HOLD, T_OPEN, T_PEAK, T_SETTLE,
)
from .timing import beat_at, smoothstep


def camera_at(f):
    """(position, point visé, focale, secousse en degrés) de la caméra à l'image f."""
    # orbite lente et régulière autour de la Porte, sur toute la vidéo : d'un profil à l'autre
    # en passant par la face ; la caméra vise toujours le centre de la Porte
    cx, cy, cz = 0.0, 0.0, 0.0
    az = math.radians(-CAM_ANGLE - CAM_ORBIT * (f - FRAME_START) / (FRAME_END - FRAME_START))
    # recul face à la Porte : la tornade arrive droit sur la caméra et remplit l'image
    dist = CAM_DIST + CAM_FACE_BACK * math.sin(-az) ** 2
    if f > T_OPEN:
        # repoussée par le souffle, puis revient doucement au début du maintien
        dist += CAM_RECOIL * (1 - math.exp(-(f - T_OPEN) / (0.45 * FPS))) \
            * (1 - smoothstep((f - T_SETTLE) / (3.0 * FPS)))
    loc = [cx + dist * math.cos(az), cy + dist * math.sin(az), 0.6]
    aim = [cx, cy, cz]

    # aspiration : attirée en accélérant vers la Porte, puis arrêt net avec un léger rebond
    if f > T_HOLD:
        t = min(1.0, (f - T_HOLD) / (T_GONE - T_HOLD))
        gate = math.hypot(loc[0], loc[1])
        end = gate + CAM_PULL * (CAM_END_DIST - gate)
        d = gate + (end - gate) * t ** 2.2
        if f > T_GONE:
            s = (f - T_GONE) / FPS
            d -= 0.5 * CAM_PULL * math.exp(-s / 0.2) * math.sin(2 * math.pi * 2.0 * s)
        loc[0] *= d / gate
        loc[1] *= d / gate
        k = CAM_PULL * smoothstep(t)
        aim = [a + (b - a) * k for a, b in zip(aim, (0.0, -0.3, 0.0))]

    # secousses : choc au flash, grondement du jaillissement, montée à l'aspiration, choc à l'arrêt
    shake = 0.0
    if f >= T_OPEN - 1:
        shake += 0.9 * math.exp(-(f - T_OPEN + 1) / (0.3 * FPS))
        shake += 0.22 * smoothstep((f - T_OPEN) / 6) * (1 - smoothstep((f - T_PEAK + 12) / 20))
    if T_HOLD < f <= T_GONE:
        shake += 0.35 * ((f - T_HOLD) / (T_GONE - T_HOLD)) ** 2
    elif f > T_GONE:
        shake += 0.7 * math.exp(-(f - T_GONE) / (0.2 * FPS))
    return loc, aim, 30.0 * (1 + CAM_BEAT * beat_at(f)), CAM_SHAKE * shake


def shake_noise(f, axis):
    """Tremblement pseudo-aléatoire mais reproductible, entre -1 et 1."""
    t = f / FPS
    return sum(k * math.sin(2 * math.pi * hz * t + 2.4 * axis * (i + 1) + i + 0.9 * SEED * (axis + 1))
               for i, (hz, k) in enumerate(((2.7, 0.35), (4.9, 0.4), (7.3, 0.25))))
