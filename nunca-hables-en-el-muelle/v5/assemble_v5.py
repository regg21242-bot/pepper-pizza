"""Subtitles (.ass burned in + .srt) and final encode for the v5 cut.

Subtitles: always the same size and the same height (bottom-centre, above the Shorts UI), 1-4 words per card,
a few story words tinted (never lone short words such as "a" / "b").
Encode: native 1080x1920, H.264 CRF 16, AAC 320 kbps, mix at -14 LUFS.

usage: python3 v5/assemble_v5.py [--until 8.0] [--out file.mp4]
"""
import os, sys, json, subprocess, re
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from timeline_v5 import TOTAL

A = sys.argv[1:]


def arg(k, d=None):
    return A[A.index(k) + 1] if k in A else d


UNTIL = float(arg('--until', TOTAL))
OUT = arg('--out', os.path.join(HERE, 'nunca_hables_en_el_muelle.mp4'))
FONTDIR = '/tmp/claude-0/s/011755116558/scratchpad/fonts'

WORDS = json.load(open(os.path.join(HERE, 'words_v5.json')))
# whisper writes numbers as digits; show them as the script says them
FIX = {'50': 'cincuenta', '10': 'Diez', '20.': 'Veinte.', 'buzo': 'Buzo', 'dijo,': 'dijo:'}
for w in WORDS:
    w['w'] = FIX.get(w['w'], w['w'])
    if w['w'] == 'que' and 10.0 < w['s'] < 10.6:
        w['w'] = 'qué'
KEY = {'muelle', 'coral', 'nombre', 'Nico', 'Buzo', 'manos', 'mojado', 'reflejo', 'boca', 'campana', 'voz', 'propia',
       'palabra', 'frío', 'contestó', 'contesto', 'comenta'}


FUNC = {'un', 'una', 'el', 'la', 'los', 'las', 'de', 'y', 'a', 'en', 'con', 'por', 'mi', 'su', 'tus', 'que', 'me', 'no',
        'se', 'hasta', 'hacia', 'lo'}


def chunks():
    out, cur = [], []
    for i, w in enumerate(WORDS):
        cur.append(w)
        core = re.sub(r'[^\wáéíóúñ]', '', w['w'].lower())
        nxt = WORDS[i + 1] if i + 1 < len(WORDS) else None
        gap = (nxt['s'] - w['e']) if nxt else 9
        text = ' '.join(x['w'] for x in cur)
        stop = re.search(r'[.?!]$', w['w']) and len(core) > 1
        comma = re.search(r'[,:]$', w['w']) and len(cur) >= 2
        full = len(cur) >= 4 or len(text) > 18
        if nxt and len(text + ' ' + nxt['w']) > 22 and not stop:
            full = True
            if core in FUNC and len(cur) > 1:          # don't end a card on "la", "de", "un"...
                out.append(cur[:-1])
                cur = cur[-1:]
                continue
        if gap > 0.35 or stop or comma or (full and core not in FUNC):
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def ts_ass(t):
    h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return '%d:%02d:%05.2f' % (h, m, s)


def ts_srt(t):
    ms = int(round(t * 1000))
    return '%02d:%02d:%02d,%03d' % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, ms % 1000)


CH = chunks()
ass = ['[Script Info]', 'ScriptType: v4.00+', 'PlayResX: 1080', 'PlayResY: 1920', 'WrapStyle: 2', '',
       '[V4+ Styles]',
       'Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, '
       'StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding',
       # one fixed style: same size, same baseline height for every card
       'Style: Sub,Fredoka,80,&H00FFFFFF,&H00FFFFFF,&H00201810,&H64000000,-1,0,0,0,100,100,1,0,1,7,3,2,60,60,560,1',
       '', '[Events]', 'Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text']
srt = []
for i, c in enumerate(CH):
    t0 = c[0]['s']
    t1 = c[-1]['e'] + 0.12
    if i + 1 < len(CH):
        t1 = min(t1, CH[i + 1][0]['s'] - 0.01)
    if t0 >= UNTIL:
        break
    txt = []
    for w in c:
        core = re.sub(r'[^\wáéíóúñÁÉÍÓÚÑ]', '', w['w'])
        if core in KEY and len(core) >= 3:
            txt.append(r'{\c&H3CD2FF&}' + w['w'] + r'{\c&HFFFFFF&}')        # warm yellow, like Nico's raincoat
        else:
            txt.append(w['w'])
    line = ' '.join(txt)
    # a small, constant pop: every card scales the same way, the baseline never moves
    ass.append('Dialogue: 0,%s,%s,Sub,,0,0,0,,{\\fscx92\\fscy92\\t(0,90,\\fscx100\\fscy100)}%s' % (ts_ass(t0), ts_ass(t1), line))
    srt += [str(len(srt) // 4 + 1), '%s --> %s' % (ts_srt(t0), ts_srt(t1)), ' '.join(w['w'] for w in c), '']
open(os.path.join(HERE, 'subs_v5.ass'), 'w').write('\n'.join(ass) + '\n')
open(os.path.join(HERE, 'nunca_hables_en_el_muelle.srt'), 'w').write('\n'.join(srt))

# ---- video: concat the rendered segments in order
META = json.load(open(os.path.join(HERE, 'shots_v5.json')))
lst = os.path.join(HERE, 'concat.txt')
with open(lst, 'w') as f:
    for m in META:
        if m['f0'] / 30.0 >= UNTIL - 1e-6:
            break
        p = os.path.join(HERE, 'segs', m['sid'] + '.mp4')
        if not os.path.exists(p):
            sys.exit('missing segment ' + m['sid'])
        f.write("file '%s'\n" % p)
mix = os.path.join(HERE, 'mix_v5.wav')
subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-i', mix,
                '-t', '%.3f' % UNTIL, '-map', '0:v', '-map', '1:a',
                '-vf', "ass=%s:fontsdir=%s" % (os.path.join(HERE, 'subs_v5.ass'), FONTDIR),
                '-c:v', 'libx264', '-preset', 'slow', '-crf', '16', '-pix_fmt', 'yuv420p', '-r', '30',
                '-profile:v', 'high', '-level', '4.2', '-movflags', '+faststart',
                '-c:a', 'aac', '-b:a', '320k', '-ar', '48000', OUT], check=True)
# QA: real 30 fps, no duplicated frames
r = subprocess.run(['ffmpeg', '-nostdin', '-hide_banner', '-i', OUT, '-vf', 'mpdecimate', '-map', '0:v', '-f', 'null', '-'],
                   capture_output=True, text=True)
fr = re.findall(r'frame=\s*(\d+)', r.stderr)
p = subprocess.run(['ffprobe', '-v', 'error', '-count_frames', '-select_streams', 'v:0', '-show_entries',
                    'stream=nb_read_frames,width,height,r_frame_rate', '-of', 'json', OUT], capture_output=True, text=True).stdout
print('probe', p.replace('\n', ' '))
print('mpdecimate kept frames:', fr[-1] if fr else '?')
