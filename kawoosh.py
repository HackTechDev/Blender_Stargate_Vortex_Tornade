"""
Kawoosh (vortex instable) devant un anneau simple — Blender 5.2

Usage :
  blender -b --python kawoosh.py                      # construit la scène et sauve kawoosh.blend
  blender -b --python kawoosh.py -- --render 6,12,20 --out /chemin/dossier [--cycles] [--pct 50]

Axes : la Porte est dans le plan XZ, centrée à l'origine ; le vortex jaillit vers -Y.
Le vortex est un maillage de révolution (entonnoir de tornade à front émoussé) déformé par Geometry Nodes :
  - "Extend" (animé) étire le vortex le long de son axe (0 = rentré, 1 = déployé),
  - des lobes emboîtés (Voronoï 4D sur plusieurs échelles) animés dans le temps font
    « bouillonner » la surface comme une écume en chou-fleur.
"""
import bpy
import math
import os
import random
import sys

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


# « poum-poum » : (instant, largeur, force) de chaque coup, en fraction de battement
BEAT_THUMPS = ((0.20, 0.09, 1.0), (0.46, 0.09, 0.6))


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


def camera_at(f):
    """(position, point visé, focale, secousse en degrés) de la caméra à l'image f."""
    # orbite autour du milieu de la tornade, du trois quarts vers la face
    cx, cy, cz = 0.0, -6.2, -0.3
    az = math.radians(-7.6 - CAM_ORBIT * smoothstep((f - T_SETTLE) / (T_HOLD - T_SETTLE)))
    dist = 21.2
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


def plume_profile(u):
    """Rayon du vortex en fonction de u = z/L (0 = base, 1 = front).
    Entonnoir : étroit à la base, de plus en plus large vers la pointe, front émoussé."""
    body = PLUME_BASE_R + (PLUME_TIP_R - PLUME_BASE_R) * min(u / 0.85, 1.0)
    cap_start = 0.8
    if u > cap_start:
        # fermeture en super-ellipse : front aplati plutôt qu'en dôme
        t = (u - cap_start) / (1.0 - cap_start)
        p = 2.6
        body *= max(0.0, 1.0 - t ** p) ** (1.0 / p)
    return body


# ---------------------------------------------------------------- utilitaires
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    prefs = bpy.context.preferences.edit
    prefs.keyframe_new_interpolation_type = 'LINEAR'


def look_quat(location, target):
    from mathutils import Vector
    return (Vector(target) - Vector(location)).to_track_quat('-Z', 'Y')


def look_at(obj, target):
    obj.rotation_euler = look_quat(obj.location, target).to_euler()


def new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, m.node_tree.nodes, m.node_tree.links


def bsdf_in(bsdf, *names):
    for n in names:
        if n in bsdf.inputs:
            return bsdf.inputs[n]
    raise KeyError(names)


# ---------------------------------------------------------------- géométrie
def build_plume_mesh(rings=300, segs=360):
    # anneaux espacés régulièrement le long du profil (longueur d'arc) : le front plat
    # est ainsi aussi finement maillé que la colonne
    n = 4000
    prof = [(plume_profile(i / n), PLUME_LEN * i / n) for i in range(n + 1)]
    arc = [0.0]
    for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
        arc.append(arc[-1] + math.hypot(r1 - r0, z1 - z0))
    verts, faces = [], []
    k = 0
    for i in range(rings + 1):
        target = arc[-1] * i / (rings + 1)      # le dernier pas rejoint la pointe
        while arc[k + 1] < target:
            k += 1
        t = (target - arc[k]) / (arc[k + 1] - arc[k])
        r = prof[k][0] + t * (prof[k + 1][0] - prof[k][0])
        z = prof[k][1] + t * (prof[k + 1][1] - prof[k][1])
        for j in range(segs):
            a = 2 * math.pi * j / segs
            verts.append((r * math.cos(a), r * math.sin(a), z))
    tip = len(verts)
    verts.append((0, 0, PLUME_LEN))
    for i in range(rings):
        for j in range(segs):
            a = i * segs + j
            b = i * segs + (j + 1) % segs
            faces.append((a, b, b + segs, a + segs))
    last = rings * segs
    for j in range(segs):
        faces.append((last + j, last + (j + 1) % segs, tip))
    me = bpy.data.meshes.new("KawooshMesh")
    me.from_pydata(verts, [], faces)
    for p in me.polygons:
        p.use_smooth = True
    me.update()
    ob = bpy.data.objects.new("Kawoosh", me)
    bpy.context.collection.objects.link(ob)
    ob.rotation_euler = (math.radians(90), 0, 0)   # +Z local -> -Y monde
    return ob


