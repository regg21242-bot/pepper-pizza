# Builds music.wav (original, procedurally synthesized) and sfx.wav (all sound effects on the timeline).
import numpy as np, wave, json, subprocess, os
from scipy.signal import butter, sosfilt

SR = 48000
BASE = '/tmp/claude-0/s/011755116558/scratchpad/short/audio'
T = json.load(open('/tmp/claude-0/s/011755116558/scratchpad/short/timeline.json'))
TOTAL = T['total']
N = int(TOTAL * SR)
rng = np.random.default_rng(3)

def write(path, x):
    x = np.clip(x, -1, 1)
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())

def read(path, af=None):
    cmd = ['ffmpeg', '-v', 'error', '-i', path]
    if af:
        cmd += ['-af', af]
    cmd += ['-f', 's16le', '-ac', '1', '-ar', str(SR), '-']
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768

def env(n, a=0.002, d=0.2):
    t = np.arange(n) / SR
    e = np.minimum(1, t / a) * np.exp(-t / d)
    return e

def bp(x, lo, hi, order=2):
    sos = butter(order, [lo, hi], btype='band', fs=SR, output='sos')
    return sosfilt(sos, x)

def hp(x, f):
    return sosfilt(butter(2, f, btype='high', fs=SR, output='sos'), x)

def lp(x, f):
    return sosfilt(butter(2, f, btype='low', fs=SR, output='sos'), x)

def place(buf, x, t, gain=1.0):
    i = int(t * SR)
    if i >= len(buf):
        return
    j = min(len(buf), i + len(x))
    buf[i:j] += x[:j - i] * gain

def nf(m):  # midi -> Hz
    return 440 * 2 ** ((m - 69) / 12)

# ------------------------------------------------------------------ music
BPM = 128
beat = 60 / BPM
bar = 4 * beat
music = np.zeros(N + SR)

def pluck(freq, dur, bright=0.5):
    """Karplus-Strong plucked string (ukulele-ish)."""
    n = int(dur * SR)
    p = max(2, int(SR / freq))
    buf = rng.uniform(-1, 1, p) * 0.8
    out = np.zeros(n)
    for i in range(n):
        v = buf[i % p]
        out[i] = v
        buf[i % p] = 0.5 * (v + buf[(i + 1) % p]) * (0.993 + 0.006 * bright)
    return out * env(n, 0.001, dur * 0.6)

_pl = {}
def pluck_c(m, dur):
    k = (m, round(dur, 3))
    if k not in _pl:
        _pl[k] = pluck(nf(m), dur)
    return _pl[k]

def marimba(m, dur=0.35):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = nf(m)
    x = np.sin(2 * np.pi * f * t) * np.exp(-t / 0.22) + 0.35 * np.sin(2 * np.pi * 4 * f * t) * np.exp(-t / 0.04)
    x += 0.15 * np.sin(2 * np.pi * 10 * f * t) * np.exp(-t / 0.012)
    return x * np.minimum(1, t / 0.002)

def bell(m, dur=0.6):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = nf(m)
    x = np.sin(2 * np.pi * f * t) + 0.4 * np.sin(2 * np.pi * 2.76 * f * t) * np.exp(-t / 0.1)
    return x * np.exp(-t / 0.3) * np.minimum(1, t / 0.001)

def bass(m, dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = nf(m)
    x = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t) + 0.12 * np.sin(2 * np.pi * 3 * f * t)
    return x * np.minimum(1, t / 0.004) * np.exp(-t / (dur * 0.7))

def kick():
    n = int(0.25 * SR); t = np.arange(n) / SR
    f = 50 + 110 * np.exp(-t / 0.03)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * np.exp(-t / 0.09)

def clap():
    n = int(0.18 * SR)
    x = bp(rng.uniform(-1, 1, n), 900, 3500)
    e = np.zeros(n)
    for o in (0, 0.009, 0.018):
        i = int(o * SR); e[i:] += env(n - i, 0.0005, 0.03)
    return x * e * 1.6

def shaker():
    n = int(0.06 * SR)
    return hp(rng.uniform(-1, 1, n), 6000) * env(n, 0.004, 0.018)

