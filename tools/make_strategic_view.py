#!/usr/bin/env python
"""Build the Sorin Giant Tree strategic-view sprites from two painted sources on magenta.

Reads the tree and the construction badge (2048 px, flat #FF00FF background), keys them out,
and writes four 256x256 sprites in the vanilla DDS layout (RGBA8, full mip chain):
  Wonders_SorinGreatTree_Visible / _Revealed / _UnderConstruction_Visible / _UnderConstruction_Revealed
plus the matching .tex descriptors into ArtSource/Textures, and a preview sheet into
.sorin-build/strategic-view/out. Pillaged entries reuse the completed sprites (see the artdef).

Usage: python tools/make_strategic_view.py [--tree PNG|JPG] [--badge PNG|JPG] [--vanilla-dir DIR]
"""
import argparse
import os
import sys

import cv2
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, '.sorin-build', 'strategic-view', 'src')
OUT = os.path.join(ROOT, '.sorin-build', 'strategic-view', 'out')
TEX = os.path.join(ROOT, 'ArtSource', 'Textures')
VANILLA = r"D:\Games\Steam\steamapps\common\Sid Meier's Civilization VI SDK Assets\Civ6\pantry\Textures"

S = 256
NAME = 'Wonders_SorinGreatTree'
# Layout: vanilla subjects are 155-190 px wide; the game centres the 256 canvas on the hex, so the subject box is centred.
TREE_WIDTH, TREE_CX, TREE_CY = 0.69, 0.50, 0.495
BADGE_WIDTH = 0.25
SHADOW_ALPHA, SHADOW_SHEAR, SHADOW_SQUASH = 0.32, 0.22, 0.30
OUTLINE = (22, 15, 10)
# One stray "eye" dot the image tool painted on a leaf clump: (x, y, radius) in source pixels.
ERASE = [(936, 1147, 16)]
# Revealed look: vanilla maps luminance onto this ochre ramp (mean of four wonders, 8 luminance bins).
RAMP_L = [0, 16, 47, 79, 111, 143, 175, 207, 239, 255]
RAMP = np.array([(63, 52, 15), (66, 55, 17), (86, 71, 29), (113, 92, 43), (132, 107, 54),
                 (152, 124, 66), (170, 138, 76), (194, 158, 91), (211, 171, 101), (216, 175, 104)], np.float32)


def read_rgb(path):
    bgr = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)


def ellipse(n):
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n))


def key_out(rgb, fill_holes):
    """Return (rgb, alpha) with the magenta removed; enclosed magenta gaps become dark fill."""
    h, w, _ = rgb.shape
    corners = np.concatenate([rgb[:40, :40].reshape(-1, 3), rgb[:40, -40:].reshape(-1, 3),
                              rgb[-40:, :40].reshape(-1, 3), rgb[-40:, -40:].reshape(-1, 3)])
    bg = np.median(corners, axis=0)
    dist = np.abs(rgb.astype(np.int16) - bg.astype(np.int16)).sum(-1)
    solid = (dist > 100).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(solid, connectivity=8)
    keep = np.zeros(n, bool)
    keep[1:] = stats[1:, cv2.CC_STAT_AREA] > 200
    solid = keep[lab].astype(np.uint8)

    lum = rgb.astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)
    dark = np.median(rgb[(solid > 0) & (lum < 45)], axis=0)
    out = rgb.copy()
    edge_src = solid.copy()  # before holes are filled: its edges include the rims of the gaps
    if fill_holes:
        n, lab = cv2.connectedComponents((1 - solid).astype(np.uint8), connectivity=4)
        holes = (lab != lab[0, 0]) & (solid == 0)
        solid = (solid | holes).astype(np.uint8)
        out[holes] = dark
        print('  filled %d enclosed magenta px' % holes.sum())
    # Pull magenta spill out of the band just inside every edge, then shave the edge itself.
    band = (edge_src > 0) & (cv2.erode(edge_src, ellipse(15)) == 0)
    g = out[..., 1].astype(int)
    tint = band & (np.minimum(out[..., 0], out[..., 2]).astype(int) > g + 8)
    out[tint] = dark
    print('  despilled %d edge px' % tint.sum())
    alpha = cv2.erode(solid, ellipse(5))
    return out, alpha


def erase_spots(rgb, spots):
    mask = np.zeros(rgb.shape[:2], np.uint8)
    for x, y, r in spots:
        cv2.circle(mask, (x, y), r, 255, -1)
    return cv2.inpaint(rgb, mask, 6, cv2.INPAINT_TELEA)


def brighten(rgb, gamma=0.88, sat=1.15):
    f = (rgb.astype(np.float32) / 255.0) ** gamma
    hsv = cv2.cvtColor(f, cv2.COLOR_RGB2HSV)
    hsv[..., 1] = np.clip(hsv[..., 1] * sat, 0, 1)
    return np.clip(cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB) * 255.0, 0, 255)


