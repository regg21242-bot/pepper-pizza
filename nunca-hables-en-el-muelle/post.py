"""Post effects shared by stills and the final compositor: memory grade (green + floating water particles)."""
import numpy as np, random, math


def memory_grade(img, t, seed=7):
    """img float32 HxWx3 in 0..1. Greenish-teal flashback tint, soft vignette, floating water particles."""
    h, w, _ = img.shape
    lum = img @ np.array([0.3, 0.55, 0.15], np.float32)
    tint = np.stack([lum * 0.62, lum * 1.12, lum * 0.92], -1)
    out = img * 0.62 + tint * 0.45 + np.array([0.0, 0.02, 0.015], np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
    out *= (1.0 - 0.38 * np.clip(r - 0.45, 0, 1) ** 1.3)[..., None]
    # particles: small soft bubbles drifting up
    rng = random.Random(seed)
    s = w / 1080.0
    for k in range(70):
        x0 = rng.uniform(0, w); y0 = rng.uniform(0, h); sp = rng.uniform(30, 110) * s
        rad = rng.uniform(1.5, 6.0) * s; a = rng.uniform(0.12, 0.45)
        y = (y0 - sp * t) % h
        x = x0 + 12 * s * math.sin(t * rng.uniform(0.6, 1.6) + k)
        x1, x2 = int(max(0, x - rad * 3)), int(min(w, x + rad * 3 + 1))
        y1, y2 = int(max(0, y - rad * 3)), int(min(h, y + rad * 3 + 1))
        if x2 <= x1 or y2 <= y1:
            continue
        d2 = ((xx[y1:y2, x1:x2] - x) ** 2 + (yy[y1:y2, x1:x2] - y) ** 2) / (rad * rad)
        g = a * np.exp(-d2)[..., None]
        out[y1:y2, x1:x2] = out[y1:y2, x1:x2] * (1 - g) + np.array([0.75, 1.0, 0.9], np.float32) * g
    return np.clip(out, 0, 1)
