"""Courbes d'animation : valeur de chaque effet en fonction du numéro d'image."""
import math
from .params import (
    BEAT_COUNT, BEAT_DELAY, BEAT_FRAMES, BEAT_RIPPLE, BEAT_THUMPS, FPS, R_INNER, SLAM_RIPPLE,
    T_FORM, T_GONE, T_HOLD, T_OPEN, T_PEAK, T_SETTLE, WAVE_SPEED,
)


def extend_at(f):
    """Courbe d'extension du vortex en fonction de l'image f."""
    def emerge(t):
        # départ très lent (la tête sort doucement de l'anneau), accélère, puis freine
        return t * t * (3 - 2 * t)                   # smoothstep

    def ease_in_out(t):
        return t * t * (3 - 2 * t)

    if f <= T_OPEN:
        return 0.0
    if f <= T_PEAK:
        return 1.08 * emerge((f - T_OPEN) / (T_PEAK - T_OPEN))
    if f <= T_SETTLE:
        return 1.08 - 0.08 * ease_in_out((f - T_PEAK) / (T_SETTLE - T_PEAK))
    if f <= T_HOLD:
        return 1.0
    if f <= T_GONE:
        t = (f - T_HOLD) / (T_GONE - T_HOLD)
        return 1.0 - t ** 1.6  # aspiré en accélérant
    return 0.0


def collapse_at(f):
    """0 = pleine largeur ; 1 = tornade amincie (retrait)."""
    if f <= T_HOLD:
        return 0.0
    t = min(1.0, (f - T_HOLD) / (0.6 * (T_GONE - T_HOLD)))
    return t * t * (3 - 2 * t)


def swirl_speed(f):
    """Vitesse de rotation du tourbillon (rad/s) : modérée, puis s'emballe à l'aspiration."""
    if f <= T_HOLD:
        return 1.6
    t = min(1.0, (f - T_HOLD) / (T_GONE - T_HOLD))
    if f <= T_GONE:
        return 1.6 + 2.4 * t      # au-delà, les stries sembleraient tourner à l’envers à 24 i/s
    return max(0.9, 4.0 - 3.1 * (f - T_GONE) / FPS)   # se calme en 1 s


def mist_at(f):
    """Densité de la brume collée au vortex : forte au jaillissement et à l'aspiration."""
    if f <= T_OPEN:
        return 0.0
    if f <= T_SETTLE:
        return 0.9
    if f <= T_HOLD:
        return 0.9 - 0.4 * min(1.0, (f - T_SETTLE) / FPS)
    return 0.5 + 0.6 * min(1.0, (f - T_HOLD) / (T_GONE - T_HOLD))


def haze_at(f):
    """Nuage résiduel devant la Porte : bouffée au flash, puis voile laissé par l'aspiration."""
    puff = 0.35 * math.exp(-max(0, f - T_OPEN) / (0.6 * FPS)) if f >= T_OPEN - 1 else 0.0
    mid = T_HOLD + 0.4 * (T_GONE - T_HOLD)
    if f <= mid:
        trail = 0.0
    elif f <= T_GONE:
        trail = (f - mid) / (T_GONE - mid)
    else:
        trail = math.exp(-(f - T_GONE) / (0.5 * FPS))
    return puff + trail


def horizon_open_at(f):
    """Formation de l'horizon : 0 = invisible, 1 = disque plein (se referme du bord vers le centre)."""
    if f <= T_FORM:
        return 0.0
    t = min(1.0, (f - T_FORM) / (T_OPEN - T_FORM))
    return 1 - (1 - t) ** 2


def flash_at(f):
    """Multiplicateur de luminosité : pic au moment où l'horizon se ferme."""
    d = f - (T_OPEN - 1)
    if d < -2:
        return 1.0
    if d <= 0:
        return 1.0 + 5.0 * (d + 2) / 2
    return 1.0 + 5.0 * math.exp(-d / 2.5)


def spray_at(f):
    """Proportion de gouttelettes/filaments actifs : maximum pendant le jaillissement."""
    if f <= T_OPEN or f >= T_GONE:
        return 0.0
    if f <= T_SETTLE:
        return 0.7
    if f <= T_HOLD:
        # retombe en ~0,5 s puis reste à un niveau modéré pendant le maintien
        return 0.7 - 0.3 * min(1.0, (f - T_SETTLE) / (FPS * 0.5))
    return 0.45 + 0.2 * (f - T_HOLD) / (T_GONE - T_HOLD)


def beat_phase_at(f):
    """Nombre de battements écoulés depuis que la tornade a atteint sa taille maximale."""
    return (f - T_SETTLE) / BEAT_FRAMES


def beat_at(f, u=0.0):
    """Intensité du battement (0 à 1) à la distance u de la Porte (0 = base, 1 = pointe).
    Même formule que dans build_plume_gn."""
    x = beat_phase_at(f) - u * BEAT_DELAY
    if not 0 < x < BEAT_COUNT:
        return 0.0
    return sum(k * math.exp(-((x % 1.0 - c) / w) ** 2) for c, w, k in BEAT_THUMPS)


def wave_events():
    """Ondes concentriques sur l'horizon : (image de départ, amplitude)."""
    events = []
    for i in range(BEAT_COUNT):
        for c, _, k in BEAT_THUMPS:
            events.append((T_SETTLE + (i + c) * BEAT_FRAMES, BEAT_RIPPLE * k))
    events.append((T_GONE, SLAM_RIPPLE))        # le vortex rentre : l'horizon encaisse le choc
    return sorted(events)


def calm_at(f):
    """0 = horizon en tourbillon ; 1 = surface d'eau calme (après l'aspiration)."""
    return smoothstep((f - T_GONE + 6) / (FPS + 6))


def waves_at(f, events, slots=2):
    """(rayon du front en m, amplitude) des ondes les plus récentes à l'image f."""
    out = []
    for t, k in reversed(events):
        if t <= f and len(out) < slots:
            age = (f - t) / FPS
            front = age * WAVE_SPEED
            # s'amortit et s'éteint en atteignant le bord
            amp = k * math.exp(-age / 0.8) * (1 - smoothstep((front - R_INNER) / 0.8))
            out.append((front, amp))
    return out + [(0.0, 0.0)] * (slots - len(out))


def arc_rate_at(f):
    """Nouveaux arcs par image : (sur le vortex, entre l'anneau et l'horizon)."""
    if f < T_FORM or f > T_GONE + 0.8 * FPS:
        return 0.0, 0.0
    if f <= T_OPEN:
        return 0.0, 1.2             # l'horizon se forme : l'anneau crépite
    if f <= T_SETTLE:
        return 3.0, 0.5
    if f <= T_HOLD:
        return 2.2, 0.3
    if f <= T_GONE:
        return 3.5, 0.8
    return 0.0, 0.6                 # dernières décharges sur l'horizon


def smoothstep(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)
