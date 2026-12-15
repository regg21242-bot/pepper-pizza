# Procedural (100% original, royalty-free) ambience, SFX and music for "Nunca hables en el muelle",
# ducked under the voice and normalised to -14 LUFS.  Output: audio/mix.wav (stereo 48 kHz)
import numpy as np, wave, json, subprocess, os
from scipy.signal import butter, sosfilt, fftconvolve

SR = 48000
HERE = os.path.dirname(os.path.abspath(__file__))
TL = json.load(open(os.path.join(HERE, '..', 'timeline.json')))
TOTAL = TL['total']
N = int(TOTAL * SR)
rng = np.random.default_rng(7)


def read(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-i', path, '-f', 's16le', '-ac', '1', '-ar', str(SR), '-'],
                         capture_output=True, check=True, stdin=subprocess.DEVNULL).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768


def write(path, x):
    x = np.clip(x, -1, 1)
    if x.ndim == 1:
        x = np.stack([x, x], 1)
    with wave.open(path, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


def flt(x, kind, f, order=2):
    return sosfilt(butter(order, f, btype=kind, fs=SR, output='sos'), x)


def place(buf, x, t, g=1.0):
    i = int(t * SR)
    if i >= len(buf) or i + len(x) <= 0:
        return
    if i < 0:
        x = x[-i:]; i = 0
    j = min(len(buf), i + len(x))
    buf[i:j] += x[:j - i] * g


def tt(d):
    return np.arange(int(d * SR)) / SR


def norm(x, p=1.0):
    return x / (np.max(np.abs(x)) + 1e-9) * p


def smooth_env(points, n):
    """piecewise-linear gain curve from [(t, g), ...]"""
    ts = np.array([p[0] for p in points]); gs = np.array([p[1] for p in points])
    return np.interp(np.arange(n) / SR, ts, gs)


# simple reverb: exponentially decaying noise impulse
def reverb(x, rt=1.8, wet=0.35, lp=5000):
    ir = rng.standard_normal(int(rt * SR)) * np.exp(-np.arange(int(rt * SR)) / SR * 6.9 / rt)
    ir = flt(ir, 'low', lp)
    ir /= np.sqrt(np.sum(ir ** 2))
    y = fftconvolve(x, ir)[:len(x)]
    return x * (1 - wet) + y * wet


# ------------------------------------------------------------------ timeline facts
SH = [('1a', 0.00, 2.20), ('1b', 2.20, 4.30), ('1c', 4.30, 6.50), ('1d', 6.50, 9.07), ('2a', 9.07, 10.60),
      ('2b', 10.60, 12.40), ('2c', 12.40, 14.60), ('2d', 14.60, 16.30), ('2e', 16.30, 17.84), ('3a', 17.84, 19.70),
      ('3b', 19.70, 21.55), ('3c', 21.55, 23.40), ('3d', 23.40, 25.41), ('4a', 25.41, 27.60), ('4b', 27.60, 29.50),
      ('4c', 29.50, 30.95), ('4d', 30.95, 32.85), ('4e', 32.85, 34.77), ('5a', 34.77, 36.95), ('5b', 36.95, 38.95),
      ('5c', 38.95, 40.95), ('5d', 40.95, 43.00), ('5e', 43.00, 45.60), ('6a', 45.60, 47.40), ('6b', 47.40, 49.30),
      ('6c', 49.30, 51.60), ('6d', 51.60, 53.60), ('6e', 53.60, 55.70), ('6f', 55.70, 57.83), ('7a', 57.83, 59.90),
      ('7b', 59.90, 61.60), ('7c', 61.60, 63.80), ('7d', 63.80, 66.19), ('8a', 66.19, 68.40), ('8b', 68.40, 70.60),
      ('8c', 70.60, 72.95), ('8d', 72.95, 74.70), ('8e', 74.70, 76.24), ('9a', 76.24, 78.10), ('9b', 78.10, 80.35),
      ('9c', 80.35, 82.75), ('9d', 82.75, 84.85), ('9e', 84.85, 86.87)]
INTERIOR = (27.60, 34.77)
SILENT_BELL = (68.6, 70.55)       # "total silence" while his hand nears the bell
SILENT_GAP = (72.87, 73.37)       # 0.5 s of nothing before "Era mi propia voz"

# ------------------------------------------------------------------ ambience: waves + night
def waves(n):
    x = rng.standard_normal(n)
    lo = flt(x, 'low', 420)
    hi = flt(flt(x, 'high', 900), 'low', 3500)
    t = np.arange(n) / SR
    sw = 0.55 + 0.45 * np.sin(2 * np.pi * t / 6.3) ** 2
    sw2 = np.clip(np.sin(2 * np.pi * t / 6.3 - 0.6), 0, 1) ** 3
    lap = flt(rng.standard_normal(n), 'band', [300, 1400]) * (0.4 + 0.6 * np.abs(np.sin(2 * np.pi * t * 0.9)) ** 6)
    return norm(lo * sw + hi * sw2 * 0.35 + lap * 0.25)


amb = waves(N) * 0.32
# crickets from the shore (very soft)
t = np.arange(N) / SR
cr = np.sin(2 * np.pi * 4300 * t) * (np.sin(2 * np.pi * 28 * t) > 0.6) * (np.sin(2 * np.pi * 0.55 * t) > -0.1)
amb += flt(cr, 'band', [3800, 4800]) * 0.012
# interiors: no sea, just a soft room tone
g = smooth_env([(0, 1), (INTERIOR[0] - 0.02, 1), (INTERIOR[0], 0.08), (INTERIOR[1] - 0.02, 0.08), (INTERIOR[1], 1), (TOTAL, 1)], N)
room = flt(rng.standard_normal(N), 'low', 300) * 0.02
amb = amb * g + room * (1 - g)

sfx = np.zeros(N)


# ------------------------------------------------------------------ sound effects
def creak(d=0.45, f0=None):
    f0 = f0 or rng.uniform(140, 260)
    n = int(d * SR); tt_ = np.arange(n) / SR
    f = f0 * (1 + 0.5 * tt_ / d + 0.04 * rng.standard_normal(n).cumsum() / np.sqrt(n))
    # stick-slip: pulse train at f
    ph = np.cumsum(f) / SR
    pulses = (np.diff(np.floor(ph), prepend=0) > 0).astype(float) * rng.uniform(0.5, 1, n)
    body = flt(flt(pulses, 'band', [300, 2200]), 'band', [500, 1600])
    e = np.sin(np.pi * tt_ / d) ** 0.7
    return norm(body * e)


def step_wood():
    n = int(0.12 * SR); tt_ = np.arange(n) / SR
    thump = np.sin(2 * np.pi * 95 * tt_) * np.exp(-tt_ / 0.03)
    knock = flt(rng.standard_normal(n), 'band', [250, 1200]) * np.exp(-tt_ / 0.02)
    return norm(thump + knock * 0.7)


def wet_step():
    n = int(0.25 * SR); tt_ = np.arange(n) / SR
    sl = flt(rng.standard_normal(n), 'band', [500, 3000]) * np.exp(-tt_ / 0.06) * (1 + np.sin(2 * np.pi * 30 * tt_))
    return norm(sl + step_wood() .__array__()[:n] * 0.0 if False else sl)


def drip(f=None):
    f = f or rng.uniform(900, 1700)
    n = int(0.18 * SR); tt_ = np.arange(n) / SR
    fr = f * (1 + 1.6 * tt_ / 0.18)
    return np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.exp(-tt_ / 0.035) * np.minimum(1, tt_ / 0.001)


def breath(d=2.6):
    """old diving helmet: slow hissing inhale + bubbly exhale"""
    n = int(d * SR); tt_ = np.arange(n) / SR
    a = int(n * 0.45)
    inh = flt(rng.standard_normal(a), 'band', [350, 2400]) * np.sin(np.pi * np.arange(a) / a) ** 1.5
    b = n - a
    bub = np.zeros(b)
    for k in range(int(b / SR * 22)):
        place(bub, drip(rng.uniform(180, 420)) * rng.uniform(0.3, 1), rng.uniform(0, b / SR - 0.2))
    exh = flt(rng.standard_normal(b), 'low', 500) * np.sin(np.pi * np.arange(b) / b) * 0.6 + bub * 0.5
    out = np.concatenate([inh, exh])
    return norm(reverb(out, 0.6, 0.3))


def bell_strike(d=6.0, f=220.0):
    tt_ = tt(d)
    parts = [(1.0, 1.0, 3.5), (2.0, 0.6, 2.2), (2.4, 0.45, 1.8), (3.0, 0.3, 1.2), (4.2, 0.25, 0.8), (5.4, 0.15, 0.5)]
    x = sum(a * np.sin(2 * np.pi * f * r * tt_ * (1 + 0.0007 * np.sin(2 * np.pi * 3 * tt_))) * np.exp(-tt_ / dec)
            for r, a, dec in parts)
    x *= np.minimum(1, tt_ / 0.003)
    return norm(reverb(x, 3.0, 0.5))


def boom(d=2.5):
    tt_ = tt(d)
    f = 34 + 40 * np.exp(-tt_ / 0.25)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt_ / 0.8) * np.minimum(1, tt_ / 0.01)
    rum = flt(rng.standard_normal(len(tt_)), 'low', 150) * np.exp(-tt_ / 0.6) * 0.5
    return norm(x + rum)


