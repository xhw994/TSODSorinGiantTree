"""Workshop cover, 1024x1024 JPEG: python -X utf8 tools/make_cover.py [--art FILE] [--cn TEXT] [--en TEXT] [--out FILE]
Series layout (as Typhon's tools/make_cover.py): small top title, black plate with gold border and two gold title lines.
The tree art is cut out of its flat grey backdrop and set on a dusk-forest background (matting and scaling only, no new art).
Output goes to .sorin-build/cover (not listed in the .modinfo, so it never ships; the uploader picks the preview file separately).
"""
import argparse
import glob
import math
import os

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIBRARY = os.path.join(ROOT, '..', 'Civ6 modding', '黎明之剑-素材', '索林巨树')
ART = (glob.glob(os.path.join(LIBRARY, '*三维概念图-v1.png')) or [''])[0]
OUT = os.path.join(ROOT, '.sorin-build', 'cover', 'TSODSorinGiantTree_cover.jpg')

SIZE = 1024
W = H = SIZE
GOLD = (228, 182, 78)

TREE_WIDTH, TREE_BOTTOM = 880, 668   # the grass base ends just above the plate

TOP_TITLE = ''   # the plate carries the series name; set a string to bring the small top line back
TOP_TITLE_FONT = r'C:\Windows\Fonts\segoeuil.ttf'
TOP_TITLE_SIZE = 32
TOP_TITLE_TRACK = 0.50
TOP_TITLE_TOP = 24

PLATE_BOX = (52, 676, 972, 984)
PLATE_FILL = (9, 9, 11)
PLATE_STROKE = 3
GLOW_SPREAD, GLOW_BLUR, GLOW_ALPHA = 5, 7, 0.50
SHADOW_ANGLE, SHADOW_DIST, SHADOW_BLUR, SHADOW_ALPHA = 30, 5, 19, 0.50

TEXT_CN = '黎明之剑：索林巨树'
TEXT_EN = 'Sword of Dawnbreaker: Sorin Giant Tree'
FONT_CN = r'C:\Windows\Fonts\simkai.ttf'
FONT_EN = r'C:\Windows\Fonts\Candara.ttf'
SIZE_CN, SIZE_EN = 76, 64
EN_MAX_WIDTH = 820   # the English line shrinks until it fits inside the plate
MID_CN, MID_EN = 762, 906
TRACK_CN, TRACK_EN = 0.06, 0.02


def cut_out(path):
    """RGBA tree with the flat grey backdrop removed, including the gaps seen between the trunks."""
    img = Image.open(path).convert('RGB')
    px = np.asarray(img).astype(np.float32)
    corners = np.concatenate([px[:24, :24].reshape(-1, 3), px[:24, -24:].reshape(-1, 3),
                              px[-24:, :24].reshape(-1, 3), px[-24:, -24:].reshape(-1, 3)])
    back = np.median(corners, axis=0)
    gone = np.sqrt(((px - back) ** 2).sum(axis=2)) < 26
    alpha = Image.fromarray(np.where(gone, 0, 255).astype(np.uint8), 'L')
    alpha = alpha.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.1))
    out = img.convert('RGBA')
    out.putalpha(alpha)
    return out.crop(out.getchannel('A').point(lambda v: 255 if v > 8 else 0).getbbox())


