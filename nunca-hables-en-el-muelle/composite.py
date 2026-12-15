# Compositor for "Nunca hables en el muelle": memory grade, 1-3 word subtitles (white, black outline,
# keywords in turquoise, centred just below the middle, avoiding faces, never in the bottom 20% or the right edge),
# .srt export and MP4 encode.
# Usage: python3 composite.py FRAMES_DIR OUT.mp4 [--srt OUT.srt] [--stills f1,f2 --stills-dir DIR]
import sys, json, math, subprocess, os, re
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from post import memory_grade

FONT = '/tmp/claude-0/s/011755116558/scratchpad/fonts/Fredoka%5Bwdth,wght%5D.ttf'
W, H, FPS = 1080, 1920, 30
TL = json.load(open(os.path.join(HERE, 'timeline.json')))
NF = int(round(TL['total'] * FPS))
SHOTS = json.load(open(os.path.join(HERE, 'shots.json')))
FACES = {int(k): v for k, v in json.load(open(os.path.join(HERE, 'faces.json'))).items()}
WORDS = json.load(open(os.path.join(HERE, 'audio', 'words.json')))
# use the script's exact spelling/punctuation with Whisper's timing (same word count)
_script = ' '.join(l.split('\t')[-1] for l in open(os.path.join(HERE, 'audio', 'lines.tsv')).read().strip().split('\n')).split()
if len(_script) == len(WORDS):
    for _w, _t in zip(WORDS, _script):
        _w['w'] = _t
# Whisper puts the very first word at 0.0; the voice starts at 0.5
WORDS[0]['s'] = max(WORDS[0]['s'], 0.5)
WHITE = (255, 255, 255)
TURQ = (40, 230, 215)
KEY = {'muelle', 'palabra', 'coral', 'frío', 'beto', 'maru', 'mar', 'nombre', 'contestó', 'nico', 'dormido', 'pizarrón',
       'abuela', 'buzo', 'contestar', 'manos', 'veinte', 'diez', 'mojado', 'miedo', 'reflejo', 'boca', 'campana', 'voz',
       'hablar', 'propia', 'a', 'b', 'comenta', 'dos', 'regresa', 'gorra', 'pasos', 'ganas', 'vidrio'}

_fonts = {}


def font(size):
    if size not in _fonts:
        f = ImageFont.truetype(FONT, size)
        f.set_variation_by_axes([700, 100])
        _fonts[size] = f
    return _fonts[size]


def bare(w):
    return re.sub(r'[^\wáéíóúñü]', '', w.lower())


def sprite(words, size=104):
    f = font(size)
    sw = max(8, int(size * 0.12))
    text = ' '.join(words)
    bb = f.getbbox(text, stroke_width=sw)
    w = bb[2] - bb[0] + 2 * sw + 40
    h = bb[3] - bb[1] + 2 * sw + 40
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    sh = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im); ds = ImageDraw.Draw(sh)
    x = 20 + sw - bb[0]; y = 20 + sw - bb[1]
    for wd in words:
        col = TURQ if bare(wd) in KEY else WHITE
        ds.text((x + 6, y + 8), wd, font=f, fill=(0, 0, 0, 120), stroke_width=sw, stroke_fill=(0, 0, 0, 120))
        d.text((x, y), wd, font=f, fill=col, stroke_width=sw, stroke_fill=(0, 0, 0))
        x += f.getlength(wd + ' ')
    return Image.alpha_composite(sh, im)


# ---------------------------------------------------------------- chunks of 1-3 words
chunks = []
cur = []
for i, w in enumerate(WORDS):
    cur.append(i)
    end_punct = w['w'].rstrip('»')[-1] in '.,?!:;'
    nxt_gap = (WORDS[i + 1]['s'] - w['e']) if i + 1 < len(WORDS) else 9
    if len(cur) == 3 or end_punct or nxt_gap > 0.35 or (len(cur) == 2 and len(''.join(WORDS[j]['w'] for j in cur)) > 11):
        chunks.append(cur); cur = []
if cur:
    chunks.append(cur)
EV = []
for k, c in enumerate(chunks):
    s = WORDS[c[0]]['s']; e = WORDS[c[-1]]['e'] + 0.25
    if k + 1 < len(chunks):
        e = min(e, WORDS[chunks[k + 1][0]]['s'])
    e = max(e, s + 0.3)
    txt = [WORDS[j]['w'] for j in c]
    EV.append((s, e, txt, sprite(txt)))

# ---------------------------------------------------------------- face-aware placement (centre / below the middle)
CANDS = [(540, 1200), (540, 1340), (540, 1080), (540, 1440), (540, 860), (500, 720)]


