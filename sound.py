"""Bande sonore du kawoosh, entièrement synthétisée (aucun fichier audio externe).

Usage : blender -b kawoosh.blend --python sound.py -- SORTIE.wav [DÉBUT FIN]

Les sons suivent le minutage de vortex/timing.py ; les grésillements suivent les arcs
réellement présents dans la scène (objet ArcSource de kawoosh.blend).
Sortie : WAV stéréo 48 kHz, 16 bits, de l'image DÉBUT à l'image FIN (défaut : toute l'animation).
"""
import os
import sys
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from vortex import params as P  # noqa: E402
from vortex import timing as T  # noqa: E402

SR = 48000
rng = np.random.default_rng(1000 + P.SEED)
N = int((P.FRAME_END - P.FRAME_START + 1) / P.FPS * SR)
t = np.arange(N) / SR                                   # secondes depuis l'image FRAME_START


def at(frame):
    """Instant (s) du début de l'image."""
    return (frame - P.FRAME_START) / P.FPS


def env(func):
    """Courbe d'animation (fonction de l'image) échantillonnée à la fréquence audio."""
    frames = np.arange(P.FRAME_START, P.FRAME_END + 2)
    return np.interp(t, at(frames), [func(f) for f in frames])


def band(x, lo, hi):
    """Filtre passe-bande à flancs doux (par FFT)."""
    X = np.fft.rfft(x)
    fr = np.fft.rfftfreq(len(x), 1 / SR)
    g = np.ones_like(fr)
    if lo:
        g *= 1 / (1 + (lo / np.maximum(fr, 1e-3)) ** 4)
    if hi:
        g *= 1 / (1 + (fr / hi) ** 4)
    return np.fft.irfft(X * g, len(x))


def sweep_lowpass(x, cutoff):
    """Passe-bas à fréquence de coupure variable (cutoff : tableau en Hz), traité par blocs."""
    y = np.empty_like(x)
    state, block = 0.0, 64
    for i in range(0, len(x), block):
        a = 1 - np.exp(-2 * np.pi * cutoff[i] / SR)
        seg = x[i:i + block]
        out = np.empty_like(seg)
        for k, v in enumerate(seg):
            state += a * (v - state)
            out[k] = state
        y[i:i + block] = out
    return y


def noise():
    return rng.standard_normal(N)


def brown():
    b = np.cumsum(rng.standard_normal(N))
    b = band(b, 25, None)
    return b / (np.abs(b).max() + 1e-9)


def norm(x):
    return x / (np.sqrt(np.mean(x ** 2)) + 1e-9)


def edges(u, length):
    """Fondus de 2 ms au début et 30 ms à la fin : pas de clic quand un son commence ou s'arrête."""
    return np.clip(u / 0.002, 0, 1) * np.clip((length - u) / 0.03, 0, 1)


def burst(t0, length, shape):
    """Fenêtre qui commence à t0 (s) : shape(u) avec u = temps écoulé, nulle avant t0."""
    u = t - t0
    out = np.zeros(N)
    m = (u >= 0) & (u < length)
    out[m] = shape(u[m]) * edges(u[m], length)
    return out


def tone(t0, length, f_of_u, amp_of_u):
    """Son pur dont la fréquence glisse (f_of_u en Hz), à partir de t0."""
    u = t - t0
    m = (u >= 0) & (u < length)
    out = np.zeros(N)
    uu = u[m]
    phase = 2 * np.pi * np.cumsum(f_of_u(uu)) / SR
    out[m] = np.sin(phase) * amp_of_u(uu) * edges(uu, length)
    return out


mono, left, right = np.zeros(N), np.zeros(N), np.zeros(N)


def stereo(x_l, x_r, gain):
    left[:] += gain * x_l
    right[:] += gain * x_r


# --- formation de l'horizon : souffle qui monte jusqu'au flash ------------------
rise = env(lambda f: T.smoothstep((f - P.T_FORM) / max(P.T_OPEN - P.T_FORM, 1)) if f < P.T_OPEN + 1 else 0.0)
cut = 300 + 3500 * rise ** 2
stereo(sweep_lowpass(noise(), cut) * rise ** 2, sweep_lowpass(noise(), cut) * rise ** 2, 0.5)

# --- ouverture : boum grave + déferlante ----------------------------------------
t_open = at(P.T_OPEN)
mono += 0.9 * tone(t_open, 2.5, lambda u: 32 + 90 * np.exp(-u / 0.12), lambda u: np.exp(-u / 0.7))
wash = burst(t_open, 2.0, lambda u: np.exp(-u / 0.35) * (1 - np.exp(-u / 0.004)))
stereo(band(noise(), 60, 2500) * wash, band(noise(), 60, 2500) * wash, 0.55)