def fit(rgb, alpha, width_px):
    """Crop to the subject and scale to width_px with premultiplied alpha. Returns float RGB and alpha 0..1."""
    ys, xs = np.where(alpha > 0)
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    c = rgb[y0:y1, x0:x1].astype(np.float32)
    a = alpha[y0:y1, x0:x1].astype(np.float32)
    tw = int(round(width_px))
    th = int(round((y1 - y0) * tw / (x1 - x0)))
    pm = cv2.resize(c * a[..., None], (tw, th), interpolation=cv2.INTER_AREA)
    a2 = cv2.resize(a, (tw, th), interpolation=cv2.INTER_AREA)
    rgb2 = pm / np.maximum(a2[..., None], 1e-4)
    # Last magenta specks: red and blue both above green never occurs in greens, browns, cream or the badge.
    spill = (rgb2[..., 0] > rgb2[..., 1] + 8) & (rgb2[..., 2] > rgb2[..., 1] + 8)
    rgb2[spill, 0] = rgb2[spill, 2] = rgb2[spill, 1]
    return rgb2, a2


def paste(canvas_rgb, canvas_a, rgb, a, x, y):
    """Composite a premultiplied-correct layer onto the canvas (float, in place)."""
    h, w = a.shape
    sl = (slice(y, y + h), slice(x, x + w))
    ca = canvas_a[sl]
    oa = a + ca * (1 - a)
    canvas_rgb[sl] = (rgb * a[..., None] + canvas_rgb[sl] * (ca * (1 - a))[..., None]) / np.maximum(oa[..., None], 1e-4)
    canvas_a[sl] = oa


def build_visible(tree_rgb, tree_a):
    rgb, a = fit(tree_rgb, tree_a, S * TREE_WIDTH)
    th, tw = a.shape
    # The game puts the canvas centre on the hex centre, so centre the subject box there (like vanilla Stonehenge).
    cx, cy = int(S * TREE_CX), int(S * TREE_CY)
    x0, y0 = cx - tw // 2, cy - th // 2
    bottom = y0 + th
    layer_rgb = np.zeros((S, S, 3), np.float32)
    layer_a = np.zeros((S, S), np.float32)
    paste(layer_rgb, layer_a, rgb, a, x0, y0)
    # Dark outer stroke ~2 px under the tree.
    stroke = cv2.GaussianBlur(cv2.dilate(layer_a, ellipse(5)), (0, 0), 0.7)
    stroke = np.clip(stroke, 0, 1)
    under_rgb = np.empty_like(layer_rgb)
    under_rgb[:] = OUTLINE
    out_rgb = np.zeros_like(layer_rgb)
    out_a = np.zeros_like(layer_a)
    paste(out_rgb, out_a, under_rgb, stroke, 0, 0)
    paste(out_rgb, out_a, layer_rgb, layer_a, 0, 0)
    # Shadow: silhouette sheared to the right and squashed onto the ground, black at ~0.32 alpha.
    k, m, yb = SHADOW_SHEAR, SHADOW_SQUASH, bottom
    M = np.float32([[1, -k, k * yb], [0, m, (1 - m) * yb + 3]])
    sh = cv2.warpAffine(out_a, M, (S, S), flags=cv2.INTER_LINEAR)
    sh = cv2.GaussianBlur(sh, (0, 0), 2.2) * SHADOW_ALPHA
    final_rgb = np.zeros_like(out_rgb)
    final_a = np.zeros_like(out_a)
    paste(final_rgb, final_a, np.zeros_like(out_rgb), np.clip(sh, 0, 1), 0, 0)
    paste(final_rgb, final_a, out_rgb, out_a, 0, 0)
    return final_rgb, final_a, (cx, y0 + th * 0.5)


def add_badge(rgb, a, badge_rgb, badge_a, centre):
    b_rgb, b_a = fit(badge_rgb, badge_a, S * BADGE_WIDTH)
    bh, bw = b_a.shape
    x, y = int(round(centre[0] - bw / 2)), int(round(centre[1] - bh / 2))
    out_rgb, out_a = rgb.copy(), a.copy()
    paste(out_rgb, out_a, b_rgb, b_a, x, y)
    return out_rgb, out_a


def revealed(rgb, a):
    lum = rgb @ np.array([0.299, 0.587, 0.114], np.float32)
    out = np.stack([np.interp(lum, RAMP_L, RAMP[:, i]) for i in range(3)], -1)
    return out.astype(np.float32), a


def to_rgba8(rgb, a):
    return np.dstack([np.clip(rgb + 0.5, 0, 255), np.clip(a * 255 + 0.5, 0, 255)]).astype(np.uint8)


