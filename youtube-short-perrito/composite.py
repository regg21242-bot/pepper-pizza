# Composites rendered frames + on-screen text (1080x1920) and encodes the final MP4.
# Usage: python3 composite.py final OUT.mp4  |  python3 composite.py preview f1,f2,...
import sys, json, math, subprocess, os
from PIL import Image, ImageDraw, ImageFont

BASE = '/tmp/claude-0/s/011755116558/scratchpad/short'
FONT = '/tmp/claude-0/s/011755116558/scratchpad/fonts/Fredoka%5Bwdth,wght%5D.ttf'
W, H, FPS = 1080, 1920, 30
T = json.load(open(BASE + '/timeline.json'))
NF = int(round(T['total'] * FPS))
FACES = {int(k): v for k, v in json.load(open(BASE + '/faces.json')).items()}
YEL = (255, 222, 40)
WHITE = (255, 255, 255)

_fonts = {}
def font(size, wdth=100):
    k = (size, wdth)
    if k not in _fonts:
        f = ImageFont.truetype(FONT, size)
        f.set_variation_by_axes([700, wdth])
        _fonts[k] = f
    return _fonts[k]

def sprite(lines, size, fill, stroke=None, wdth=100, spacing=0.95, colors=None, visible=None):
    """Render multi-line text with a thick black outline + soft drop shadow into an RGBA image."""
    f = font(size, wdth)
    sw = stroke if stroke is not None else max(8, int(size * 0.13))
    asc, desc = f.getmetrics()
    lh = int((asc + desc) * spacing)
    widths = [f.getbbox(l, stroke_width=sw)[2] - f.getbbox(l, stroke_width=sw)[0] for l in lines]
    w = max(widths) + 2 * sw + 30
    h = lh * len(lines) + 2 * sw + 30
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    sh = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im); ds = ImageDraw.Draw(sh)
    for i, l in enumerate(lines):
        x = (w - widths[i]) // 2 + sw
        y = 10 + sw + i * lh
        col = colors[i] if colors else fill
        if visible is None:
            ds.text((x + 7, y + 9), l, font=f, fill=(0, 0, 0, 110), stroke_width=sw, stroke_fill=(0, 0, 0, 110))
            d.text((x, y), l, font=f, fill=col, stroke_width=sw, stroke_fill=(0, 0, 0))
        else:
            cx = x
            for k, wd in enumerate(l.split(' ')):
                if visible[i][k]:
                    ds.text((cx + 7, y + 9), wd, font=f, fill=(0, 0, 0, 110), stroke_width=sw, stroke_fill=(0, 0, 0, 110))
                    d.text((cx, y), wd, font=f, fill=col, stroke_width=sw, stroke_fill=(0, 0, 0))
                cx += f.getlength(wd + ' ')
    return Image.alpha_composite(sh, im)

def pop_scale(t, dur=None):
    if t < 0:
        return 0
    if t < 0.08:
        return 0.55 + (1.12 - 0.55) * (t / 0.08)
    if t < 0.16:
        return 1.12 - 0.12 * ((t - 0.08) / 0.08)
    return 1.0

# ---------------------------------------------------------------- faces -> boxes (pixels)
def face_boxes(f):
    out = []
    for c, top, bot in FACES.get(f, []):
        if c[2] <= 0:
            continue
        cx, cy = c[0] * W, (1 - c[1]) * H
        ty, by = (1 - top[1]) * H, (1 - bot[1]) * H
        hh = max(30, abs(by - ty) / 2 * 1.15)
        hw = hh * 1.2
        if cx + hw < 0 or cx - hw > W or cy + hh < 0 or cy - hh > H:
            continue
        out.append((cx - hw, cy - hh, cx + hw, cy + hh))
    return out

def overlap(a, b):
    return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))

def choose(cands, size, f0, f1, margin=25):
    """pick the candidate centre (x, y) whose box overlaps faces least over frames f0..f1"""
    best, bscore = None, None
    for i, (cx, cy) in enumerate(cands):
        box = (cx - size[0] / 2 - margin, cy - size[1] / 2 - margin, cx + size[0] / 2 + margin, cy + size[1] / 2 + margin)
        sc = 0
        for f in range(f0, f1, 2):
            for fb in face_boxes(f):
                sc += overlap(box, fb)
        sc += i * 50  # slight preference for earlier candidates
        if bscore is None or sc < bscore:
            best, bscore = (cx, cy), sc
    return best

# ---------------------------------------------------------------- build the text events
words = json.load(open(BASE + '/audio/words.json'))
script = open(BASE + '/audio/lines.txt').read().split('\n')
script_words = []
line_of = []
for li, l in enumerate([x for x in script if x.strip()]):
    for w in l.split():
        script_words.append(w)
        line_of.append(li)
assert len(script_words) == len(words)

EV = []  # (f0, f1, sprite, (cx, cy), kind, rot)
# subtitles: one word at a time, placed per line to avoid faces
SUB_CANDS = [(540, 1400), (540, 1560), (540, 1250), (540, 1100), (540, 1700)]
lines = {}
for i, w in enumerate(words):
    s = w['s']
    nxt = words[i + 1]['s'] if i + 1 < len(words) else T['total']
    e = min(nxt, w['e'] + 0.35)
    if e - s < 0.12:
        e = s + 0.12
    txt = script_words[i]
    is_pop = 'pop' in txt.lower()
    sp = sprite([txt], 172 if is_pop else 150, YEL if is_pop else WHITE)
    lines.setdefault(line_of[i], []).append([int(round(s * FPS)), int(round(e * FPS)), sp, None, 'sub', 0])