CHORDS = [(48, [60, 64, 67]), (43, [59, 62, 67]), (45, [60, 64, 69]), (41, [60, 65, 69])]  # C G Am F
MEL = [  # (eighth index within 2 bars, midi, length in eighths)
    [(0, 76, 1), (1, 79, 1), (2, 76, 1), (3, 72, 1), (4, 74, 1), (5, 76, 1), (6, 79, 2),
     (8, 74, 1), (9, 79, 1), (10, 83, 1), (11, 79, 1), (12, 81, 1), (13, 79, 1), (14, 74, 2)],
    [(0, 72, 1), (1, 76, 1), (2, 81, 1), (3, 76, 1), (4, 79, 1), (5, 76, 1), (6, 72, 2),
     (8, 77, 1), (9, 81, 1), (10, 84, 1), (11, 81, 1), (12, 79, 1), (13, 77, 1), (14, 76, 1), (15, 74, 1)],
]
nbars = int(np.ceil(TOTAL / bar)) + 1
k_ = kick(); c_ = clap(); s_ = shaker()
for b in range(nbars):
    t0 = b * bar
    root, ch = CHORDS[b % 4]
    # bass: boom on 1 and 3, fifth on the "and" of 2 and 4
    place(music, bass(root, beat * 0.9), t0, 0.55)
    place(music, bass(root + 7, beat * 0.45), t0 + 1.5 * beat, 0.4)
    place(music, bass(root, beat * 0.9), t0 + 2 * beat, 0.5)
    place(music, bass(root + 12, beat * 0.45), t0 + 3.5 * beat, 0.35)
    # ukulele strums on the off-beats (bouncy)
    for q in (0.5, 1.5, 2.5, 3.5):
        for k, m in enumerate(ch):
            place(music, pluck_c(m, beat * 0.9), t0 + q * beat + k * 0.012, 0.16)
    # drums
    place(music, k_, t0, 0.7); place(music, k_, t0 + 2 * beat, 0.6)
    place(music, c_, t0 + beat, 0.22); place(music, c_, t0 + 3 * beat, 0.22)
    for q in range(8):
        place(music, s_, t0 + q * beat / 2, 0.12 if q % 2 else 0.07)
    # melody (marimba), 2-bar phrases; first 2 bars lighter
    phrase = MEL[(b // 2) % 2]
    half = b % 2
    for (e8, m, L) in phrase:
        if (e8 >= 8) == bool(half):
            place(music, marimba(m, 0.4), t0 + (e8 - 8 * half) * beat / 2, 0.30)
    if b % 4 == 3:
        place(music, bell(96, 0.8), t0 + 3.5 * beat, 0.08)
music = music[:N]
# gentle fade in/out at the loop point so the loop is seamless
fi = int(0.05 * SR); music[:fi] *= np.linspace(0, 1, fi)
fo = int(0.6 * SR); music[-fo:] *= np.linspace(1, 0.35, fo)
music = lp(music, 9000)
music /= np.max(np.abs(music)) + 1e-9
write(os.path.join(BASE, 'music.wav'), music * 0.89)

# ------------------------------------------------------------------ SFX
sfx = np.zeros(N + SR)

def s_pop():
    n = int(0.16 * SR); t = np.arange(n) / SR
    f = 260 + 1300 * (t / 0.16) ** 0.6
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.05)
    click = hp(rng.uniform(-1, 1, n), 2000) * env(n, 0.0003, 0.006)
    body = np.sin(2 * np.pi * 120 * t) * np.exp(-t / 0.04)
    return (x * 0.8 + click * 0.6 + body * 0.6)

def s_twinkle():
    out = np.zeros(int(1.0 * SR))
    for k, m in enumerate([84, 88, 91, 96, 100]):
        place(out, bell(m, 0.5), k * 0.055, 0.35)
    return out

def s_chomp():
    n = int(0.09 * SR)
    x = bp(rng.uniform(-1, 1, n), 500, 4000) * env(n, 0.002, 0.025)
    t = np.arange(n) / SR
    thump = np.sin(2 * np.pi * 140 * t) * np.exp(-t / 0.03)
    return x * 0.9 + thump * 0.5

def s_slurp():
    n = int(0.42 * SR); t = np.arange(n) / SR
    noise = rng.uniform(-1, 1, n)
    out = np.zeros(n)
    seg = int(0.02 * SR)
    for i in range(0, n, seg):
        fc = 700 + 2200 * (i / n)
        out[i:i + seg] = bp(noise[i:i + seg + 400], fc * 0.7, fc * 1.3)[:len(out[i:i + seg])]
    tone = np.sin(2 * np.pi * np.cumsum(300 + 500 * t / 0.42) / SR) * 0.25
    e = np.sin(np.pi * t / 0.42) ** 0.8
    return (out * 1.4 + tone) * e

def s_boing():
    n = int(0.6 * SR); t = np.arange(n) / SR
    f = 170 * (1 + 0.35 * np.sin(2 * np.pi * 11 * t) * np.exp(-t / 0.25)) * (1 + 0.3 * t)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.22) * np.minimum(1, t / 0.003)

