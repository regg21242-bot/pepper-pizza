# YouTube Short: "¡Mi perrito era así de chiquito!"

Short vertical animado en 3D (1080x1920, 30 fps, ~43 s) para niños de 5 a 10 años.

- `scene.py`: escena de Blender (bpy) con el mundo, los personajes de bloques y los 22 planos. Modos `--check` (verifica encuadre y ojos visibles en cada cuadro), `--stills` (fotogramas de revisión) y `--export-faces`.
- `audio/`: guion, transcripción de Whisper con tiempos por palabra (`words.json`).
- `audio_build.py`: música original sintetizada (libre de derechos) y efectos de sonido.
- `composite.py`: subtítulos palabra por palabra, títulos y contadores con codificación final a MP4 H.264.
