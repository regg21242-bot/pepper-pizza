"""Render driver for the v5 cut: one Blender run per shot (native 1080x1920, Cycles 128 spp + denoise, motion blur),
memory grade on the sepia shots, a near-lossless segment per shot, and a commit+push of each segment so the
work survives a container restart. Resumable: shots whose segment exists are skipped.

usage: python3 v5/render_all.py [--from h1] [--only h1,h2] [--res 1080] [--samples 128]
"""
import os, sys, json, glob, shutil, subprocess, time
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from PIL import Image
import grade

A = sys.argv[1:]


def arg(k, d=None):
    return A[A.index(k) + 1] if k in A else d


RES = arg('--res', '1080')
SPP = arg('--samples', '128')
REPO = '/home/user/pepper-pizza'
RSEG = os.path.join(REPO, 'nunca-hables-en-el-muelle', 'render_v5', 'segs')
SEGS = os.path.join(HERE, 'segs')
THUMB = os.path.join(HERE, 'thumbs')
FR = os.path.join(HERE, 'frames')
for d in (RSEG, SEGS, THUMB, FR):
    os.makedirs(d, exist_ok=True)

# shot table (ids, frame ranges, grades) from the shot file
subprocess.run(['python3', os.path.join(ROOT, 'scene.py'), '--res', '64', '--samples', '1', '--exec',
                os.path.join(HERE, 'shots_v5.py'), '--mode', 'check', '--shots', 'none'], check=True,
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=ROOT)
META = json.load(open(os.path.join(HERE, 'shots_v5.json')))
ids = [m['sid'] for m in META]
only = arg('--only')
start = arg('--from')
todo = [m for m in META if (not only or m['sid'] in only.split(',')) and (not start or ids.index(m['sid']) >= ids.index(start))]


def git(*a):
    for k in range(4):
        r = subprocess.run(['git', '-C', REPO] + list(a), capture_output=True, text=True)
        if r.returncode == 0:
            return r
        time.sleep(2 ** (k + 1))
    print('git failed', a, r.stderr[-300:], flush=True)


for m in todo:
    sid, f0, f1 = m['sid'], m['f0'], m['f1']
    seg = os.path.join(SEGS, sid + '.mp4')
    if os.path.exists(seg):
        continue
    t = time.time()
    fdir = os.path.join(FR, sid)
    have = len(glob.glob(os.path.join(fdir, 'f_*.png')))
    if have < f1 - f0:
        r = subprocess.run(['python3', os.path.join(ROOT, 'scene.py'), '--res', RES, '--samples', SPP, '--exec',
                            os.path.join(HERE, 'shots_v5.py'), '--shots', sid], cwd=ROOT,
                           stdout=open(os.path.join(HERE, 'render_%s.log' % sid), 'w'), stderr=subprocess.STDOUT)
        if r.returncode != 0:
            print('RENDER FAILED', sid, flush=True)
            continue
    frames = sorted(glob.glob(os.path.join(fdir, 'f_*.png')))
    assert len(frames) == f1 - f0, (sid, len(frames), f1 - f0)
    if m['grade']:
        a, b = m['grade']
        for i, p in enumerate(frames):
            u = i / max(1, len(frames) - 1)
            grade.memory(Image.open(p), strength=a + (b - a) * u, seed=f0 + i).save(p)
    Image.open(frames[len(frames) // 2]).convert('RGB').resize((270, 480)).save(os.path.join(THUMB, sid + '.jpg'), quality=85)
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-framerate', '30', '-start_number', str(f0), '-i',
                    os.path.join(fdir, 'f_%04d.png'), '-c:v', 'libx264', '-preset', 'slow', '-crf', '10', '-pix_fmt', 'yuv420p',
                    '-r', '30', seg + '.tmp.mp4'], check=True)
    os.replace(seg + '.tmp.mp4', seg)
    shutil.copy(seg, os.path.join(RSEG, sid + '.mp4'))
    shutil.rmtree(fdir)
    git('add', RSEG)
    git('commit', '-q', '-m', 'Muelle v5: toma %s renderizada\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>\n'
        'Claude-Session: https://claude.ai/code/session_01NcqyoR2h3u9mfTRxfBaBrn' % sid)
    git('push', '-q', '-u', 'origin', 'claude/youtube-short-giant-puppy-a0xdxe')
    print('SEG', sid, '%d frames %.1f min' % (f1 - f0, (time.time() - t) / 60), flush=True)
print('ALL DONE', flush=True)