def s_whoosh(d=0.35, up=True):
    n = int(d * SR); t = np.arange(n) / SR
    noise = rng.uniform(-1, 1, n)
    out = np.zeros(n); seg = int(0.01 * SR)
    for i in range(0, n, seg):
        r = i / n
        fc = (400 + 3000 * r) if up else (3400 - 3000 * r)
        out[i:i + seg] = bp(noise[i:i + seg + 400], fc * 0.6, fc * 1.4)[:len(out[i:i + seg])]
    return out * np.sin(np.pi * t / d) ** 2

def s_ding(m=93):
    return bell(m, 0.5) * 0.6

def s_boom():
    n = int(0.6 * SR); t = np.arange(n) / SR
    f = 40 + 60 * np.exp(-t / 0.08)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.25)

FX = os.path.join(BASE, 'fx')
def bark(name, semis, lowpass=None, slow=1.0, rev=False):
    r = 2 ** (semis / 12)
    af = 'asetrate=%d,aresample=%d' % (int(SR * r), SR)
    tempo = (1 / r) * slow
    tempo = min(2.0, max(0.5, tempo))
    if abs(tempo - 1) > 0.01:
        af += ',atempo=%.4f' % tempo
    if lowpass:
        af += ',lowpass=f=%d' % lowpass
    if rev:
        af += ',aecho=0.8:0.6:60|120:0.35|0.2'
    return read(os.path.join(FX, name), af)

def norm(x, peak=0.9):
    return x / (np.max(np.abs(x)) + 1e-9) * peak

# pop times = visual pop frames (match Whisper "pop" word starts)
POPS = [191 / 30, 374 / 30, 598 / 30, 816 / 30]
pop, tw, ch = s_pop(), s_twinkle(), s_chomp()
for i, p in enumerate(POPS):
    place(sfx, norm(pop), p - 0.01, 0.8)
    place(sfx, tw, p + 0.06, 0.55)
    if i == 3:
        place(sfx, norm(s_boom()), p, 0.7)
for b in [5.5, 5.8, 6.1, 11.3, 11.6, 11.9, 18.9, 19.25, 19.6, 26.2, 26.55, 26.9]:
    place(sfx, norm(ch), b, 0.45)
place(sfx, norm(s_whoosh(0.3)), 1.82, 0.35)
place(sfx, norm(s_boing()), 14.62, 0.45)
place(sfx, norm(s_slurp()), 35.22, 0.6)
place(sfx, norm(s_slurp()), 35.92, 0.55)
place(sfx, s_ding(91), 37.95, 0.45)
place(sfx, s_ding(96), 38.55, 0.45)
place(sfx, norm(s_whoosh(0.5, True)), 39.85, 0.3)
# barks: deeper as the puppy grows
place(sfx, norm(bark('bark1.wav', -8, 1800, 1.25, True)), 1.42, 0.85)    # giant (hook)
place(sfx, norm(bark('bark1.wav', 10)), 2.85, 0.55)                       # tiny
place(sfx, norm(bark('bark2.wav', 10)), 4.47, 0.55)                       # tiny
place(sfx, norm(bark('bark2.wav', 6)), 8.45, 0.6)                         # cat
place(sfx, norm(bark('bark1.wav', 1)), 14.05, 0.7)                        # horse
place(sfx, norm(bark('whine.wav', 2)), 16.55, 0.55)                       # stuck in the door
place(sfx, norm(bark('bark2.wav', -3, 4000)), 21.82, 0.7)                 # car
place(sfx, norm(bark('bark1.wav', -3, 4000)), 23.7, 0.6)                  # car (ride)
place(sfx, norm(bark('bark1.wav', -8, 1800, 1.25, True)), 29.12, 0.9)     # giant
place(sfx, norm(bark('bark1.wav', -7, 2000, 1.15, True)), 36.9, 0.6)      # giant, softer
place(sfx, norm(bark('bark1.wav', -8, 1800, 1.25, True)), 41.35, 0.85)    # giant (end -> loop)
# people
place(sfx, norm(read(os.path.join(FX, 'ooh_f.wav'))), 29.62, 0.4)
place(sfx, norm(read(os.path.join(FX, 'ooh_m.wav'))), 29.66, 0.35)
place(sfx, norm(read(os.path.join(FX, 'laugh_f.wav'))), 31.5, 0.55)
place(sfx, norm(read(os.path.join(FX, 'laugh_m.wav'))), 31.62, 0.45)
place(sfx, norm(read(os.path.join(FX, 'laugh_kid.wav'))), 35.95, 0.6)
place(sfx, norm(read(os.path.join(FX, 'laugh_kid.wav'))), 9.2, 0.35)      # kid giggles with the cat-size puppy
sfx = sfx[:N]
write(os.path.join(BASE, 'sfx.wav'), sfx * 0.9 / max(1.0, np.max(np.abs(sfx))))
print('ok', TOTAL)