def swell(d=1.8):
    tt_ = tt(d)
    x = flt(rng.standard_normal(len(tt_)), 'band', [200, 1800]) * (tt_ / d) ** 2.5
    tone = np.sin(2 * np.pi * np.cumsum(70 + 90 * tt_ / d) / SR) * (tt_ / d) ** 2
    return norm(x * 0.6 + tone)


def crackle(d=2.0):
    out = np.zeros(int(d * SR))
    for k in range(int(d * 45)):
        n = int(rng.uniform(0.004, 0.02) * SR)
        c = flt(rng.standard_normal(n), 'band', [1500, 6000]) * np.exp(-np.arange(n) / n * 4)
        place(out, c, rng.uniform(0, d - 0.03), rng.uniform(0.2, 1) * (0.3 + 0.7 * k / (d * 45)))
    return norm(out)


def whisper_wind(d=1.6):
    tt_ = tt(d)
    x = flt(rng.standard_normal(len(tt_)), 'band', [1800, 5500]) * np.sin(np.pi * tt_ / d) ** 2
    return norm(reverb(x, 1.5, 0.5))


def kitchen():
    out = np.zeros(int(1.9 * SR))
    for k in range(3):  # little chews / cutlery tink
        n = int(0.05 * SR)
        place(out, flt(rng.standard_normal(n), 'band', [600, 3000]) * np.exp(-np.arange(n) / n * 5), 0.3 + k * 0.5, 0.4)
    place(out, drip(3200) * 0.3, 1.2)
    return out