def face_boxes(f):
    out = []
    for c, top, bot in FACES.get(f, []):
        if c[2] <= 0:
            continue
        cx, cy = c[0] * W, (1 - c[1]) * H
        ty, by = (1 - top[1]) * H, (1 - bot[1]) * H
        hh = max(40, abs(by - ty) / 2 * 1.1)
        hw = hh * 1.15
        out.append((cx - hw, cy - hh, cx + hw, cy + hh))
    return out


def overlap(a, b):
    return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))


def place(sp, f0, f1):
    best = None
    for i, (cx, cy) in enumerate(CANDS):
        bx = (cx - sp.size[0] * 0.45, cy - sp.size[1] * 0.4, cx + sp.size[0] * 0.45, cy + sp.size[1] * 0.4)
        sc = sum(overlap(bx, fb) for f in range(f0, f1, 2) for fb in face_boxes(f)) + i * 300
        if best is None or sc < best[0]:
            best = (sc, (cx, cy))
    return best[1]


EVP = []
for s, e, txt, sp in EV:
    f0, f1 = int(round(s * FPS)), int(round(e * FPS))
    EVP.append((f0, f1, sp, place(sp, f0, f1)))


def pop(t):
    if t < 0.07:
        return 0.7 + 0.38 * t / 0.07
    if t < 0.14:
        return 1.08 - 0.08 * (t - 0.07) / 0.07
    return 1.0


MEM = []
for sh in SHOTS:
    if sh['memory']:
        MEM.append((sh['f0'], sh['f1']))


def src_frame(d, f):
    for g in (f, f - 1, f + 1, f - 2):
        p = os.path.join(d, 'f_%04d.png' % g)
        if os.path.exists(p):
            return p
    raise FileNotFoundError(f)


def draw(d, f):
    im = Image.open(src_frame(d, f)).convert('RGB').resize((W, H), Image.LANCZOS)
    if any(a <= f < b for a, b in MEM):
        arr = np.asarray(im).astype(np.float32) / 255
        im = Image.fromarray((memory_grade(arr, f / FPS) * 255).astype(np.uint8))
    im = im.convert('RGBA')
    for f0, f1, sp, pos in EVP:
        if f0 <= f < f1:
            s = pop((f - f0) / FPS)
            spr = sp.resize((int(sp.size[0] * s), int(sp.size[1] * s)), Image.LANCZOS) if abs(s - 1) > 0.01 else sp
            im.paste(spr, (int(pos[0] - spr.size[0] / 2), int(pos[1] - spr.size[1] / 2)), spr)
    return im.convert('RGB')


def srt(path):
    # readable caption lines (one phrase each), split on punctuation, <= 42 chars
    segs, cur = [], []
    for i, w in enumerate(WORDS):
        cur.append(w)
        L = len(' '.join(x['w'] for x in cur)); ch = w['w'].rstrip('»')[-1]
        if ch in '.?!' or (ch in ',:;' and L > 14) or L > 34:
            segs.append(cur); cur = []
    if cur:
        segs.append(cur)

    def ts(t):
        ms = int(round(t * 1000))
        return '%02d:%02d:%02d,%03d' % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, ms % 1000)
    with open(path, 'w', encoding='utf-8') as fh:
        for k, sg in enumerate(segs):
            e = sg[-1]['e'] + 0.3
            if k + 1 < len(segs):
                e = min(e, segs[k + 1][0]['s'])
            fh.write('%d\n%s --> %s\n%s\n\n' % (k + 1, ts(sg[0]['s']), ts(e), ' '.join(x['w'] for x in sg)))


if __name__ == '__main__':
    d, out = sys.argv[1], sys.argv[2]
    if '--srt' in sys.argv:
        srt(sys.argv[sys.argv.index('--srt') + 1])
    if '--stills' in sys.argv:
        od = sys.argv[sys.argv.index('--stills-dir') + 1]
        os.makedirs(od, exist_ok=True)
        for f in [int(x) for x in sys.argv[sys.argv.index('--stills') + 1].split(',')]:
            draw(d, f).save(os.path.join(od, 'c_%04d.png' % f))
        sys.exit(0)
    crf = '18' if '--final' in sys.argv else '23'
    cmd = ['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H),
           '-r', str(FPS), '-i', '-', '-i', os.path.join(HERE, 'audio', 'mix.wav'), '-map', '0:v', '-map', '1:a',
           '-c:v', 'libx264', '-preset', 'medium', '-crf', crf, '-pix_fmt', 'yuv420p', '-g', '30',
           '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-movflags', '+faststart', '-shortest', out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(NF):
        p.stdin.write(draw(d, f).tobytes())
        if f % 300 == 0:
            print('frame', f, flush=True)
    p.stdin.close(); p.wait()
    print('encoded', out, p.returncode)
