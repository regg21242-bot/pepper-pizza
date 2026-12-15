import subprocess, os, sys
env = dict(os.environ, SSL_CERT_FILE='/root/.ccr/ca-bundle.crt')
SQ = ('silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse,'
      'silenceremove=stop_periods=-1:stop_duration=0.16:stop_threshold=-42dB:stop_silence=0.16')
for line in open(sys.argv[1] if len(sys.argv) > 1 else 'lines.tsv', encoding='utf-8'):
    if not line.strip():
        continue
    i, txt = line.rstrip('\n').split('\t')
    rate, pitch = ('+10%', '-5Hz') if i == '8b' else ('+18%', '-2Hz')
    subprocess.run(['edge-tts', '--proxy', os.environ['HTTPS_PROXY'], '--voice', 'es-ES-AlvaroNeural', '--rate=' + rate,
                    '--pitch=' + pitch, '--text', txt, '--write-media', f'l{i}.mp3'], env=env, check=True,
                   stdin=subprocess.DEVNULL, capture_output=True)
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', f'l{i}.mp3', '-af', SQ, '-ar', '48000', '-ac', '1',
                    f't{i}.wav'], check=True)
    d = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f't{i}.wav'],
                       capture_output=True, text=True).stdout.strip()
    print(i, d, txt, flush=True)