# --- scene 1: diver rising behind Nico
place(sfx, bell_strike(7, 196), 0.15, 0.10)                   # distant bell at the open
place(sfx, swell(2.0), 0.2, 0.22)
place(sfx, breath(2.6), 0.9, 0.22)
for k in range(12):
    place(sfx, drip(), rng.uniform(0.6, 2.1), 0.10)
for s in np.arange(2.25, 4.3, 0.62):
    place(sfx, step_wood(), s, 0.16)
place(sfx, creak(0.5), 3.1, 0.12)
place(sfx, bell_strike(5, 196), 4.45, 0.07)                   # 1c: the bell sways
place(sfx, creak(0.7, 120), 5.3, 0.10)
place(sfx, boom(2.6), 6.55, 0.35)                             # 1d: helmet out of the water
place(sfx, breath(2.4), 6.9, 0.28)
for k in range(16):
    place(sfx, drip(), rng.uniform(6.6, 9.0), 0.13)
# --- scene 2: Beto -> coral
place(sfx, whisper_wind(1.4), 9.1, 0.10)
for s in np.arange(9.15, 10.6, 0.7):
    place(sfx, step_wood(), s, 0.12)
place(sfx, crackle(2.2), 12.5, 0.22)
place(sfx, swell(1.2), 13.4, 0.14)
place(sfx, drip(2200), 15.0, 0.08); place(sfx, drip(2500), 16.6, 0.07)
# --- scene 3: Maru
for s in np.arange(17.9, 19.7, 0.7):
    place(sfx, step_wood(), s, 0.12)
