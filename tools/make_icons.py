"""Cut SourceArt/SORIN_WonderIcon.png into the six loose icon DDS files in Textures/.

The crop is the square around the alpha bounding box plus a 12 px margin; each DDS keeps the header already
in Textures/ (uncompressed RGBA8, no mips). Scaling is done on premultiplied colour so edges stay clean.
"""
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
TEXTURES = ROOT / "Textures"
SIZES = (256, 128, 64, 50, 38, 32)
MARGIN = 12


def dds_path(size):
    return TEXTURES / ("ICON_BUILDING_SORIN_GREAT_TREE_%d.dds" % size)


def resize_premultiplied(img, size):
    a = np.asarray(img).astype(np.float32)
    alpha = a[..., 3:] / 255
    pre = Image.fromarray(np.concatenate([a[..., :3] * alpha, a[..., 3:]], -1).round().astype(np.uint8), "RGBA")
    small = np.asarray(pre.resize((size, size), Image.LANCZOS)).astype(np.float32)
    al = small[..., 3:] / 255
    rgb = np.where(al > 0, small[..., :3] / np.maximum(al, 1e-6), 0)
    return np.concatenate([np.clip(rgb, 0, 255), small[..., 3:]], -1).round().astype(np.uint8)


src = Image.open(ROOT / "SourceArt" / "SORIN_WonderIcon.png").convert("RGBA")
x0, y0, x1, y1 = src.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
side = max(x1 - x0, y1 - y0) + 2 * MARGIN
cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
square = src.crop((round(cx - side / 2), round(cy - side / 2), round(cx + side / 2), round(cy + side / 2)))
for size in SIZES:
    header = dds_path(size).read_bytes()[:128]
    dds_path(size).write_bytes(header + resize_premultiplied(square, size).tobytes())
print("wrote", ", ".join(dds_path(s).name for s in SIZES))