# --- grondement du vortex : suit l'extension, la brume et la vitesse du tourbillon
ext = env(lambda f: min(max(T.extend_at(f), 0.0), 1.1))
spin = env(T.swirl_speed)
gone_fade = np.clip((at(P.T_GONE) + 0.06 - t) / 0.06, 0, 1)       # coupé net au retour du vortex
roar = ext * (0.6 + 0.4 * env(T.mist_at)) * gone_fade
roar_cut = 180 + 160 * spin + 500 * ext
mono += 0.8 * sweep_lowpass(norm(brown()), roar_cut) * roar
# clapotis : bruit d'eau dont l'intensité bouillonne lentement
bubbling = np.clip(np.interp(t, np.arange(0, t[-1] + 0.25, 0.08), rng.uniform(0.2, 1.0, len(np.arange(0, t[-1] + 0.25, 0.08)))), 0, 1)
splash = roar * bubbling * (0.5 + 0.15 * spin)
stereo(norm(band(noise(), 500, 3000)) * splash, norm(band(noise(), 500, 3000)) * splash, 0.06)

# --- battements (s'ils sont activés) : poum-poum sourd ----------------------------
if P.BEAT_SWELL > 0:
    for i in range(P.BEAT_COUNT):
        for c, _, k in P.BEAT_THUMPS:
            t0 = at(P.T_SETTLE + (i + c) * P.BEAT_FRAMES)
            mono += 0.7 * k * tone(t0, 0.5, lambda u: 48 + 30 * np.exp(-u / 0.05), lambda u: np.exp(-u / 0.16))

# --- grésillements : un par arc de la scène --------------------------------------
try:
    import bpy
    src = bpy.data.objects.get('ArcSource')
except ImportError:
    src = None
if src is not None and P.ARC_RATE > 0:
    me = src.data

    def attr(name):
        a = np.empty(len(me.vertices), 'f')
        me.attributes[name].data.foreach_get('value', a)
        return a
    on, off, fix = attr('arc_on'), attr('arc_off'), attr('arc_fix')
    micro = attr('arc_micro') if 'arc_micro' in me.attributes else np.zeros(len(me.vertices), 'f')
    connected = np.zeros(len(me.vertices), bool)          # sommet relié au précédent = même ligne
    for e in me.edges:
        a, b = sorted(e.vertices)
        if b == a + 1:
            connected[b] = True
    # une ligne commence là où le sommet n'est pas relié au précédent ; un arc = ses lignes consécutives
    starts = np.flatnonzero(~connected)
    micro_starts = starts[micro[starts] > 0.5]              # micro-crépitements : traités à part
    starts = starts[micro[starts] <= 0.5]
    arcs = []
    for s in starts:
        key = (on[s], off[s], fix[s])
        if arcs and arcs[-1][0] == key:
            arcs[-1][1] += 1
        else:
            arcs.append([key, 1])
    for (a_on, a_off, a_fix), lines in arcs:
        t0, length = at(a_on), (a_off - a_on) / P.FPS
        pan = 0.5 if a_fix else rng.uniform(0.15, 0.85)
        level = min(1.0, 0.45 + 0.15 * lines) * rng.uniform(0.5, 1.0)
        # claquement à l'amorçage
        snap = burst(t0, 0.02, lambda u: np.exp(-u / 0.004))
        # grésillement : impulsions irrégulières pendant la vie de l'arc
        n = int(length * SR)
        i0 = int(t0 * SR)
        if i0 >= N:
            continue
        n = min(n, N - i0)
        pulses = np.zeros(N)
        density = rng.uniform(250, 700)                    # impulsions par seconde
        k = rng.poisson(density * n / SR)
        idx = i0 + rng.integers(0, max(n, 1), k)
        pulses[idx] = rng.uniform(0.3, 1.0, k) * rng.choice((-1, 1), k)
        # bourdonnement électrique (100 à 180 Hz, harmoniques riches)
        hz = rng.uniform(100, 180)
        u = (np.arange(n) / SR)
        buzz = np.zeros(N)
        buzz[i0:i0 + n] = np.sign(np.sin(2 * np.pi * hz * u)) * 0.25 * np.exp(-u / max(length, 0.05))
        x = (pulses + buzz) * level
        x[i0:i0 + n] *= np.minimum(1, (n - np.arange(n)) / (0.004 * SR))   # pas de clic à la fin
        x += snap * level * 1.5 * rng.standard_normal(N)
        stereo(x * (1 - pan), x * pan, 0.9)

    # micro-crépitements : fourmillement aigu, quelques impulsions par minuscule éclair
    if len(micro_starts):
        fizz_l, fizz_r = np.zeros(N), np.zeros(N)
        for s in micro_starts:
            i0 = int(at(on[s]) * SR)
            if i0 >= N:
                continue
            n = min(int(SR / P.FPS), N - i0)
            k = rng.poisson(12)
            idx = i0 + rng.integers(0, n, k)
            amp = rng.uniform(0.2, 1.0, k) * rng.choice((-1, 1), k)
            pan = rng.uniform(0.2, 0.8)
            fizz_l[idx] += amp * (1 - pan)
            fizz_r[idx] += amp * pan
        stereo(band(fizz_l, 2500, 12000), band(fizz_r, 2500, 12000), 0.9)