place(sfx, whisper_wind(1.7), 20.6, 0.22)                     # the sea "says her name"
place(sfx, crackle(2.0), 23.45, 0.24)
place(sfx, boom(2.0), 23.42, 0.18)
# --- scene 4
place(sfx, creak(0.6, 150), 26.0, 0.08)
place(sfx, kitchen(), 27.6, 0.6)
# --- scene 5: boat on the sand, lantern hum is silent; gentle wood knock of the hull
place(sfx, creak(0.9, 110), 35.5, 0.06); place(sfx, creak(0.9, 100), 40.2, 0.05)
# --- scene 6: the walk, creaky planks, wet steps beside him
for s in np.arange(45.75, 57.8, 0.66):
    place(sfx, step_wood(), s, 0.15)
for s in [46.0, 47.2, 48.0, 48.9, 50.4, 52.3, 54.0, 56.1]:
    place(sfx, creak(rng.uniform(0.35, 0.7)), s, 0.16)
for s in np.arange(49.6, 57.8, 0.8):
    place(sfx, wet_step(), s, 0.12)
    for k in range(2):
        place(sfx, drip(), s + rng.uniform(0.05, 0.4), 0.07)
place(sfx, breath(2.6), 55.9, 0.07)                           # far away, in the fog
# --- scene 7: diver crouches
place(sfx, boom(2.0), 57.85, 0.25)
for s in (58.2, 60.9, 63.6):
    place(sfx, breath(2.6), s, 0.30)
for k in range(30):
    place(sfx, drip(), rng.uniform(57.9, 66.1), 0.11)
place(sfx, creak(1.0, 90), 58.3, 0.15)
place(sfx, swell(1.6), 62.0, 0.16)
# --- scene 8
for s in np.arange(66.25, 67.0, 0.62):
    place(sfx, step_wood(), s, 0.14)
place(sfx, swell(0.9), 70.55, 0.12)
place(sfx, boom(2.0), 73.37, 0.28)                            # on "Era mi propia voz"
place(sfx, whisper_wind(1.5), 74.7, 0.12)
# --- scene 9
place(sfx, bell_strike(6, 196), 81.3, 0.06)                   # "toco la campana" (far, soft)
sfx = sfx[:N]

# ------------------------------------------------------------------ music: dark, gentle, original
def pad(freqs, d):
    tt_ = tt(d)
    x = np.zeros(len(tt_))
    for f in freqs:
        for det in (-0.25, 0.0, 0.3):
            x += np.sin(2 * np.pi * (f + det) * tt_ + rng.uniform(0, 6))
    x = flt(x, 'low', 1400)
    a = int(0.8 * SR)
    e = np.ones(len(tt_)); e[:a] = np.linspace(0, 1, a); e[-a:] = np.linspace(1, 0, a)
    return x * e


def musicbox(f, d=1.6):
    tt_ = tt(d)
    x = np.sin(2 * np.pi * f * tt_) + 0.3 * np.sin(2 * np.pi * 3.9 * f * tt_) * np.exp(-tt_ / 0.08)
    return x * np.exp(-tt_ / 0.6) * np.minimum(1, tt_ / 0.002)


def hz(m):
    return 440 * 2 ** ((m - 69) / 12)


music = np.zeros(N + 4 * SR)
CH = [[50, 57, 62, 65], [46, 53, 58, 62], [43, 50, 55, 58], [45, 52, 57, 61]]     # Dm  Bb  Gm  A
BAR = 4.0
for b in range(int(TOTAL / BAR) + 1):
    place(music, pad([hz(m) for m in CH[b % 4]], BAR + 1.0), b * BAR - 0.5, 0.06)