def backdrop():
    """Dusk forest: deep green-teal vignette, a warm glow behind the crown, darker top for the title."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy = W / 2, 330
    r = np.sqrt(((xx - cx) / 560) ** 2 + ((yy - cy) / 430) ** 2)
    t = np.clip(r, 0, 1.25)
    inner, outer = np.array([46, 92, 66], np.float32), np.array([5, 12, 11], np.float32)
    col = inner[None, None, :] * (1 - np.clip(t, 0, 1))[..., None] + outer[None, None, :] * np.clip(t, 0, 1)[..., None]
    glow = np.exp(-(((xx - cx) / 300) ** 2 + ((yy - 250) / 190) ** 2))[..., None] * np.array([34, 30, 8], np.float32)
    top = np.clip(1 - yy / 150, 0, 1)[..., None] ** 1.5 * 0.55
    img = np.clip((col + glow) * (1 - top), 0, 255).astype(np.uint8)
    return Image.fromarray(img, 'RGB')


def background(path):
    tree = cut_out(path)
    scale = TREE_WIDTH / tree.width
    tree = tree.resize((TREE_WIDTH, round(tree.height * scale)), Image.LANCZOS)
    img = backdrop()
    x, y = (W - tree.width) // 2, TREE_BOTTOM - tree.height
    shadow = Image.new('L', (W, H), 0)
    ImageDraw.Draw(shadow).ellipse((x + 60, TREE_BOTTOM - 40, x + tree.width - 60, TREE_BOTTOM + 34), fill=190)
    shadow = shadow.filter(ImageFilter.GaussianBlur(22))
    img = Image.composite(Image.new('RGB', img.size, (0, 0, 0)), img, shadow)
    img.paste(tree, (x, y), tree)
    return img


def plate_mask(spread=0, offset=(0, 0)):
    m = Image.new('L', (W, H), 0)
    l, t, r, b = PLATE_BOX
    ImageDraw.Draw(m).rectangle((l - spread + offset[0], t - spread + offset[1],
                                 r + spread + offset[0], b + spread + offset[1]), fill=255)
    return m


def draw_plate(img):
    rad = math.radians(SHADOW_ANGLE)
    off = (int(round(-SHADOW_DIST * math.cos(rad))), int(round(SHADOW_DIST * math.sin(rad))))
    shadow = plate_mask(2, off).filter(ImageFilter.GaussianBlur(SHADOW_BLUR)).point(lambda v: int(v * SHADOW_ALPHA))
    img = Image.composite(Image.new('RGB', img.size, (0, 0, 0)), img, shadow)
    glow_mask = plate_mask(GLOW_SPREAD).filter(ImageFilter.GaussianBlur(GLOW_BLUR)).point(lambda v: int(v * GLOW_ALPHA))
    glow = Image.composite(Image.new('RGB', img.size, GOLD), Image.new('RGB', img.size, (0, 0, 0)), glow_mask)
    img = ImageChops.lighter(img, glow)
    ImageDraw.Draw(img).rectangle(PLATE_BOX, fill=PLATE_FILL, outline=GOLD, width=PLATE_STROKE)
    return img


def draw_tracked(d, cx, mid_y, text, font, track, fill=GOLD, stroke=1, top_y=None):
    extra = font.size * track
    widths = [d.textlength(ch, font=font) for ch in text]
    total = sum(widths) + extra * (len(text) - 1)
    ink = d.textbbox((0, 0), text, font=font)
    y = (top_y - ink[1]) if top_y is not None else (mid_y - (ink[1] + ink[3]) / 2.0)
    x = cx - total / 2.0 + extra / 2.0
    for ch, w in zip(text, widths):
        d.text((x, y), ch, font=font, fill=fill, stroke_width=stroke, stroke_fill=fill)
        x += w + extra


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--art', default=ART)
    ap.add_argument('--out', default=OUT)
    ap.add_argument('--cn', default=TEXT_CN)
    ap.add_argument('--en', default=TEXT_EN)
    a = ap.parse_args()
    if not a.art or not os.path.exists(a.art):
        raise SystemExit('tree art not found; pass --art')
    img = draw_plate(background(a.art))
    d = ImageDraw.Draw(img)
    if TOP_TITLE:
        draw_tracked(d, W // 2, None, TOP_TITLE, ImageFont.truetype(TOP_TITLE_FONT, TOP_TITLE_SIZE),
                     TOP_TITLE_TRACK, fill=(255, 255, 255), stroke=0, top_y=TOP_TITLE_TOP)
    cx = (PLATE_BOX[0] + PLATE_BOX[2]) // 2
    draw_tracked(d, cx, MID_CN, a.cn, ImageFont.truetype(FONT_CN, SIZE_CN), TRACK_CN)
    size = SIZE_EN
    while size > 20:
        font = ImageFont.truetype(FONT_EN, size)
        if d.textlength(a.en, font=font) * (1 + TRACK_EN) <= EN_MAX_WIDTH:
            break
        size -= 1
    draw_tracked(d, cx, MID_EN, a.en, font, TRACK_EN)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    img.save(a.out, 'JPEG', quality=92, subsampling=0)
    print('wrote %s (%d KB)' % (os.path.abspath(a.out), os.path.getsize(a.out) // 1024))


if __name__ == '__main__':
    main()
