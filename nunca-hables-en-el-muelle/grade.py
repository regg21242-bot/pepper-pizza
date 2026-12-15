"""Colour grades applied per frame after rendering.

memory(img, colour_mask=None, k_colour=0.0, seed=0): near-black-and-white sepia + vignette + light grain.
  colour_mask (HxW float 0..1) marks pixels that get their colour back (coral), scaled by k_colour.
"""
import numpy as np
from PIL import Image


def memory(img, colour_mask=None, k_colour=0.0, seed=0, strength=0.9):
    a = np.asarray(img.convert('RGB')).astype(np.float32) / 255.0
    h, w, _ = a.shape
    lum = a @ np.array([0.299, 0.587, 0.114], np.float32)
    lum = np.clip((lum - 0.04) * 1.08, 0, 1)
    sep = np.stack([lum * 1.07 + 0.03, lum * 0.92 + 0.02, lum * 0.72], -1)
    out = a * (1 - strength) + sep * strength
    if colour_mask is not None and k_colour > 0:
        m = (colour_mask * k_colour)[..., None]
        out = out * (1 - m) + a * m
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
    vig = 1.0 - 0.55 * np.clip((r - 0.55) / 0.85, 0, 1) ** 1.6
    out = out * vig[..., None]
    rng = np.random.default_rng(seed)
    g = rng.normal(0, 0.028, (h, w)).astype(np.float32)
    out = out + g[..., None]
    return Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8))


if __name__ == '__main__':
    import sys
    memory(Image.open(sys.argv[1])).save(sys.argv[2])
