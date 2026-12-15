import json, wave, numpy as np
from faster_whisper import WhisperModel
m=WhisperModel("small",device="cpu",compute_type="int8")
wf=wave.open("v16.wav"); aud=np.frombuffer(wf.readframes(wf.getnframes()),np.int16).astype(np.float32)/32768
segs,info=m.transcribe(aud,language="es",word_timestamps=True,vad_filter=False,
   initial_prompt="Nunca hables en el muelle. Beto, Maru, Nico, el Buzo.")
W=[]
for s in segs:
    for w in s.words: W.append({"w":w.word.strip(),"s":round(w.start,3),"e":round(w.end,3)})
json.dump(W,open("words_v5.json","w"),ensure_ascii=False,indent=0)
print(" ".join(f"{x['w']}@{x['s']}" for x in W))