for li, evs in lines.items():
    f0 = evs[0][0]; f1 = evs[-1][1]
    mw = max(e[2].size[0] for e in evs); mh = max(e[2].size[1] for e in evs)
    pos = choose(SUB_CANDS, (mw * 0.85, mh * 0.75), f0, f1)
    for e in evs:
        e[3] = pos
        EV.append(tuple(e))

TOP_CANDS = [(540, 330), (540, 260), (540, 450), (540, 560)]
def add_top(lines_, size, f0, f1, fill=YEL, colors=None, kind='title', rot=0):
    sp = sprite(lines_, size, fill, colors=colors)
    pos = choose(TOP_CANDS, (sp.size[0] * 0.85, sp.size[1] * 0.8), f0, f1)
    EV.append((f0, f1, sp, pos, kind, rot))

add_top(['¡Mi perrito era', 'así de chiquito!'], 112, 0, 60)
add_top(['Día 1'], 170, 60, 156, fill=WHITE, kind='badge', rot=-5)
QF0 = int(round(39.86 * FPS))
EV[:] = [e for e in EV if not (e[4] == 'sub' and e[0] >= QF0 - 1)]
qlines = ['¿Qué le doy de', 'comer mañana?']
qwords = [w for w in words if w['s'] >= 39.8]
starts = [int(round(w['s'] * FPS)) for w in qwords]
counts = [4, 2]
for k, st in enumerate(starts):
    n = k + 1
    vis = [[j < n for j in range(4)], [4 + j < n for j in range(2)]]
    sp = sprite(qlines, 118, YEL, colors=[WHITE, YEL], visible=vis)
    end = starts[k + 1] if k + 1 < len(starts) else NF
    EV.append((st, end, sp, (540, 1560), 'qword', 0))

CNT_CANDS = [(790, 600), (290, 600), (790, 880), (290, 880), (540, 720)]
for txt, f0, f1 in [('x2', 191, 252), ('x10', 374, 438), ('x15', 598, 669), ('x50', 816, 888)]:
    sp = sprite([txt], 250, YEL, stroke=22)
    pos = choose(CNT_CANDS, (sp.size[0] * 0.8, sp.size[1] * 0.7), f0, f1)
    EV.append((f0, f1, sp, pos, 'counter', -8))

# ---------------------------------------------------------------- per-frame compositing
def draw_frame(f):
    src = os.path.join(BASE, 'frames', 'f_%04d.png' % f)
    im = Image.open(src).convert('RGB').resize((W, H), Image.LANCZOS).convert('RGBA')
    for (f0, f1, sp, pos, kind, rot) in EV:
        if not (f0 <= f < f1):
            continue
        t = (f - f0) / FPS
        left = (f1 - f) / FPS
        s = pop_scale(t)
        if kind == 'qword':
            s = pop_scale((f - starts[0]) / FPS)
        r = rot
        if kind == 'counter':
            s *= 1 + 0.05 * math.sin(t * 9) if t > 0.2 else 1
            r = rot + 4 * math.sin(t * 6)
        elif kind == 'badge':
            r = rot + 2 * math.sin(t * 5)
        elif kind == 'title':
            s *= 1 + 0.025 * math.sin(t * 7) if t > 0.2 else 1
        alpha = 1.0
        if kind in ('counter', 'badge') and left < 0.18:
            alpha = max(0, left / 0.18)
        if s <= 0:
            continue
        spr = sp
        if abs(s - 1) > 0.005:
            spr = sp.resize((max(1, int(sp.size[0] * s)), max(1, int(sp.size[1] * s))), Image.LANCZOS)
        if r:
            spr = spr.rotate(r, resample=Image.BICUBIC, expand=True)
        if alpha < 1:
            a = spr.split()[3].point(lambda v: int(v * alpha))
            spr.putalpha(a)
        x = int(pos[0] - spr.size[0] / 2); y = int(pos[1] - spr.size[1] / 2)
        im.paste(spr, (x, y), spr)
    return im.convert('RGB')

if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'preview':
        os.makedirs(BASE + '/preview', exist_ok=True)
        for f in [int(x) for x in sys.argv[2].split(',')]:
            draw_frame(f).save(BASE + '/preview/p_%04d.png' % f)
        print('preview ok')
    else:
        out = sys.argv[2]
        cmd = ['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H), '-r', str(FPS),
               '-i', '-', '-i', BASE + '/audio/mix.wav', '-map', '0:v', '-map', '1:a',
               '-c:v', 'libx264', '-preset', 'slow', '-crf', '18', '-profile:v', 'high', '-level', '4.1',
               '-pix_fmt', 'yuv420p', '-g', '30', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000',
               '-movflags', '+faststart', '-shortest', out]
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for f in range(NF):
            p.stdin.write(draw_frame(f).tobytes())
            if f % 150 == 0:
                print('frame', f, flush=True)
        p.stdin.close()
        p.wait()
        print('encoded', out, p.returncode)