# --- aspiration : souffle aspiré qui accélère, puis « gloup » --------------------
suck = env(lambda f: ((f - P.T_HOLD) / (P.T_GONE - P.T_HOLD)) ** 2 if P.T_HOLD < f <= P.T_GONE else 0.0)
suck_cut = 400 + 4000 * suck
stereo(sweep_lowpass(noise(), suck_cut) * suck, sweep_lowpass(noise(), suck_cut) * suck, 0.45)
t_gone = at(P.T_GONE)
mono += 0.5 * tone(t_gone - 0.1, 0.25, lambda u: 320 * np.exp(-u / 0.07) + 70, lambda u: np.sin(np.pi * u / 0.25))

# --- retour du vortex : choc, puis grondement qui suit le creux de l'horizon -----
mono += 1.0 * tone(t_gone, 2.0, lambda u: 38 + 40 * np.exp(-u / 0.08), lambda u: np.exp(-u / 0.45))
thud = burst(t_gone, 0.6, lambda u: np.exp(-u / 0.12))
mono += 0.5 * norm(band(noise(), 30, 700)) * thud
if P.GATE_PUSH > 0:
    push = env(T.push_at)
    speed = np.abs(np.gradient(push, 1 / SR))                 # vitesse du creux (m/s)
    rumble = np.clip(speed / (P.GATE_PUSH * 4), 0, 1)
    mono += 0.6 * sweep_lowpass(norm(brown()), np.full(N, 140.0)) * rumble
    mono += 0.4 * np.sin(2 * np.pi * 33 * t) * rumble

# --- horizon calme : scintillement d'eau qui s'éteint ----------------------------
calm = env(T.calm_at) * np.clip((t[-1] - t) / 0.8, 0, 1)
tremolo = 0.6 + 0.4 * np.sin(2 * np.pi * 0.7 * t)
stereo(norm(band(noise(), 1200, 5000)) * calm * tremolo, norm(band(noise(), 1200, 5000)) * calm * tremolo, 0.025)

# --- Porte ouverte : bourdonnement grave qui s'installe quand l'horizon se calme ---
if P.GATE_HUM > 0:
    hum = np.zeros(N)
    for hz, k in ((55.0, 1.0), (110.0, 0.5), (165.0, 0.22), (220.0, 0.12), (330.0, 0.05)):
        # seconde voix plus faible et à peine désaccordée (désaccord propre à chaque harmonique) :
        # le son ondule doucement, sans jamais s'annuler
        hum += k * (np.sin(2 * np.pi * hz * t) + 0.45 * np.sin(2 * np.pi * hz * 1.004 * t + 1.3))
    breath = 0.85 + 0.15 * np.sin(2 * np.pi * 0.18 * t)            # houle très lente du volume
    air = norm(band(noise(), 80, 400))                              # souffle d'air de la salle
    mono += P.GATE_HUM * calm * breath * (0.25 * hum / np.abs(hum).max() + 0.025 * air)

# --- mixage : léger grave commun, limiteur doux, -1 dBFS -------------------------
mix = np.stack([mono + left, mono + right], 1)
mix -= mix.mean(0)
peak = np.abs(mix).max() + 1e-9
mix = np.tanh(1.6 * mix / peak) / np.tanh(1.6)
mix *= 10 ** (-1 / 20)
# fondus de 5 ms aux extrémités
fade = int(0.005 * SR)
mix[:fade] *= np.linspace(0, 1, fade)[:, None]
mix[-fade:] *= np.linspace(1, 0, fade)[:, None]

# --- extrait demandé et écriture -------------------------------------------------
args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
out = args[0] if args else os.path.join(HERE, 'kawoosh.wav')
first = int(args[1]) if len(args) > 1 else P.FRAME_START
last = int(args[2]) if len(args) > 2 else P.FRAME_END
part = mix[int(at(first) * SR):int(at(last + 1) * SR)]
with wave.open(out, 'wb') as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((np.clip(part, -1, 1) * 32767).astype('<i2').tobytes())
print('SON', out, '%.2f s' % (len(part) / SR))