def mip_chain(rgba):
    """Premultiplied box downsample so transparent texels do not darken the edges."""
    levels = [rgba]
    cur = rgba.astype(np.float32)
    while cur.shape[0] > 1:
        a = cur[..., 3:4] / 255.0
        pm = np.concatenate([cur[..., :3] * a, cur[..., 3:4]], -1)
        h, w = cur.shape[0] // 2, cur.shape[1] // 2
        pm = pm.reshape(h, 2, w, 2, 4).mean((1, 3))
        a2 = pm[..., 3:4] / 255.0
        cur = np.concatenate([pm[..., :3] / np.maximum(a2, 1e-4), pm[..., 3:4]], -1)
        levels.append(np.clip(cur + 0.5, 0, 255).astype(np.uint8))
    return levels


def write_dds(path, rgba, header):
    with open(path, 'wb') as f:
        f.write(header)
        for lv in mip_chain(rgba):
            f.write(np.ascontiguousarray(lv).tobytes())


def write_tex(path, template, name, source_object):
    t = template.replace('Wonders_Stonehenge_Visible', name)
    t = t.replace('//civ6/main/ArtDev/StrategicView/Wonders/Wonders_Stonehenge.psd', NAME + '.png')
    t = t.replace('<m_SourceObjectName text="Visible"/>', '<m_SourceObjectName text="%s"/>' % source_object)
    t = t.replace('<m_ExportedTime>2262774026</m_ExportedTime>', '<m_ExportedTime>0</m_ExportedTime>')
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(t)


def checker(w, h, s=8):
    yy, xx = np.mgrid[0:h, 0:w]
    c = ((xx // s + yy // s) % 2).astype(np.float32)
    return np.dstack([70 + 26 * c, 78 + 26 * c, 88 + 28 * c])


def sheet(tiles, path):
    pad = 6
    w = len(tiles) * (S + pad) + pad
    img = np.full((S + 2 * pad, w, 3), 30, np.float32)
    for i, rgba in enumerate(tiles):
        bg = checker(S, S)
        a = rgba[..., 3:4].astype(np.float32) / 255.0
        comp = rgba[..., :3] * a + bg * (1 - a)
        img[pad:pad + S, pad + i * (S + pad):pad + i * (S + pad) + S] = comp
    out = np.clip(img, 0, 255).astype(np.uint8)
    cv2.imencode('.png', cv2.cvtColor(out, cv2.COLOR_RGB2BGR))[1].tofile(path)


def load_vanilla(name):
    p = os.path.join(VANILLA, name + '.dds')
    raw = np.fromfile(p, np.uint8)
    return raw[128:128 + S * S * 4].reshape(S, S, 4)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', default=os.path.join(SRC, '战略视图-巨树.jpg'))
    ap.add_argument('--badge', default=os.path.join(SRC, '战略视图-施工徽章.jpg'))
    ap.add_argument('--vanilla-dir', default=VANILLA)
    ap.add_argument('--no-install', action='store_true', help='only write previews, leave ArtSource/Textures alone')
    args = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)

    print('tree:', args.tree)
    tree, tree_a = key_out(read_rgb(args.tree), fill_holes=True)
    tree = erase_spots(tree, ERASE)
    tree = brighten(tree)
    print('badge:', args.badge)
    badge, badge_a = key_out(read_rgb(args.badge), fill_holes=False)
    badge = brighten(badge, gamma=0.95, sat=1.05)

    vis_rgb, vis_a, centre = build_visible(tree, tree_a)
    uc_rgb, uc_a = add_badge(vis_rgb, vis_a, badge, badge_a, centre)
    sprites = {
        NAME + '_Visible': to_rgba8(vis_rgb, vis_a),
        NAME + '_UnderConstruction_Visible': to_rgba8(uc_rgb, uc_a),
        NAME + '_Revealed': to_rgba8(*revealed(vis_rgb, vis_a)),
        NAME + '_UnderConstruction_Revealed': to_rgba8(*revealed(uc_rgb, uc_a)),
    }

    prev = [sprites[NAME + '_Visible'], sprites[NAME + '_UnderConstruction_Visible'],
            sprites[NAME + '_Revealed'], sprites[NAME + '_UnderConstruction_Revealed']]
    for v in ('Wonders_Oracle_Visible', 'Wonders_Oracle_UnderConstruction_Visible', 'Wonders_Oracle_Revealed'):
        try:
            prev.append(load_vanilla(v))
        except OSError:
            pass
    sheet(prev, os.path.join(OUT, 'preview.png'))
    for k, v in sprites.items():
        cv2.imencode('.png', cv2.cvtColor(v, cv2.COLOR_RGBA2BGRA))[1].tofile(os.path.join(OUT, k + '.png'))

    if args.no_install:
        print('previews only ->', OUT)
        return 0
    vp = os.path.join(args.vanilla_dir, 'Wonders_Stonehenge_Visible')
    header = open(vp + '.dds', 'rb').read(128)
    template = open(vp + '.tex', encoding='utf-8').read()
    for k, v in sprites.items():
        write_dds(os.path.join(TEX, k + '.dds'), v, header)
        write_tex(os.path.join(TEX, k + '.tex'), template, k, 'Revealed' if k.endswith('Revealed') else 'Visible')
        print('wrote', k)
    return 0


if __name__ == '__main__':
    sys.exit(main())
