import os
import sys, math
sys.argv = ['x']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render as R
from PIL import Image, ImageDraw, ImageFilter
import numpy as np

def gold_bar(d, cx, cy, s):
    # stylised gold bar (trapezoid + top face)
    w, h = 300 * s, 120 * s
    top = [(cx - w * 0.35, cy - h / 2), (cx + w * 0.35, cy - h / 2), (cx + w / 2, cy + h / 2), (cx - w / 2, cy + h / 2)]
    d.polygon(top, fill=(232, 176, 40, 255))
    d.polygon([(cx - w * 0.35, cy - h / 2), (cx + w * 0.35, cy - h / 2), (cx + w * 0.3, cy - h / 2 + 18 * s), (cx - w * 0.3, cy - h / 2 + 18 * s)], fill=(255, 226, 120, 255))
    d.polygon([(cx - w / 2, cy + h / 2), (cx - w * 0.35, cy - h / 2), (cx - w * 0.3, cy - h / 2 + 18 * s), (cx - w * 0.44, cy + h / 2)], fill=(190, 130, 20, 255))

def sticker(d, cx, cy, txt, col, size, ang=0, tc=(255, 255, 255)):
    f = R.F('anton', size)
    w, h, oy = R.text_size(d, txt, f)
    lay = Image.new('RGBA', (int(w + 80), int(h + 60)), (0, 0, 0, 0))
    dd = ImageDraw.Draw(lay)
    dd.rounded_rectangle((0, 0, w + 80, h + 60), 22, fill=col + (255,), outline=(255, 255, 255, 255), width=6)
    dd.text((40, 30 - oy), txt, font=f, fill=tc + (255,))
    lay = lay.rotate(ang, resample=Image.BICUBIC, expand=True)
    return lay, (int(cx - lay.width / 2), int(cy - lay.height / 2))

def build(Wt, Ht, path):
    img = R.BG.copy().resize((Wt, Ht)).convert('RGBA')
    # stronger warm glow
    g = Image.new('RGBA', (Wt, Ht), (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
    gd.ellipse((Wt * 0.1, Ht * 0.25, Wt * 0.95, Ht * 0.8), fill=(255, 170, 30, 70))
    img.alpha_composite(g.filter(ImageFilter.GaussianBlur(Wt * 0.12)))
    # chart
    R.W, R.H = Wt, Ht
    vertical = Ht > Wt
    box = (40, int(Ht * 0.30), Wt - 10, int(Ht * 0.80)) if vertical else (int(Wt * 0.40), 90, Wt - 10, Ht - 40)
    i0 = 0
    pmin, pmax = R.view_range(i0, R.NC, 0.06)
    lay = Image.new('RGBA', (Wt, Ht), (0, 0, 0, 0))
    R.draw_chart(lay, R.NC, i0, R.NC + 2, pmin, pmax, box=box, glow_last=False)
    glow = lay.filter(ImageFilter.GaussianBlur(14))
    img.alpha_composite(glow); img.alpha_composite(lay)
    d = ImageDraw.Draw(img)
    X = lambda i: box[0] + (i - i0 + 0.5) * (box[2] - box[0] - 120) / (R.NC + 2 - i0)
    Y = lambda p: box[3] - (p - pmin) / (pmax - pmin) * (box[3] - box[1])
    # circle today's candle
    hx, hy = X(R.TODAY), (Y(R.Hh[R.TODAY]) + Y(R.L[R.TODAY])) / 2
    rr = 70 if vertical else 46
    d.ellipse((hx - rr * 0.8, hy - rr * 1.3, hx + rr * 0.8, hy + rr * 1.3), outline=(255, 222, 0, 255), width=10 if vertical else 7)
    if vertical:
        R.draw_text_c(d, Wt / 2, 140, 'WHY JOBS DATA', R.F('anton', 150), (255, 255, 255, 255), stroke=10)
        R.draw_text_c(d, Wt / 2, 330, 'MOVES GOLD', R.F('anton', 170), (255, 200, 61, 255), stroke=10)
        st, pos = sticker(d, Wt / 2, 640, 'JOBS › RATES › $ › GOLD', (40, 46, 66), 70, -3); img.alpha_composite(st, pos)
        d = ImageDraw.Draw(img)
        f = R.F('anton', 110)
        w, h, oy = R.text_size(d, 'EXPLAINED', f)
        d.rounded_rectangle((Wt / 2 - w / 2 - 40, 1560, Wt / 2 + w / 2 + 40, 1560 + h + 60), 26, fill=(255, 222, 0, 255))
        d.text((Wt / 2 - w / 2, 1590 - oy), 'EXPLAINED', font=f, fill=(0, 0, 0, 255))
        bd, bp = R.make_badge(96)
        img.alpha_composite(bd, (int(Wt / 2 - 250 - bp), 1790 - bp))
        d = ImageDraw.Draw(img)
        d.text((Wt / 2 - 135, 1796), 'GOLD-IQ-AI', font=R.F('Black', 40), fill=(255, 255, 255, 255))
        d.text((Wt / 2 - 134, 1846), 'EDUCATIONAL ONLY', font=R.F('ExtraBold', 30), fill=(255, 200, 61, 255))
    else:
        R.draw_text_c(d, 265, 40, 'WHY JOBS', R.F('anton', 100), (255, 255, 255, 255), stroke=7)
        R.draw_text_c(d, 265, 165, 'DATA MOVES', R.F('anton', 100), (255, 255, 255, 255), stroke=7)
        R.draw_text_c(d, 265, 290, 'GOLD', R.F('anton', 120), (255, 200, 61, 255), stroke=7)
        f = R.F('anton', 84)
        w, h, oy = R.text_size(d, 'EXPLAINED', f)
        d.rounded_rectangle((265 - w / 2 - 30, 460, 265 + w / 2 + 30, 460 + h + 44), 20, fill=(255, 222, 0, 255))
        d.text((265 - w / 2, 482 - oy), 'EXPLAINED', font=f, fill=(0, 0, 0, 255))
        d.text((90, 640), 'EDUCATIONAL ONLY', font=R.F('ExtraBold', 30), fill=(255, 200, 61, 255))
        bd, bp = R.make_badge(84)
        img.alpha_composite(bd, (Wt - 84 - 24 - bp, Ht - 84 - 24 - bp))
    img.convert('RGB').save(path, quality=95)

build(1080, 1920, R.B + 'cover_1080x1920.jpg')
build(1280, 720, R.B + 'thumbnail_1280x720.jpg')
print('ok')
