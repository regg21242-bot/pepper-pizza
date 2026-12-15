import subprocess, os
env = dict(os.environ, SSL_CERT_FILE='/root/.ccr/ca-bundle.crt')
for line in open('lines.tsv', encoding='utf-8'):
    if not line.strip(): continue
    i, txt = line.rstrip('\n').split('\t')
    rate, pitch = ('-12%', '-4Hz') if i == '8b' else ('+0%', '-2Hz')
    subprocess.run(['edge-tts', '--proxy', os.environ['HTTPS_PROXY'], '--voice', 'es-ES-AlvaroNeural', '--rate=' + rate,
                    '--pitch=' + pitch, '--text', txt, '--write-media', f'l{i}.mp3'], env=env, check=True,
                   stdin=subprocess.DEVNULL, capture_output=True)
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', f'l{i}.mp3', '-af',
                    'silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse',
                    '-ar', '48000', '-ac', '1', f't{i}.wav'], check=True)
    d = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f't{i}.wav'],
                       capture_output=True, text=True).stdout.strip()
    print(i, d, txt)
