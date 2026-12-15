"""Place the v2 voice clips (es-ES-AlvaroNeural, +18%) on the v5 timeline; write voice_v5.wav and a per-frame
mouth envelope (mouth_v5.json) used to lip-sync whoever is on screen talking."""
import os, sys, json, subprocess
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from timeline_v5 import VO, TOTAL, FPS
import soundfile as sf
SR = 48000
V2 = os.path.join(HERE, '..', 'audio', 'v2')
# the double's line (8b) gets a cold, slightly doubled echo
subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', os.path.join(V2, 't8b.wav'), '-af',
                'aecho=0.8:0.6:45|90:0.35|0.2,highpass=f=180,apad=pad_dur=0.25', '-ar', str(SR), '-ac', '1',
                os.path.join(HERE, 't8b_fx.wav')], check=True)
out = np.zeros(int(TOTAL * SR), np.float32)
segs = []
for cid, t0 in VO:
    path = os.path.join(HERE, 't8b_fx.wav') if cid == '8b' else os.path.join(V2, 't%s.wav' % cid)
    a, sr = sf.read(path, dtype='float32')
    assert sr == SR, (path, sr)
    if a.ndim > 1:
        a = a.mean(1)
    i = int(t0 * SR)
    out[i:i + len(a)] += a[:len(out) - i]
    segs.append((cid, t0, t0 + len(a) / SR))
    print(cid, '%.2f-%.2f' % (t0, t0 + len(a) / SR))
sf.write(os.path.join(HERE, 'voice_v5.wav'), out, SR)
# mouth envelope per frame (0..1), smoothed
n = int(TOTAL * FPS)
env = np.zeros(n)
for f in range(n):
    a = out[int(f / FPS * SR): int((f + 1) / FPS * SR)]
    env[f] = np.sqrt(np.mean(a ** 2)) if len(a) else 0
env = env / (np.percentile(env[env > 0.003], 90) + 1e-9)
env = np.clip(env, 0, 1.2)
sm = env.copy()
for f in range(1, n):
    sm[f] = max(env[f], sm[f - 1] * 0.55)
json.dump(dict(env=[round(float(v), 3) for v in sm], segs=segs), open(os.path.join(HERE, 'mouth_v5.json'), 'w'))
