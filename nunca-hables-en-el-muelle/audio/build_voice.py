import json, subprocess
def dur(f):
    return float(subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',f],capture_output=True,text=True).stdout)
# scene: list of (clip, gap_before_seconds); tail = seconds of picture after the last line
SC = [
 (1, [('1a',0.5),('1b',0.55)], 2.6),
 (2, [('2',0.45)], 2.9),
 (3, [('3',0.45)], 2.2),
 (4, [('4',0.35)], 1.3),
 (5, [('5',0.4)], 1.5),
 (6, [('6a',0.6),('6b',0.75),('6c',0.75),('6d',0.9),('6e',0.6)], 2.6),
 (7, [('7',0.5)], 2.5),
 (8, [('8a',0.4),('8b_fx',0.45),('8c',0.5)], 1.8),
 (9, [('9',0.5)], 1.8),
]
t = 0.0; beats = []; clips = []
for sid, parts, tail in SC:
    st = t; c = t
    for name, gap in parts:
        c += gap
        d = dur(f't{name}.wav')
        clips.append({'clip': name, 'start': round(c, 3), 'dur': round(d, 3), 'scene': sid})
        c += d
    end = c + tail
    beats.append({'id': sid, 'start': round(st, 3), 'dur': round(end - st, 3)})
    t = end
T = {'fps': 30, 'total': round(t, 3), 'beats': beats, 'clips': clips}
json.dump(T, open('../timeline.json', 'w'), indent=1)
ins, flt = [], []
for k, c in enumerate(clips):
    ins += ['-i', f"t{c['clip']}.wav"]
    ms = int(c['start'] * 1000)
    flt.append(f'[{k}]adelay={ms}|{ms}[a{k}]')
f = ';'.join(flt) + ';' + ''.join(f'[a{k}]' for k in range(len(clips))) + f'amix=inputs={len(clips)}:normalize=0,apad,atrim=0:{t}[o]'
subprocess.run(['ffmpeg','-nostdin','-v','error','-y',*ins,'-filter_complex',f,'-map','[o]','-ar','48000','-ac','1','voice.wav'],check=True)
for b in beats: print('scene', b['id'], 'start %.2f dur %.2f' % (b['start'], b['dur']))
print('TOTAL', round(t, 2))