MEL = [74, 77, 76, 74, 73, 74, 69, 0, 74, 77, 79, 77, 76, 73, 74, 0]
for i in range(int(TOTAL / 0.5)):
    m = MEL[i % 16]
    if m and (i % 2 == 0 or i % 16 in (3, 11)):
        place(music, musicbox(hz(m + 12)), i * 0.5, 0.05)
# heartbeat pulse in the tense parts (6 -> 8)
for s in np.arange(49.0, 76.2, 0.9):
    tt_ = tt(0.25)
    beat = np.sin(2 * np.pi * 55 * tt_) * np.exp(-tt_ / 0.07)
    place(music, beat, s, 0.18); place(music, beat, s + 0.22, 0.12)
music = norm(music[:N])

# ------------------------------------------------------------------ voice, ducking, silences
voice = read(os.path.join(HERE, 'voice.wav'))
voice = np.pad(voice, (0, max(0, N - len(voice))))[:N]
venv = np.abs(voice)
win = int(0.15 * SR)
venv = np.convolve(venv, np.ones(win) / win, mode='same')
active = np.clip(venv / (np.max(venv) * 0.08), 0, 1)
active = np.convolve(active, np.ones(int(0.3 * SR)) / int(0.3 * SR), mode='same')


def rms_db(x):
    return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12)


voice_db = rms_db(voice[np.abs(voice) > 0.02]) if np.any(np.abs(voice) > 0.02) else -20
# music sits 20 dB under the voice while he speaks, ~13 dB under between lines
mus_db = rms_db(music)
g_speech = 10 ** ((voice_db - 20 - mus_db) / 20)
g_gap = 10 ** ((voice_db - 13 - mus_db) / 20)
music_g = g_gap + (g_speech - g_gap) * active
amb_g = 0.55 + 0.45 * (1 - active)
# silences: everything but the voice drops out
mask = np.ones(N)
for a, b in (SILENT_BELL, SILENT_GAP):
    m = smooth_env([(0, 1), (a - 0.25, 1), (a, 0.0), (b, 0.0), (b + 0.35, 1), (TOTAL, 1)], N)
    mask = np.minimum(mask, m)
# the "silence" during the bell keeps a whisper of wind so it never feels like a glitch
mix = voice * 1.0 + (music * music_g + amb * amb_g * 0.9 + sfx * 1.0) * mask
# fade in/out
fi = int(0.05 * SR); mix[:fi] *= np.linspace(0, 1, fi)
fo = int(0.6 * SR); mix[-fo:] *= np.linspace(1, 0, fo)
tmp = os.path.join(HERE, 'mix_raw.wav')
write(tmp, mix / max(1.0, np.max(np.abs(mix))) * 0.9)

# ------------------------------------------------------------------ loudness: -14 LUFS, -1.5 dBTP (two-pass)
out = os.path.join(HERE, 'mix.wav')
r = subprocess.run(['ffmpeg', '-nostdin', '-hide_banner', '-i', tmp, '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json',
                    '-f', 'null', '-'], capture_output=True, text=True)
js = json.loads(r.stderr[r.stderr.rindex('{'):r.stderr.rindex('}') + 1])
af = ('loudnorm=I=-14:TP=-1.5:LRA=11:measured_I=%s:measured_TP=%s:measured_LRA=%s:measured_thresh=%s:offset=%s:linear=true'
      % (js['input_i'], js['input_tp'], js['input_lra'], js['input_thresh'], js['target_offset']))
subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', tmp, '-af', af, '-ar', str(SR), out], check=True)
r = subprocess.run(['ffmpeg', '-nostdin', '-hide_banner', '-i', out, '-af', 'ebur128=peak=true', '-f', 'null', '-'],
                   capture_output=True, text=True)
print([l for l in r.stderr.splitlines() if 'I:' in l or 'Peak:' in l][-2:])
print('mix ok', TOTAL)
