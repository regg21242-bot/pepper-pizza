#!/bin/bash
set -e
cd /tmp/claude-0/s/011755116558/scratchpad/muelle
P=v5/prev
mkdir -p $P/segs $P/graded
python3 - <<'PY'
import json, os, subprocess, glob, sys
sys.path.insert(0, '.')
import grade
from PIL import Image
P='v5/prev'
meta=json.load(open('v5/shots_v5.json'))
with open(P+'/concat.txt','w') as f:
    for m in meta:
        src=f"{P}/frames/{m['sid']}"
        n=m['f1']-m['f0']
        if m['grade']:
            a,b=m['grade']; dst=f"{P}/graded/{m['sid']}"; os.makedirs(dst,exist_ok=True)
            for i in range(n):
                q=f"{src}/f_{m['f0']+i:04d}.png"
                grade.memory(Image.open(q).convert('RGB'), strength=a+(b-a)*i/max(1,n-1), seed=m['f0']+i).save(f"{dst}/f_{m['f0']+i:04d}.png")
            src=dst
        seg=f"{P}/segs/{m['sid']}.mp4"
        subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-framerate','30','-start_number',str(m['f0']),'-i',
                        f"{src}/f_%04d.png",'-frames:v',str(n),'-c:v','libx264','-crf','12','-pix_fmt','yuv420p',seg],check=True)
        f.write(f"file '{os.path.abspath(seg)}'\n")
PY
ffmpeg -nostdin -v error -y -f concat -safe 0 -i $P/concat.txt -i v5/mix_v5.wav -t 66.5 -map 0:v -map 1:a \
  -vf "ass=v5/subs_v5.ass:fontsdir=/tmp/claude-0/s/011755116558/scratchpad/fonts" -c:v libx264 -crf 16 -pix_fmt yuv420p -r 30 \
  -movflags +faststart -c:a aac -b:a 320k $P/preview_muelle_v5.mp4
echo PREVIEW DONE