def build_arc_source():
    """Tracés des arcs électriques : lignes brisées ramifiées posées sur le vortex au repos.
    Chaque arc vit quelques images ('arc_on' <= image < 'arc_off') ; Geometry Nodes ne garde
    que les arcs actifs et les déforme comme la surface du vortex."""
    rng = random.Random(5 + 7919 * SEED)
    verts, edges = [], []
    names = ('arc_on', 'arc_off', 'arc_lift', 'arc_w', 'arc_fix')
    data = {k: [] for k in names}
    normals = []

    def zigzag(p, q, rough):
        """Éclair 2D de p à q par déplacement récursif du milieu."""
        pts = [p, q]
        amp = rough * math.dist(p, q)
        while math.dist(pts[0], pts[1]) > 0.06:
            new = [pts[0]]
            for a, b in zip(pts, pts[1:]):
                d = math.dist(a, b) or 1.0
                k = rng.gauss(0, amp) / d
                new += [((a[0] + b[0]) / 2 - (b[1] - a[1]) * k,
                         (a[1] + b[1]) / 2 + (b[0] - a[0]) * k), b]
            pts, amp = new, amp * 0.55
            if len(pts) > 128:
                break
        return pts

    def on_plume(a0, z0, stretch=1.0):
        def f(x, y):                        # x : le long de la circonférence, y : le long de l'axe
            z = min(max(z0 + y * stretch, 0.05), PLUME_LEN * 0.93)
            t = min(z / GATE_PINCH_LEN, 1.0)
            pinch = GATE_PINCH + (1 - GATE_PINCH) * t * t * (3 - 2 * t)
            r = plume_profile(z / PLUME_LEN)
            slope = (plume_profile(z / PLUME_LEN + 1e-3) - r) / (1e-3 * PLUME_LEN)
            a = a0 + x / (r * pinch)
            k = math.hypot(1, slope)
            return ((r * math.cos(a), r * math.sin(a), z),
                    (math.cos(a) / k, math.sin(a) / k, -slope / k))
        return f

    def on_ring(a0):
        def f(x, y):                        # y : distance au bord intérieur, vers le centre
            r = R_INNER + 0.06 - y
            a = a0 + x / R_INNER
            return (r * math.cos(a), r * math.sin(a), 0.1), (0.0, 0.0, 1.0)
        return f

    def add_line(pts, surf, on, off, w0, w1, lift, fix, whip=False):
        n = len(pts) - 1
        for i, p in enumerate(pts):
            t = i / n
            co, no = surf(*p)
            if i:
                edges.append((len(verts) - 1, len(verts)))
            verts.append(co)
            normals.extend(no)
            rise = t ** 1.5 if whip else math.sin(math.pi * t)   # fouet : le bout est projeté
            for k, v in zip(names, (on, off, 0.07 + lift * rise,
                                    w0 + (w1 - w0) * t, fix)):
                data[k].append(v)

    def add_arc(surf, length, heading, on, lift, fix, whip=False):
        off = on + rng.choice((2, 2, 3, 4))
        end = (length * math.cos(heading), length * math.sin(heading))
        main = zigzag((0.0, 0.0), end, 0.16)
        add_line(main, surf, on, off, 1.0, 0.35, lift, fix, whip)
        for _ in range(rng.choice((0, 1, 1, 2, 3))):      # ramifications, plus fines
            s = main[rng.randrange(len(main) // 5, max(len(main) * 4 // 5, 1 + len(main) // 5))]
            h = heading + rng.choice((-1, 1)) * rng.uniform(0.4, 1.1)
            d = length * rng.uniform(0.2, 0.5)
            add_line(zigzag(s, (s[0] + d * math.cos(h), s[1] + d * math.sin(h)), 0.18),
                     surf, on, off, 0.55, 0.15, 0.0, fix)

    def suction_arc(f, a0):
        """Pendant l'aspiration, le corps de la tornade est comprimé contre la Porte : l'arc est
        placé sur la partie encore visible, étiré pour compenser la compression, et fouette
        vers l'extérieur."""
        e = extend_at(f)
        shift = (1 - e) * PLUME_LEN
        head = PLUME_LEN * HEAD_START
        body_end = max(head - shift, 0.0)
        visible = e * PLUME_LEN
        if visible < 0.8:
            return
        nz = rng.uniform(0.3, visible - 0.4)          # hauteur réelle visée, depuis la Porte
        if nz > body_end:                             # dans la tête, qui recule d'un bloc
            z0, stretch = nz + shift, 1.0
        else:                                         # dans le corps, comprimé
            z0, stretch = nz / body_end * head, min(head / body_end, 4.0)
        add_arc(on_plume(a0, z0, stretch), rng.uniform(0.6, 1.6), rng.uniform(0, 2 * math.pi), f,
                rng.uniform(0.4, 1.2), 0.0, whip=True)

    for f in range(FRAME_START, FRAME_END + 1):
        # crépitement irrégulier : des salves séparées par des accalmies
        gust = rng.choice((0.2, 0.5, 1.0, 2.3)) * ARC_RATE
        for rate, ring in zip(arc_rate_at(f), (False, True)):
            count = int(rate * gust + rng.random())
            for _ in range(count if rate else 0):
                a0 = rng.uniform(0, 2 * math.pi)
                if ring:
                    add_arc(on_ring(a0), rng.uniform(0.5, 1.3), math.pi / 2 + rng.uniform(-1.2, 1.2),
                            f, 0.15, 1.0)
                elif f > T_HOLD:
                    suction_arc(f, a0)
                else:
                    add_arc(on_plume(a0, PLUME_LEN * rng.uniform(0.08, 0.88)), rng.uniform(0.6, 2.2),
                            rng.uniform(0, 2 * math.pi), f, rng.choice((0.0, 0.0, 0.15, 0.4)), 0.0)

    me = bpy.data.meshes.new("ArcSource")
    me.from_pydata(verts, edges, [])
    for k in names:
        me.attributes.new(k, 'FLOAT', 'POINT').data.foreach_set('value', data[k])
    me.attributes.new('arc_n', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', normals)
    ob = bpy.data.objects.new("ArcSource", me)
    bpy.context.collection.objects.link(ob)
    ob.hide_render = ob.hide_viewport = True
    return ob


def build_plume_gn(material, spray_material, mist_material, arc_source, arc_materials):
    ng = bpy.data.node_groups.new("KawooshGN", 'GeometryNodeTree')
    itf = ng.interface
    itf.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
    itf.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
    s_ext = itf.new_socket("Extend", in_out='INPUT', socket_type='NodeSocketFloat')
    s_ext.default_value = 1.0
    s_amp = itf.new_socket("Turbulence", in_out='INPUT', socket_type='NodeSocketFloat')
    s_amp.default_value = 1.0
    s_scl = itf.new_socket("Noise Scale", in_out='INPUT', socket_type='NodeSocketFloat')
    s_scl.default_value = 0.5
    s_spd = itf.new_socket("Boil Speed", in_out='INPUT', socket_type='NodeSocketFloat')
    s_spd.default_value = 0.7
    s_spr = itf.new_socket("Spray", in_out='INPUT', socket_type='NodeSocketFloat')
    s_spr.default_value = 0.6
    s_swa = itf.new_socket("Swirl Angle", in_out='INPUT', socket_type='NodeSocketFloat')
    s_swa.default_value = 0.0
    s_twi = itf.new_socket("Twist", in_out='INPUT', socket_type='NodeSocketFloat')
    s_twi.default_value = SWIRL_TWIST
    s_col = itf.new_socket("Collapse", in_out='INPUT', socket_type='NodeSocketFloat')
    s_col.default_value = 0.0
    s_wid = itf.new_socket("Width", in_out='INPUT', socket_type='NodeSocketFloat')
    s_wid.default_value = PLUME_WIDTH
    s_bea = itf.new_socket("Beat Phase", in_out='INPUT', socket_type='NodeSocketFloat')
    s_bea.default_value = -1.0

    N, L = ng.nodes, ng.links
    gi = N.new('NodeGroupInput')
    go = N.new('NodeGroupOutput')
    pos = N.new('GeometryNodeInputPosition')
    nrm = N.new('GeometryNodeInputNormal')
    tim = N.new('GeometryNodeInputSceneTime')
    sep = N.new('ShaderNodeSeparateXYZ')
    L.new(pos.outputs['Position'], sep.inputs[0])

    def math_node(op, a=None, b=None):
        n = N.new('ShaderNodeMath')
        n.operation = op
        for k, v in ((0, a), (1, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[k].default_value = v
            else:
                L.new(v, n.inputs[k])
        return n.outputs[0]

    # --- déploiement « tête en premier » ---------------------------------
    # La tête (z > Lh) est translatée d'un bloc : son bout est à L*Extend.
    # Le corps (z < Lh) s'étire entre la base et l'arrière de la tête,
    # il ne sort qu'une fois la tête entièrement dehors.
    Lh = PLUME_LEN * HEAD_START
    z = sep.outputs['Z']
    shift = math_node('MULTIPLY', math_node('SUBTRACT', 1.0, gi.outputs['Extend']), PLUME_LEN)
    head_z = math_node('SUBTRACT', z, shift)
    body_end = math_node('MAXIMUM', math_node('SUBTRACT', Lh, shift), 0.0)
    body_z = math_node('MULTIPLY', math_node('DIVIDE', z, Lh), body_end)
    is_head = math_node('GREATER_THAN', z, Lh)
    new_z = math_node('ADD', body_z,
                      math_node('MULTIPLY', is_head, math_node('SUBTRACT', head_z, body_z)))
    # --- relief : lobes emboîtés ------------------------------------------
    # Le relief est échantillonné dans un repère attaché au front : la colonne sort et
    # rentre d'un bloc, sans que ses lobes s'écrasent pendant que le maillage s'étire.
    flow = N.new('ShaderNodeCombineXYZ')
    L.new(sep.outputs['X'], flow.inputs['X'])
    L.new(sep.outputs['Y'], flow.inputs['Y'])
    L.new(math_node('SUBTRACT', new_z,
                    math_node('MULTIPLY', gi.outputs['Extend'], PLUME_LEN)), flow.inputs['Z'])
    # SEED décale le temps des bruits : autres lobes, même vitesse de bouillonnement
    cells = math_node('ADD', math_node('MULTIPLY', tim.outputs['Seconds'], gi.outputs['Boil Speed']), 17.3 * SEED)

    # distorsion du domaine : casse la régularité des cellules
    warp = N.new('ShaderNodeTexNoise')
    warp.noise_dimensions = '4D'
    L.new(flow.outputs[0], warp.inputs['Vector'])
    L.new(cells, warp.inputs['W'])
    warp.inputs['Scale'].default_value = 0.7
    warp.inputs['Detail'].default_value = 3.0
    wc = N.new('ShaderNodeVectorMath')
    wc.operation = 'SUBTRACT'
    L.new(warp.outputs['Color'], wc.inputs[0])
    wc.inputs[1].default_value = (0.5, 0.5, 0.5)
    ws = N.new('ShaderNodeVectorMath')
    ws.operation = 'SCALE'
    L.new(wc.outputs[0], ws.inputs[0])
    ws.inputs['Scale'].default_value = 1.0
    wa = N.new('ShaderNodeVectorMath')
    wa.operation = 'ADD'
    L.new(flow.outputs[0], wa.inputs[0])
    L.new(ws.outputs[0], wa.inputs[1])

    def lobes(scale_mul, speed):
        """Dômes arrondis séparés par des creux nets : 1 au sommet d'un lobe, ~0 au creux."""
        v = N.new('ShaderNodeTexVoronoi')
        v.voronoi_dimensions = '4D'
        scl = math_node('MULTIPLY', gi.outputs['Noise Scale'], scale_mul)
        L.new(wa.outputs[0], v.inputs['Vector'])
        L.new(scl, v.inputs['Scale'])
        # W est multiplié par l'échelle dans le nœud : on compense (vitesse en cellules/s)
        L.new(math_node('DIVIDE', math_node('MULTIPLY', cells, speed), scl), v.inputs['W'])
        d = v.outputs['Distance']
        return math_node('MAXIMUM', math_node('SUBTRACT', 1.0, math_node('MULTIPLY', d, d)), 0.0)

    l1, l2, l3, l4 = lobes(1.0, 0.8), lobes(2.3, 1.0), lobes(5.0, 1.3), lobes(10.5, 1.7)
    disp = math_node('MULTIPLY', math_node('SUBTRACT', l1, 0.65), 0.35)
    for lb, k in ((l2, 0.5), (l3, 0.36), (l4, 0.2)):
        disp = math_node('ADD', disp, math_node('MULTIPLY', math_node('SUBTRACT', lb, 0.65), k))
    # effilochage fin : évite l'aspect « plâtre » des lobes trop lisses
    fray = N.new('ShaderNodeTexNoise')
    fray.noise_dimensions = '4D'
    L.new(wa.outputs[0], fray.inputs['Vector'])
    L.new(cells, fray.inputs['W'])
    fray.inputs['Scale'].default_value = 2.2
    fray.inputs['Detail'].default_value = 5.0
    fray.inputs['Roughness'].default_value = 0.7
    disp = math_node('ADD', disp, math_node('MULTIPLY', math_node('SUBTRACT', fray.outputs['Fac'], 0.5), 0.6))
    # spires de la tornade : bandes en hélice, à peine déformées pour rester lisibles
    soft = N.new('ShaderNodeVectorMath')
    soft.operation = 'SCALE'
    L.new(ws.outputs[0], soft.inputs[0])
    soft.inputs['Scale'].default_value = 0.6
    sadd = N.new('ShaderNodeVectorMath')
    sadd.operation = 'ADD'
    L.new(flow.outputs[0], sadd.inputs[0])
    L.new(soft.outputs[0], sadd.inputs[1])
    wsep = N.new('ShaderNodeSeparateXYZ')
    L.new(sadd.outputs[0], wsep.inputs[0])
    ang = math_node('ARCTAN2', wsep.outputs['Y'], wsep.outputs['X'])

    def spiral(count, pitch):
        """Bourrelets arrondis à sillons nets, -0.5 à 0.5 ; count entier (raccord à 360°)."""
        ph = math_node('ADD', math_node('MULTIPLY', ang, float(count)),
                       math_node('MULTIPLY', wsep.outputs['Z'], pitch * count))
        ridge = math_node('ABSOLUTE', math_node('SINE', math_node('MULTIPLY', ph, 0.5)))
        return math_node('SUBTRACT', ridge, 0.5)

    band = spiral(SWIRL_BANDS, SWIRL_PITCH)
    streak = spiral(SWIRL_BANDS * 4, SWIRL_PITCH * 1.15)
    disp = math_node('ADD', disp, math_node('ADD', math_node('MULTIPLY', band, 1.0),
                                            math_node('MULTIPLY', streak, 0.28)))
    # creux (0) / sommets (1), pour le matériau
    crest = math_node('ADD', math_node('MULTIPLY', l1, 0.2),
                      math_node('ADD', math_node('MULTIPLY', l2, 0.35),
                                math_node('ADD', math_node('MULTIPLY', l3, 0.3), math_node('MULTIPLY', l4, 0.15))))
    crest = math_node('ADD', crest, math_node('ADD', math_node('MULTIPLY', band, 0.3),
                                              math_node('MULTIPLY', streak, 0.15)))

    # masque : faible à la base (reste dans l'anneau), fort vers la tête
    mr = N.new('ShaderNodeMapRange')
    mr.clamp = True
    L.new(sep.outputs['Z'], mr.inputs['Value'])
    mr.inputs['From Min'].default_value = 0.0
    mr.inputs['From Max'].default_value = PLUME_LEN * 0.45
    mr.inputs['To Min'].default_value = 0.3
    mr.inputs['To Max'].default_value = 1.0

    amp = math_node('MULTIPLY', gi.outputs['Turbulence'], mr.outputs['Result'])
    # la turbulence suit l'extension (rien ne dépasse quand c'est rentré)
    ext_c = math_node('MINIMUM', math_node('MULTIPLY', gi.outputs['Extend'], 3.0), 1.0)
    amp = math_node('MULTIPLY', amp, ext_c)
    disp = math_node('MULTIPLY', disp, amp)
    # gonflement global léger pendant le jaillissement
    disp = math_node('ADD', disp, math_node('MULTIPLY', math_node('MULTIPLY', mr.outputs['Result'], 0.15), ext_c))

    off = N.new('ShaderNodeVectorMath')
    off.operation = 'SCALE'
    L.new(nrm.outputs['Normal'], off.inputs[0])
    L.new(disp, off.inputs['Scale'])

    # base étroite : le rayon dépend de la distance à la Porte. Le front sort donc fin
    # (il reste dans l'anneau) et prend du volume en s'éloignant.
    pinch = N.new('ShaderNodeMapRange')
    pinch.clamp = True
    pinch.interpolation_type = 'SMOOTHSTEP'
    L.new(new_z, pinch.inputs['Value'])
    pinch.inputs['From Min'].default_value = 0.0
    pinch.inputs['From Max'].default_value = GATE_PINCH_LEN
    pinch.inputs['To Min'].default_value = GATE_PINCH
    pinch.inputs['To Max'].default_value = 1.0
    # retrait (Collapse) : la tornade prend la forme d'un cône, large au ras de la Porte et
    # effilé vers la pointe, comme dans la référence. rayon = CONE_BASE·R·(1 - z/longueur)^CONE_SHAPE
    c = gi.outputs['Collapse']
    full = math_node('MULTIPLY', pinch.outputs['Result'], gi.outputs['Width'])
    rest_r = math_node('MAXIMUM', math_node('SQRT', math_node('ADD', math_node('MULTIPLY', sep.outputs['X'], sep.outputs['X']),
                                                              math_node('MULTIPLY', sep.outputs['Y'], sep.outputs['Y']))), 0.3)
    cur_len = math_node('MAXIMUM', math_node('MULTIPLY', gi.outputs['Extend'], PLUME_LEN), 0.1)
    u = math_node('MINIMUM', math_node('MAXIMUM', math_node('DIVIDE', new_z, cur_len), 0.0), 1.0)
    cone_r = math_node('MULTIPLY', math_node('POWER', math_node('SUBTRACT', 1.0, u), CONE_SHAPE), CONE_BASE * R_INNER)
    cone = math_node('DIVIDE', cone_r, rest_r)
    radial = math_node('ADD', math_node('MULTIPLY', full, math_node('SUBTRACT', 1.0, c)), math_node('MULTIPLY', cone, c))
    # battement de cœur : une onde part de la Porte et gonfle la tornade jusqu'à la pointe
    bx = math_node('SUBTRACT', gi.outputs['Beat Phase'], math_node('MULTIPLY', new_z, BEAT_DELAY / PLUME_LEN))
    beat = 0.0
    for centre, width, force in BEAT_THUMPS:
        d = math_node('DIVIDE', math_node('SUBTRACT', math_node('FRACT', bx), centre), width)
        thump = math_node('EXPONENT', math_node('MULTIPLY', math_node('MULTIPLY', d, d), -1.0))
        beat = math_node('ADD', beat, math_node('MULTIPLY', thump, force))
    beating = math_node('MULTIPLY', math_node('GREATER_THAN', bx, 0.0),
                        math_node('LESS_THAN', bx, float(BEAT_COUNT)))
    beat = math_node('MULTIPLY', beat, beating)
    radial = math_node('MULTIPLY', radial, math_node('ADD', 1.0, math_node('MULTIPLY', beat, BEAT_SWELL)))
    comb = N.new('ShaderNodeCombineXYZ')
    L.new(math_node('MULTIPLY', sep.outputs['X'], radial), comb.inputs['X'])
    L.new(math_node('MULTIPLY', sep.outputs['Y'], radial), comb.inputs['Y'])
    L.new(new_z, comb.inputs['Z'])

    # tourbillon : rotation autour de l'axe, angle animé + torsion en hélice le long du vortex
    theta = math_node('ADD', gi.outputs['Swirl Angle'], math_node('MULTIPLY', z, gi.outputs['Twist']))

    def swirl(vec):
        n = N.new('ShaderNodeVectorRotate')
        n.rotation_type = 'Z_AXIS'
        L.new(vec, n.inputs['Vector'])
        L.new(theta, n.inputs['Angle'])
        return n.outputs['Vector']

    # ondulation de l'axe : nulle à la Porte, maximale vers la pointe
    sway_amp = N.new('ShaderNodeMapRange')
    sway_amp.interpolation_type = 'SMOOTHSTEP'
    L.new(new_z, sway_amp.inputs['Value'])
    sway_amp.inputs['From Min'].default_value = 0.0
    sway_amp.inputs['From Max'].default_value = PLUME_LEN * 0.7
    sway_amp.inputs['To Max'].default_value = SWAY
    sway_ph = math_node('SUBTRACT', math_node('MULTIPLY', new_z, 0.7),
                        math_node('ADD', math_node('MULTIPLY', tim.outputs['Seconds'], 2.2), 1.7 * SEED))
    sway = N.new('ShaderNodeCombineXYZ')
    L.new(math_node('MULTIPLY', math_node('SINE', sway_ph), sway_amp.outputs['Result']), sway.inputs['X'])
    L.new(math_node('MULTIPLY', math_node('COSINE', sway_ph), sway_amp.outputs['Result']), sway.inputs['Y'])

    def place(vec):
        """Position finale : rotation du tourbillon puis ondulation de l'axe."""
        n = N.new('ShaderNodeVectorMath')
        n.operation = 'ADD'
        L.new(swirl(vec), n.inputs[0])
        L.new(sway.outputs[0], n.inputs[1])
        return n.outputs[0]

    add = N.new('ShaderNodeVectorMath')
    add.operation = 'ADD'
    L.new(comb.outputs[0], add.inputs[0])
    L.new(off.outputs[0], add.inputs[1])

    # supprime ce qui est encore derrière l'horizon (évalué sur les positions d'origine)
    dele = N.new('GeometryNodeDeleteGeometry')
    dele.domain = 'POINT'
    L.new(gi.outputs['Geometry'], dele.inputs['Geometry'])
    L.new(math_node('LESS_THAN', new_z, 0.02), dele.inputs['Selection'])

    # coordonnées « de repos » pour le shader : la texture suit la matière qui tourne
    rest = N.new('GeometryNodeStoreNamedAttribute')
    rest.data_type = 'FLOAT_VECTOR'
    rest.inputs['Name'].default_value = 'rest'
    L.new(dele.outputs['Geometry'], rest.inputs['Geometry'])
    L.new(flow.outputs[0], rest.inputs['Value'])
    cst = N.new('GeometryNodeStoreNamedAttribute')
    cst.data_type = 'FLOAT'
    cst.inputs['Name'].default_value = 'crest'
    L.new(rest.outputs['Geometry'], cst.inputs['Geometry'])
    L.new(crest, cst.inputs['Value'])
    bst = N.new('GeometryNodeStoreNamedAttribute')
    bst.data_type = 'FLOAT'
    bst.inputs['Name'].default_value = 'beat'
    L.new(cst.outputs['Geometry'], bst.inputs['Geometry'])
    L.new(beat, bst.inputs['Value'])

    sp = N.new('GeometryNodeSetPosition')
    L.new(bst.outputs['Geometry'], sp.inputs['Geometry'])
    L.new(place(add.outputs[0]), sp.inputs['Position'])

    # ------------------------------------------------ gouttelettes & filaments
    # Les points sont répartis sur le maillage d'origine (graine fixe => pas de
    # scintillement), puis déformés exactement comme la surface du vortex.
    def vmath(op, a, b):
        n = N.new('ShaderNodeVectorMath')
        n.operation = op
        L.new(a, n.inputs[0])
        if b is None:
            return n.outputs[0]
        if op == 'SCALE':
            if isinstance(b, (int, float)):
                n.inputs['Scale'].default_value = b
            else:
                L.new(b, n.inputs['Scale'])
        else:
            L.new(b, n.inputs[1])
        return n.outputs[0]

    def named(name):
        n = N.new('GeometryNodeInputNamedAttribute')
        n.data_type = 'FLOAT_VECTOR'
        n.inputs['Name'].default_value = name
        return n.outputs['Attribute']

    def spray_pass(seed, density, rate, size_min, size_max, build_offset_scale):
        dist = N.new('GeometryNodeDistributePointsOnFaces')
        dist.distribute_method = 'RANDOM'
        L.new(gi.outputs['Geometry'], dist.inputs['Mesh'])
        dist.inputs['Density'].default_value = density
        dist.inputs['Seed'].default_value = seed + 100 * SEED
        st_n = N.new('GeometryNodeStoreNamedAttribute')
        st_n.data_type = 'FLOAT_VECTOR'
        st_n.inputs['Name'].default_value = 'sp_n'
        L.new(dist.outputs['Points'], st_n.inputs['Geometry'])
        L.new(dist.outputs['Normal'], st_n.inputs['Value'])
        rnd = N.new('FunctionNodeRandomValue')
        rnd.data_type = 'FLOAT_VECTOR'
        rnd.inputs['Seed'].default_value = seed + 7 + 100 * SEED
        st_r = N.new('GeometryNodeStoreNamedAttribute')
        st_r.data_type = 'FLOAT_VECTOR'
        st_r.inputs['Name'].default_value = 'sp_r'
        L.new(st_n.outputs['Geometry'], st_r.inputs['Geometry'])
        L.new(rnd.outputs[0], st_r.inputs['Value'])

        nrm_a, rnd_a = named('sp_n'), named('sp_r')
        rs = N.new('ShaderNodeSeparateXYZ')
        L.new(rnd_a, rs.inputs[0])
        # cycle de vie : 0 = vient de jaillir, 1 = disparaît
        life = math_node('FRACT', math_node('ADD', math_node('MULTIPLY', tim.outputs['Seconds'], rate), rs.outputs['Y']))
        size = math_node('ADD', size_min, math_node('MULTIPLY', rs.outputs['Z'], size_max - size_min))
        size = math_node('MULTIPLY', size, ext_c)
        offset, scale, direction = build_offset_scale(life, size, rs, mr.outputs['Result'], nrm_a)
        base = vmath('ADD', comb.outputs[0], vmath('SCALE', nrm_a, disp))
        final = place(vmath('ADD', base, vmath('SCALE', direction, offset)))
        direction = swirl(direction)

        # garder : une part des points selon « Spray », jamais derrière l'horizon
        fs = N.new('ShaderNodeSeparateXYZ')
        L.new(final, fs.inputs[0])
        # grappes : seules les zones où un bruit animé est fort projettent
        cl = N.new('ShaderNodeTexNoise')
        cl.noise_dimensions = '4D'
        L.new(pos.outputs['Position'], cl.inputs['Vector'])
        L.new(math_node('ADD', math_node('MULTIPLY', tim.outputs['Seconds'], 0.8), 5.1 * SEED), cl.inputs['W'])
        cl.inputs['Scale'].default_value = 0.35
        cl.inputs['Detail'].default_value = 1.0
        drop = math_node('MAXIMUM', math_node('GREATER_THAN', rs.outputs['X'], gi.outputs['Spray']),
                         math_node('LESS_THAN', fs.outputs['Z'], 0.1))
        drop = math_node('MAXIMUM', drop, math_node('LESS_THAN', cl.outputs['Fac'], 0.53))
        dl = N.new('GeometryNodeDeleteGeometry')
        dl.domain = 'POINT'
        L.new(st_r.outputs['Geometry'], dl.inputs['Geometry'])
        L.new(drop, dl.inputs['Selection'])

        ico = N.new('GeometryNodeMeshIcoSphere')
        ico.inputs['Radius'].default_value = 1.0
        ico.inputs['Subdivisions'].default_value = 2
        smat = N.new('GeometryNodeSetMaterial')
        smat.inputs['Material'].default_value = spray_material
        L.new(ico.outputs['Mesh'], smat.inputs['Geometry'])
        smooth = N.new('GeometryNodeSetShadeSmooth')
        L.new(smat.outputs['Geometry'], smooth.inputs['Geometry'])
        rot = N.new('FunctionNodeAlignRotationToVector')
        rot.axis = 'Z'
        L.new(direction, rot.inputs['Vector'])
        inst = N.new('GeometryNodeInstanceOnPoints')
        L.new(dl.outputs['Geometry'], inst.inputs['Points'])
        L.new(smooth.outputs['Geometry'], inst.inputs['Instance'])
        L.new(rot.outputs['Rotation'], inst.inputs['Rotation'])
        L.new(scale, inst.inputs['Scale'])
        spp = N.new('GeometryNodeSetPosition')
        L.new(inst.outputs['Instances'], spp.inputs['Geometry'])
        L.new(final, spp.inputs['Position'])
        return spp.outputs['Geometry']

    def droplets(life, size, rs, head, nrm):
        # gouttes rondes qui s'éloignent puis rétrécissent
        reach = math_node('MULTIPLY', math_node('ADD', 0.4, math_node('MULTIPLY', rs.outputs['Z'], 1.3)), head)
        offset = math_node('ADD', 0.15, math_node('MULTIPLY', math_node('POWER', life, 0.7), reach))
        s = math_node('MULTIPLY', size, math_node('POWER', math_node('SUBTRACT', 1.0, life), 0.6))
        sv = N.new('ShaderNodeCombineXYZ')
        for k in ('X', 'Y'):
            L.new(s, sv.inputs[k])
        L.new(math_node('MULTIPLY', s, 1.3), sv.inputs['Z'])
        return offset, sv.outputs[0], nrm

    def filaments(life, size, rs, head, nrm):
        # gouttes très étirées, enracinées dans la surface, qui poussent puis se résorbent
        grow = math_node('SINE', math_node('MULTIPLY', life, math.pi))
        s = math_node('MULTIPLY', math_node('MULTIPLY', size, grow), head)   # fins près de la Porte
        stretch = math_node('ADD', 2.5, math_node('MULTIPLY', rs.outputs['Z'], 5.0))
        stretch = math_node('MULTIPLY', stretch, math_node('ADD', 0.4, head))
        length = math_node('MULTIPLY', s, stretch)
        offset = math_node('ADD', math_node('MULTIPLY', life, 0.25), math_node('MULTIPLY', length, 0.55))
        sv = N.new('ShaderNodeCombineXYZ')
        for k in ('X', 'Y'):
            L.new(s, sv.inputs[k])
        L.new(length, sv.inputs['Z'])
        # inclinaison vers l'arrière (vers la Porte = -Z local), soufflés par le jet :
        # dir = normalize(normale - k·Z), k entre 0.6 et 1.5 (≈ 30° à 55°)
        k = math_node('ADD', 0.6, math_node('MULTIPLY', rs.outputs['X'], 0.9))
        back = N.new('ShaderNodeCombineXYZ')
        L.new(math_node('MULTIPLY', k, -1.0), back.inputs['Z'])
        direction = vmath('NORMALIZE', vmath('ADD', nrm, back.outputs[0]), None)
        return offset, sv.outputs[0], direction

    join = N.new('GeometryNodeJoinGeometry')
    L.new(sp.outputs['Geometry'], join.inputs[0])
    L.new(spray_pass(11, 18.0, 0.9, 0.010, 0.038, droplets), join.inputs[0])
    L.new(spray_pass(23, 7.0, 1.7, 0.008, 0.020, filaments), join.inputs[0])

    # ------------------------------------------------ brume (volume)
    # Des points répartis sur le maillage d'origine (stables), poussés un peu vers
    # l'extérieur et déformés comme la surface, sont convertis en volume de brouillard.
    mdist = N.new('GeometryNodeDistributePointsOnFaces')
    mdist.distribute_method = 'RANDOM'
    L.new(gi.outputs['Geometry'], mdist.inputs['Mesh'])
    mdist.inputs['Density'].default_value = 14.0
    mdist.inputs['Seed'].default_value = 41 + 100 * SEED
    mst_n = N.new('GeometryNodeStoreNamedAttribute')
    mst_n.data_type = 'FLOAT_VECTOR'
    mst_n.inputs['Name'].default_value = 'mi_n'
    L.new(mdist.outputs['Points'], mst_n.inputs['Geometry'])
    L.new(mdist.outputs['Normal'], mst_n.inputs['Value'])
    mrnd = N.new('FunctionNodeRandomValue')
    mrnd.data_type = 'FLOAT_VECTOR'
    mrnd.inputs['Seed'].default_value = 43 + 100 * SEED
    mst_r = N.new('GeometryNodeStoreNamedAttribute')
    mst_r.data_type = 'FLOAT_VECTOR'
    mst_r.inputs['Name'].default_value = 'mi_r'
    L.new(mst_n.outputs['Geometry'], mst_r.inputs['Geometry'])
    L.new(mrnd.outputs[0], mst_r.inputs['Value'])
    mn, mrs = named('mi_n'), N.new('ShaderNodeSeparateXYZ')
    L.new(named('mi_r'), mrs.inputs[0])
    # dérive lente vers l'extérieur, en cycle
    mlife = math_node('FRACT', math_node('ADD', math_node('MULTIPLY', tim.outputs['Seconds'], 0.45), mrs.outputs['Y']))
    moff = math_node('ADD', math_node('ADD', -0.05, math_node('MULTIPLY', mrs.outputs['Z'], 0.2)),
                     math_node('MULTIPLY', mlife, 0.3))
    mbase = vmath('ADD', comb.outputs[0], vmath('SCALE', mn, disp))
    mfinal = place(vmath('ADD', mbase, vmath('SCALE', mn, moff)))
    mfs = N.new('ShaderNodeSeparateXYZ')
    L.new(mfinal, mfs.inputs[0])
    mdel = N.new('GeometryNodeDeleteGeometry')
    mdel.domain = 'POINT'
    L.new(mst_r.outputs['Geometry'], mdel.inputs['Geometry'])
    L.new(math_node('LESS_THAN', mfs.outputs['Z'], 0.25), mdel.inputs['Selection'])
    msp = N.new('GeometryNodeSetPosition')
    L.new(mdel.outputs['Geometry'], msp.inputs['Geometry'])
    L.new(mfinal, msp.inputs['Position'])
    p2v = N.new('GeometryNodePointsToVolume')
    L.new(msp.outputs['Geometry'], p2v.inputs['Points'])
    p2v.inputs['Density'].default_value = 1.0
    try:
        p2v.inputs['Resolution Mode'].default_value = 'Size'
    except TypeError:
        p2v.inputs['Resolution Mode'].default_value = 'VOXEL_SIZE'
    p2v.inputs['Voxel Size'].default_value = 0.09
    # rayon : grossit avec l'âge (la brume se diffuse), nul quand le vortex est rentré
    mrad = math_node('MULTIPLY', math_node('ADD', 0.14, math_node('ADD', math_node('MULTIPLY', mrs.outputs['X'], 0.14),
                                                                   math_node('MULTIPLY', mlife, 0.14))), ext_c)
    L.new(mrad, p2v.inputs['Radius'])
    mmat = N.new('GeometryNodeSetMaterial')
    mmat.inputs['Material'].default_value = mist_material
    L.new(p2v.outputs['Volume'], mmat.inputs['Geometry'])
    L.new(mmat.outputs['Geometry'], join.inputs[0])

    # ------------------------------------------------ crépitements électriques
    def arc_attr(name):
        n = N.new('GeometryNodeInputNamedAttribute')
        n.data_type = 'FLOAT'
        n.inputs['Name'].default_value = name
        return n.outputs['Attribute']

    src = N.new('GeometryNodeObjectInfo')
    src.transform_space = 'ORIGINAL'
    src.inputs['Object'].default_value = arc_source
    frame = tim.outputs['Frame']
    fixed = arc_attr('arc_fix')
    # inactif, ou encore derrière l'horizon (sauf arcs de l'anneau)
    off_time = math_node('MAXIMUM', math_node('LESS_THAN', frame, math_node('SUBTRACT', arc_attr('arc_on'), 0.5)),
                         math_node('GREATER_THAN', frame, math_node('SUBTRACT', arc_attr('arc_off'), 0.5)))
    behind = math_node('MULTIPLY', math_node('LESS_THAN', new_z, 0.1), math_node('SUBTRACT', 1.0, fixed))
    adel = N.new('GeometryNodeDeleteGeometry')
    adel.domain = 'POINT'
    L.new(src.outputs['Geometry'], adel.inputs['Geometry'])
    L.new(math_node('MAXIMUM', off_time, behind), adel.inputs['Selection'])
    # l'arc se tord d'une image à l'autre
    jit = N.new('ShaderNodeTexNoise')
    jit.noise_dimensions = '4D'
    L.new(pos.outputs['Position'], jit.inputs['Vector'])
    L.new(math_node('ADD', math_node('MULTIPLY', frame, 3.7), 31.0 * SEED), jit.inputs['W'])
    jit.inputs['Scale'].default_value = 3.0
    jit.inputs['Detail'].default_value = 3.0
    jc = N.new('ShaderNodeVectorMath')
    jc.operation = 'SUBTRACT'
    L.new(jit.outputs['Color'], jc.inputs[0])
    jc.inputs[1].default_value = (0.5, 0.5, 0.5)
    jitter = vmath('SCALE', jc.outputs[0], 0.22)
    an = named('arc_n')
    lifted = vmath('SCALE', an, arc_attr('arc_lift'))
    on_plume = place(vmath('ADD', vmath('ADD', comb.outputs[0], vmath('SCALE', an, disp)),
                           vmath('ADD', lifted, jitter)))
    on_ring = vmath('ADD', vmath('ADD', pos.outputs['Position'], lifted), jitter)
    amix = N.new('ShaderNodeMix')
    amix.data_type = 'VECTOR'
    L.new(fixed, amix.inputs[0])
    vec_in = [k for k in amix.inputs if k.type == 'VECTOR' and k.name in 'AB']
    L.new(on_plume, vec_in[0])
    L.new(on_ring, vec_in[1])
    asp = N.new('GeometryNodeSetPosition')
    L.new(adel.outputs['Geometry'], asp.inputs['Geometry'])
    L.new(next(k for k in amix.outputs if k.type == 'VECTOR'), asp.inputs['Position'])
    m2c = N.new('GeometryNodeMeshToCurve')
    L.new(asp.outputs['Geometry'], m2c.inputs['Mesh'])
    # cœur fin et blanc, entouré d'un halo transparent
    for mat, radius, sides in ((arc_materials[0], ARC_WIDTH, 6), (arc_materials[1], ARC_WIDTH * 11, 12)):
        circ = N.new('GeometryNodeCurvePrimitiveCircle')
        circ.inputs['Resolution'].default_value = sides
        circ.inputs['Radius'].default_value = radius
        c2m = N.new('GeometryNodeCurveToMesh')
        L.new(m2c.outputs['Curve'], c2m.inputs['Curve'])
        L.new(circ.outputs['Curve'], c2m.inputs['Profile Curve'])
        L.new(arc_attr('arc_w'), c2m.inputs['Scale'])
        amat = N.new('GeometryNodeSetMaterial')
        amat.inputs['Material'].default_value = mat
        L.new(c2m.outputs['Mesh'], amat.inputs['Geometry'])
        L.new(amat.outputs['Geometry'], join.inputs[0])

    L.new(join.outputs['Geometry'], go.inputs['Geometry'])
    return ng, {k.name: k.identifier for k in (s_ext, s_spr, s_swa, s_col, s_bea)}


def build_ring():
    bpy.ops.mesh.primitive_torus_add(major_radius=RING_MAJOR, minor_radius=RING_MINOR,
                                     major_segments=128, minor_segments=32)
    ring = bpy.context.active_object
    ring.name = "Ring"
    ring.rotation_euler = (math.radians(90), 0, 0)
    ring.scale = (1, 1, 0.55)   # anneau plus plat que profond
    bpy.ops.object.shade_smooth()
    m, n, l = new_mat("RingMetal")
    b = n['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.11, 0.11, 0.12, 1)
    b.inputs['Metallic'].default_value = 0.85
    b.inputs['Roughness'].default_value = 0.38
    ring.data.materials.append(m)
    return ring


def build_horizon():
    """Horizon des événements : disque d'eau lumineuse en tourbillon.
    Pilotes animés (nœuds Valeur) : 'open' (formation depuis le bord), 'flash', 'swirl' (angle)."""
    bpy.ops.mesh.primitive_circle_add(vertices=128, radius=R_INNER + 0.02, fill_type='NGON')
    disc = bpy.context.active_object
    disc.name = "EventHorizon"
    disc.rotation_euler = (math.radians(90), 0, 0)
    m, n, l = new_mat("HorizonMat")
    b = n['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.15, 0.35, 0.75, 1)
    b.inputs['Roughness'].default_value = 0.05
    bsdf_in(b, 'Emission Color', 'Emission').default_value = (0.35, 0.6, 1.0, 1)

    def val(name, v):
        nd = n.new('ShaderNodeValue')
        nd.name = nd.label = name
        nd.outputs[0].default_value = v
        return nd

    def mth(op, a, b2=None):
        nd = n.new('ShaderNodeMath')
        nd.operation = op
        for k, v in ((0, a), (1, b2)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                nd.inputs[k].default_value = v
            else:
                l.new(v, nd.inputs[k])
        return nd.outputs[0]

    v_open, v_flash, v_swirl = val('open', 1.0), val('flash', 1.0), val('swirl', 0.0)
    waves = [(val('wave%d_r' % i, 0.0), val('wave%d_a' % i, 0.0)) for i in range(2)]
    v_calm = val('calm', 0.0)
    v_time = val('time', 0.0)
    v_time.outputs[0].driver_add('default_value').driver.expression = 'frame/24'

    coord = n.new('ShaderNodeTexCoord')
    sxyz = n.new('ShaderNodeSeparateXYZ')
    l.new(coord.outputs['Object'], sxyz.inputs[0])
    flat = n.new('ShaderNodeCombineXYZ')
    l.new(sxyz.outputs['X'], flat.inputs['X'])
    l.new(sxyz.outputs['Y'], flat.inputs['Y'])
    ln = n.new('ShaderNodeVectorMath')
    ln.operation = 'LENGTH'
    l.new(flat.outputs[0], ln.inputs[0])
    r = mth('DIVIDE', ln.outputs['Value'], R_INNER)          # 0 au centre, 1 au bord
    inv = mth('MAXIMUM', mth('SUBTRACT', 1.0, r), 0.0)

    # tourbillon : spirale figée (plus serrée au centre) + rotation animée plus rapide au centre
    angle = mth('ADD', mth('MULTIPLY', mth('POWER', inv, 2.0), 5.0),
                mth('MULTIPLY', v_swirl.outputs[0], mth('SUBTRACT', 1.2, r)))
    angle = mth('MULTIPLY', angle, mth('SUBTRACT', 1.0, mth('MULTIPLY', v_calm.outputs[0], 0.8)))
    rot = n.new('ShaderNodeVectorRotate')
    rot.rotation_type = 'Z_AXIS'
    l.new(coord.outputs['Object'], rot.inputs['Vector'])
    l.new(angle, rot.inputs['Angle'])

    tex = n.new('ShaderNodeTexNoise')
    tex.noise_dimensions = '4D'
    tex.inputs['Scale'].default_value = 1.4
    tex.inputs['Detail'].default_value = 4
    drv = tex.inputs['W'].driver_add('default_value').driver
    drv.expression = 'frame/24*0.6 + %g' % (13.1 * SEED)
    l.new(rot.outputs['Vector'], tex.inputs['Vector'])

    ramp = n.new('ShaderNodeMapRange')
    l.new(tex.outputs['Fac'], ramp.inputs['Value'])
    ramp.inputs['From Min'].default_value = 0.35
    ramp.inputs['From Max'].default_value = 0.7
    ramp.inputs['To Min'].default_value = 0.6
    ramp.inputs['To Max'].default_value = 3.0
    # ondes concentriques : crête lumineuse qui file du centre vers le bord
    rm = mth('MULTIPLY', r, R_INNER)
    height, crest = 0.0, 0.0
    for v_r, v_a in waves:
        d = mth('SUBTRACT', rm, v_r.outputs[0])
        env = mth('MULTIPLY', mth('EXPONENT', mth('MULTIPLY', mth('MULTIPLY', d, d), -1 / 0.5 ** 2)), v_a.outputs[0])
        ripple = mth('MULTIPLY', mth('SINE', mth('MULTIPLY', d, 2 * math.pi / 0.55)), env)
        height = mth('ADD', height, ripple)
        crest = mth('ADD', crest, mth('MAXIMUM', ripple, 0.0))
    # eau calme : vaguelettes concentriques lentes, irrégulières, qui partent du centre
    calm_ph = mth('SUBTRACT', mth('MULTIPLY', rm, 2 * math.pi / 0.7), mth('MULTIPLY', v_time.outputs[0], 2 * math.pi * 0.6))
    calm_w = mth('MULTIPLY', mth('SINE', mth('ADD', calm_ph, mth('MULTIPLY', tex.outputs['Fac'], 4.0))),
                 mth('MULTIPLY', v_calm.outputs[0], 0.35 * CALM_RIPPLE))
    height = mth('ADD', height, calm_w)
    crest = mth('ADD', crest, mth('MULTIPLY', mth('MAXIMUM', calm_w, 0.0), 0.6))
    # l'horizon sature au blanc : l'onde doit assombrir ses creux pour se voir
    glow = mth('MULTIPLY', ramp.outputs['Result'],
               mth('MAXIMUM', mth('ADD', 1.0, mth('ADD', mth('MULTIPLY', height, 1.7),
                                                     mth('MULTIPLY', crest, 0.6))), 0.05))
    l.new(mth('MULTIPLY', glow, v_flash.outputs[0]), bsdf_in(b, 'Emission Strength'))
    bump = n.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.6
    l.new(mth('ADD', tex.outputs['Fac'], mth('MULTIPLY', height, 0.5)), bump.inputs['Height'])
    l.new(bump.outputs['Normal'], b.inputs['Normal'])

    # formation : l'eau apparaît au bord et se referme vers le centre (bord irrégulier)
    edge = mth('MULTIPLY', mth('SUBTRACT', 1.0, v_open.outputs[0]), 1.1)
    r_noisy = mth('ADD', r, mth('MULTIPLY', mth('SUBTRACT', tex.outputs['Fac'], 0.5), 0.25))
    vis = n.new('ShaderNodeMapRange')
    vis.clamp = True
    l.new(r_noisy, vis.inputs['Value'])
    l.new(mth('SUBTRACT', edge, 0.06), vis.inputs['From Min'])
    l.new(edge, vis.inputs['From Max'])
    transp = n.new('ShaderNodeBsdfTransparent')
    mix = n.new('ShaderNodeMixShader')
    l.new(vis.outputs['Result'], mix.inputs['Fac'])
    l.new(transp.outputs[0], mix.inputs[1])
    l.new(b.outputs[0], mix.inputs[2])
    out = n['Material Output']
    l.new(mix.outputs[0], out.inputs['Surface'])
    disc.data.materials.append(m)
    return {'open': v_open, 'flash': v_flash, 'swirl': v_swirl, 'waves': waves, 'calm': v_calm}


def plume_material():
    """Écume dense : diffuse et mate, éclairée de l'intérieur, creux bleus / sommets blancs."""
    m, n, l = new_mat("KawooshMat")
    b = n['Principled BSDF']
    b.inputs['Roughness'].default_value = 0.85
    bsdf_in(b, 'Specular IOR Level', 'Specular').default_value = 0.2
    # diffusion interne : adoucit le modelé comme dans un nuage
    bsdf_in(b, 'Subsurface Weight', 'Subsurface').default_value = 0.6
    b.inputs['Subsurface Radius'].default_value = (0.5, 0.75, 1.0)
    b.inputs['Subsurface Scale'].default_value = 0.25

    def attr(name):                         # attributs écrits par Geometry Nodes
        nd = n.new('ShaderNodeAttribute')
        nd.attribute_name = name
        return nd
    rest, crest = attr('rest'), attr('crest')

    fine = n.new('ShaderNodeTexNoise')
    fine.inputs['Scale'].default_value = 5.0
    fine.inputs['Detail'].default_value = 8
    fine.inputs['Roughness'].default_value = 0.65
    l.new(rest.outputs['Vector'], fine.inputs['Vector'])

    # creux / sommets, un peu brouillés par le bruit fin
    h = n.new('ShaderNodeMath')
    h.operation = 'MULTIPLY_ADD'
    l.new(fine.outputs['Fac'], h.inputs[0])
    h.inputs[1].default_value = 0.35
    l.new(crest.outputs['Fac'], h.inputs[2])
    mr = n.new('ShaderNodeMapRange')
    mr.interpolation_type = 'SMOOTHSTEP'
    l.new(h.outputs[0], mr.inputs['Value'])
    mr.inputs['From Min'].default_value = 0.6
    mr.inputs['From Max'].default_value = 1.05

    def ramp(c0, c1):
        cr = n.new('ShaderNodeValToRGB')
        l.new(mr.outputs['Result'], cr.inputs['Fac'])
        cr.color_ramp.elements[0].color = c0
        cr.color_ramp.elements[1].color = c1
        return cr.outputs['Color']
    l.new(ramp((0.46, 0.58, 0.78, 1), (0.93, 0.96, 1.0, 1)), b.inputs['Base Color'])
    l.new(ramp((0.07, 0.13, 0.27, 1), (0.22, 0.31, 0.46, 1)), bsdf_in(b, 'Emission Color', 'Emission'))
    # la matière baigne dans la lumière de l'horizon : lueur qui décroît en s'éloignant
    # de la Porte (plan Y = 0, vortex vers -Y)
    geo = n.new('ShaderNodeNewGeometry')
    sxyz = n.new('ShaderNodeSeparateXYZ')
    l.new(geo.outputs['Position'], sxyz.inputs[0])
    glow = n.new('ShaderNodeMapRange')
    glow.interpolation_type = 'SMOOTHSTEP'
    l.new(sxyz.outputs['Y'], glow.inputs['Value'])
    glow.inputs['From Min'].default_value = -5.0
    glow.inputs['From Max'].default_value = 0.0
    glow.inputs['To Min'].default_value = 0.8
    glow.inputs['To Max'].default_value = 2.6
    # ... et s'illumine au passage de chaque battement
    pulse = n.new('ShaderNodeMath')
    pulse.operation = 'MULTIPLY_ADD'
    l.new(attr('beat').outputs['Fac'], pulse.inputs[0])
    pulse.inputs[1].default_value = BEAT_GLOW
    pulse.inputs[2].default_value = 1.0
    lit = n.new('ShaderNodeMath')
    lit.operation = 'MULTIPLY'
    l.new(glow.outputs['Result'], lit.inputs[0])
    l.new(pulse.outputs[0], lit.inputs[1])
    l.new(lit.outputs[0], bsdf_in(b, 'Emission Strength'))

    bump = n.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.5
    bump.inputs['Distance'].default_value = 0.06
    l.new(fine.outputs['Fac'], bump.inputs['Height'])
    l.new(bump.outputs['Normal'], b.inputs['Normal'])
    return m


def spray_material():
    """Embruns : gouttelettes blanches et mates, légèrement lumineuses."""
    m, n, l = new_mat("SprayMat")
    b = n['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.85, 0.93, 1.0, 1)
    b.inputs['Roughness'].default_value = 0.5
    bsdf_in(b, 'Emission Color', 'Emission').default_value = (0.4, 0.62, 1.0, 1)
    bsdf_in(b, 'Emission Strength').default_value = 0.7
    return m


def arc_materials():
    """Arcs électriques : (cœur blanc bleuté très lumineux, halo bleu-violet qui s'estompe au bord)."""
    core, n, l = new_mat("ArcCore")
    n.remove(n['Principled BSDF'])
    em = n.new('ShaderNodeEmission')
    em.inputs['Color'].default_value = (0.45, 0.62, 1.0, 1)
    em.inputs['Strength'].default_value = 22.0
    l.new(em.outputs[0], n['Material Output'].inputs['Surface'])

    halo, n, l = new_mat("ArcHalo")
    n.remove(n['Principled BSDF'])
    halo.surface_render_method = 'BLENDED'
    em = n.new('ShaderNodeEmission')
    em.inputs['Color'].default_value = (0.12, 0.22, 1.0, 1)
    lw = n.new('ShaderNodeLayerWeight')
    lw.inputs['Blend'].default_value = 0.5
    face = n.new('ShaderNodeMath')          # 1 face à la caméra, 0 au bord du tube
    face.operation = 'SUBTRACT'
    face.inputs[0].default_value = 1.0
    l.new(lw.outputs['Facing'], face.inputs[1])
    pw = n.new('ShaderNodeMath')
    pw.operation = 'POWER'
    l.new(face.outputs[0], pw.inputs[0])
    pw.inputs[1].default_value = 3.0
    st = n.new('ShaderNodeMath')
    st.operation = 'MULTIPLY'
    l.new(pw.outputs[0], st.inputs[0])
    st.inputs[1].default_value = 4.0
    l.new(st.outputs[0], em.inputs['Strength'])
    add = n.new('ShaderNodeAddShader')
    l.new(em.outputs[0], add.inputs[0])
    l.new(n.new('ShaderNodeBsdfTransparent').outputs[0], add.inputs[1])
    l.new(add.outputs[0], n['Material Output'].inputs['Surface'])
    return core, halo


def mist_material(name, density_scale, noise_scale, radial=None, grid=None):
    """Brume bleutée : volume dont la densité est modulée par un bruit animé.
    Renvoie (matériau, nœud Valeur 'amount' à animer)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    n.remove(n['Principled BSDF'])
    vol = n.new('ShaderNodeVolumePrincipled')
    vol.inputs['Color'].default_value = (0.78, 0.87, 1.0, 1)
    vol.inputs['Anisotropy'].default_value = 0.3
    vol.inputs['Emission Color'].default_value = (0.45, 0.65, 1.0, 1)
    amount = n.new('ShaderNodeValue')
    amount.name = amount.label = 'amount'
    coord = n.new('ShaderNodeTexCoord')
    tex = n.new('ShaderNodeTexNoise')
    tex.noise_dimensions = '4D'
    tex.inputs['Scale'].default_value = noise_scale
    tex.inputs['Detail'].default_value = 4
    tex.inputs['W'].driver_add('default_value').driver.expression = 'frame/24*0.5 + %g' % (7.7 * SEED)
    l.new(coord.outputs['Object'], tex.inputs['Vector'])
    mr = n.new('ShaderNodeMapRange')
    mr.clamp = True
    l.new(tex.outputs['Fac'], mr.inputs['Value'])
    mr.inputs['From Min'].default_value = 0.38
    mr.inputs['From Max'].default_value = 0.72
    d = n.new('ShaderNodeMath')
    d.operation = 'MULTIPLY'
    l.new(mr.outputs['Result'], d.inputs[0])
    l.new(amount.outputs[0], d.inputs[1])
    out = d
    if radial is not None:
        # atténuation radiale (sphère de rayon 'radial' autour de l'origine de l'objet)
        ln = n.new('ShaderNodeVectorMath')
        ln.operation = 'LENGTH'
        l.new(coord.outputs['Object'], ln.inputs[0])
        fall = n.new('ShaderNodeMapRange')
        fall.clamp = True
        l.new(ln.outputs['Value'], fall.inputs['Value'])
        fall.inputs['From Min'].default_value = 0.0
        fall.inputs['From Max'].default_value = radial
        fall.inputs['To Min'].default_value = 1.0
        fall.inputs['To Max'].default_value = 0.0
        out = n.new('ShaderNodeMath')
        out.operation = 'MULTIPLY'
        l.new(d.outputs[0], out.inputs[0])
        l.new(fall.outputs['Result'], out.inputs[1])
    sc = n.new('ShaderNodeMath')
    sc.operation = 'MULTIPLY'
    l.new(out.outputs[0], sc.inputs[0])
    sc.inputs[1].default_value = density_scale
    if grid:
        # densité de la grille produite par Geometry Nodes (Points to Volume)
        ga = n.new('ShaderNodeAttribute')
        ga.attribute_name = grid
        gm = n.new('ShaderNodeMath')
        gm.operation = 'MULTIPLY'
        l.new(sc.outputs[0], gm.inputs[0])
        l.new(ga.outputs['Fac'], gm.inputs[1])
        sc = gm
    vol.inputs['Density Attribute'].default_value = ''
    l.new(sc.outputs[0], vol.inputs['Density'])
    # légère lueur, proportionnelle à la densité (une émission constante remplirait
    # toute la boîte englobante du volume)
    em = n.new('ShaderNodeMath')
    em.operation = 'MULTIPLY'
    l.new(sc.outputs[0], em.inputs[0])
    em.inputs[1].default_value = 0.25
    l.new(em.outputs[0], vol.inputs['Emission Strength'])
    l.new(vol.outputs[0], n['Material Output'].inputs['Volume'])
    return m, amount


def build_haze():
    """Nuage résiduel devant l'horizon (volume dans un cylindre)."""
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=4.2, depth=4.5, location=(0, -2.0, 0),
                                        rotation=(math.radians(90), 0, 0))
    haze = bpy.context.active_object
    haze.name = "Haze"
    m, amount = mist_material("HazeMat", 0.25, 0.55, radial=3.6)
    haze.data.materials.append(m)
    return amount


# ---------------------------------------------------------------- compositeur
def add_bloom(ng, image):
    """Ajoute la lueur (Glare en mode Bloom) derrière la prise 'image' ; renvoie l'image finale."""
    g = ng.nodes.new('CompositorNodeGlare')
    ng.links.new(image, g.inputs['Image'])
    g.inputs['Type'].default_value = 'Bloom'
    g.inputs['Quality'].default_value = 'High'
    g.inputs['Threshold'].default_value = BLOOM_THRESHOLD
    g.inputs['Smoothness'].default_value = 0.5      # entrée progressive : pas de lueur qui « clignote »
    g.inputs['Strength'].default_value = BLOOM_STRENGTH
    g.inputs['Size'].default_value = BLOOM_SIZE
    return g.outputs['Image']


def build_compositor(scn):
    """Compositeur : image rendue + lueur sur les zones très lumineuses (arcs, flash, horizon)."""
    if BLOOM_STRENGTH <= 0:
        return
    ng = bpy.data.node_groups.new("Compositing", 'CompositorNodeTree')
    ng.interface.new_socket("Image", in_out='OUTPUT', socket_type='NodeSocketColor')
    rl = ng.nodes.new('CompositorNodeRLayers')
    out = ng.nodes.new('NodeGroupOutput')
    ng.links.new(add_bloom(ng, rl.outputs['Image']), out.inputs[0])
    scn.compositing_node_group = ng
    scn.render.use_compositing = True


# ---------------------------------------------------------------- scène
def build_scene():
    reset_scene()
    scn = bpy.context.scene
    scn.render.fps = FPS
    scn.frame_start, scn.frame_end = FRAME_START, FRAME_END

    build_ring()
    hz = build_horizon()

    plume = build_plume_mesh()
    pmat = plume_material()
    mmat, mist_amount = mist_material("MistMat", 2.2, 0.8, grid='density')
    haze_amount = build_haze()
    ng, ids = build_plume_gn(pmat, spray_material(), mmat, build_arc_source(), arc_materials())
    mod = plume.modifiers.new("Kawoosh", 'NODES')
    mod.node_group = ng
    plume.data.materials.append(pmat)

    # lumière interne qui suit le vortex
    bpy.ops.object.light_add(type='POINT', location=(0, -3.0, 0))
    inner = bpy.context.active_object
    inner.name = "KawooshGlow"
    inner.data.color = (0.5, 0.72, 1.0)
    inner.data.shadow_soft_size = 2.0

    swirl_angle = 0.0
    events = wave_events()
    for f in range(FRAME_START, FRAME_END + 1):
        e = extend_at(f) + 0.2 * BEAT_SWELL * beat_at(f, 1.0)      # la pointe avance un peu à chaque battement
        if f > FRAME_START:
            swirl_angle += swirl_speed(f) / FPS
        for name, val in (("Extend", e), ("Spray", spray_at(f) + BEAT_SPRAY * beat_at(f, 0.5)),
                          ("Swirl Angle", swirl_angle), ("Collapse", collapse_at(f)),
                          ("Beat Phase", beat_phase_at(f))):
            sock = getattr(mod.properties.inputs, ids[name])   # API Blender 5.x
            sock.value = val
            sock.keyframe_insert("value", frame=f)
        for node, val in ((hz['open'], horizon_open_at(f)), (hz['flash'], flash_at(f) * (1 + 0.3 * BEAT_GLOW * beat_at(f))),
                          (hz['swirl'], swirl_angle * 1.3),
                          (mist_amount, mist_at(f)), (haze_amount, haze_at(f))):
            node.outputs[0].default_value = val
            node.outputs[0].keyframe_insert("default_value", frame=f)
        hz['calm'].outputs[0].default_value = calm_at(f)
        hz['calm'].outputs[0].keyframe_insert("default_value", frame=f)
        for (v_r, v_a), (front, amp) in zip(hz['waves'], waves_at(f, events)):
            for node, val in ((v_r, front), (v_a, amp)):
                node.outputs[0].default_value = val
                node.outputs[0].keyframe_insert("default_value", frame=f)
        inner.location = (0, -PLUME_LEN * 0.45 * max(e, 0.05), 0)
        inner.keyframe_insert("location", frame=f)
        inner.data.energy = (300 + 1500 * min(e, 1.0)) * flash_at(f) * (horizon_open_at(f) > 0)
        inner.data.energy *= 1 + BEAT_GLOW * beat_at(f, 0.45)
        inner.data.keyframe_insert("energy", frame=f)
    plume.hide_render = False

    # sol
    bpy.ops.mesh.primitive_plane_add(size=400, location=(0, -6, -4.3))
    floor = bpy.context.active_object
    floor.name = "Floor"
    m, n, l = new_mat("Floor")
    n['Principled BSDF'].inputs['Base Color'].default_value = (0.05, 0.05, 0.055, 1)
    n['Principled BSDF'].inputs['Roughness'].default_value = 0.35
    floor.data.materials.append(m)

    # lumières d'ambiance
    bpy.ops.object.light_add(type='AREA', location=(-8, -10, 9))
    key = bpy.context.active_object
    key.data.energy = 2500
    key.data.size = 6
    key.data.color = (0.75, 0.85, 1.0)
    look_at(key, (0, -4, 0))
    bpy.ops.object.light_add(type='AREA', location=(10, 6, 4))
    back = bpy.context.active_object
    back.data.energy = 1200
    back.data.size = 4
    back.data.color = (1.0, 0.85, 0.7)
    look_at(back, (0, -2, 0))

    # monde
    world = bpy.data.worlds.new("World")
    scn.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (0.008, 0.01, 0.016, 1)

    # caméra : part de la vue latérale 3/4 de la référence, puis réagit à l'action (camera_at)
    from mathutils import Euler, Quaternion
    bpy.ops.object.camera_add()
    cam = bpy.context.active_object
    cam.rotation_mode = 'QUATERNION'
    prev = Quaternion()
    for f in range(FRAME_START, FRAME_END + 1):
        loc, aim, lens, shake = camera_at(f)
        cam.location = loc
        a = math.radians(shake)
        wobble = Euler((a * shake_noise(f, 0), a * shake_noise(f, 1), 0.6 * a * shake_noise(f, 2)))
        q = look_quat(cam.location, aim) @ wobble.to_quaternion()
        q.make_compatible(prev)
        cam.rotation_quaternion = prev = q
        cam.data.lens = lens
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_quaternion", frame=f)
        cam.data.keyframe_insert("lens", frame=f)
    scn.camera = cam

    scn.render.resolution_x, scn.render.resolution_y = 1920, 1080
    scn.view_settings.view_transform = 'AgX'
    scn.view_settings.look = 'AgX - Medium High Contrast' if hasattr(scn.view_settings, 'look') else 'None'
    build_compositor(scn)
    scn.frame_set(T_SETTLE)
    return scn


def set_engine(scn, cycles):
    if cycles:
        scn.render.engine = 'CYCLES'
        scn.cycles.samples = 64
        scn.cycles.use_denoising = True
    else:
        engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items]
        scn.render.engine = 'BLENDER_EEVEE' if 'BLENDER_EEVEE' in engines else 'BLENDER_EEVEE_NEXT'
        ev = scn.eevee
        if hasattr(ev, 'use_raytracing'):
            ev.use_raytracing = True
        ev.taa_render_samples = 64
        # brume : grille volumique fine, ombres volumétriques
        ev.volumetric_tile_size = '4'
        ev.volumetric_samples = 96
        ev.use_volumetric_shadows = True
        ev.volumetric_end = 60.0


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    here = os.path.dirname(os.path.abspath(__file__))
    scn = build_scene()
    cycles = '--cycles' in argv
    set_engine(scn, cycles)
    try:
        scn.view_settings.look = 'AgX - Medium High Contrast'
    except TypeError:
        pass
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(here, 'kawoosh.blend'))

    if '--render' in argv:
        frames = [int(x) for x in argv[argv.index('--render') + 1].split(',')]
        out = argv[argv.index('--out') + 1] if '--out' in argv else os.path.join(here, 'renders')
        pct = int(argv[argv.index('--pct') + 1]) if '--pct' in argv else 50
        os.makedirs(out, exist_ok=True)
        scn.render.resolution_percentage = pct
        for f in frames:
            scn.frame_set(f)
            scn.render.filepath = os.path.join(out, f'kawoosh_{f:03d}.png')
            bpy.ops.render.render(write_still=True)
            print('RENDERED', scn.render.filepath)


if __name__ == '__main__':
    main()
