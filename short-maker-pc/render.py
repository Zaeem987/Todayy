import json, math, os, sys, re
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from multiprocessing import Pool

B = os.environ.get('SM_BUILD', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'build')) + os.sep
W, H, FPS = 1080, 1920, 30
M = json.load(open(B + 'voice.json'))
T_END = M[-1]['end'] + 2.0
NF = int(T_END * FPS)

# ---------------- data ----------------
C = [list(map(float, c.split())) for c in open(B + 'gc_4h.txt').read().strip().split('|')]
O = np.array([c[0] for c in C]); Hh = np.array([c[1] for c in C]); L = np.array([c[2] for c in C]); Cl = np.array([c[3] for c in C])
# DAILY GC=F candles 19 Oct .. 2 Dec 2026 (Yahoo; last = Wed 2 Dec, live at ~12:50 UTC)
LOW_I = int(np.argmin(L))   # Wed 25 Nov low
NC = len(C)
TODAY = NC - 1
I0 = 0

# Ad-safety (Google Ads disapproved 26/27/30 Nov promos for "Unreliable claims"):
# no ticker, no % moves, no outcome words; disclaimer on screen for the first 3 s.
# adsafe.py checks every on-screen string before a build.
DATE_TAG = 'GOLD · 2 DEC'
INTRO_DISCLAIMER_S = 3.0

# ---------------- fonts ----------------
def mont(sz, wt='Black'):
    f = ImageFont.truetype(B + 'Montserrat.ttf', sz)
    try: f.set_variation_by_name(wt)
    except Exception: pass
    return f
_fc = {}
def F(kind, sz):
    k = (kind, sz)
    if k not in _fc:
        if kind == 'anton': _fc[k] = ImageFont.truetype(B + 'Anton.ttf', sz)
        elif kind == 'bebas': _fc[k] = ImageFont.truetype(B + 'Bebas.ttf', sz)
        else: _fc[k] = mont(sz, kind)
    return _fc[k]

GOLD = (255, 200, 61); YEL = (255, 222, 0); GRN = (34, 214, 110); RED = (255, 69, 69); WHITE = (255, 255, 255)
BG1 = (6, 8, 14); BG2 = (18, 22, 36)

# ---------------- timeline ----------------
def scene_start(name):
    return min(m['start'] for m in M if m['scene'] == name)
SC = {}
names = ['hook', 'ask', 'step1', 'step2', 'step3', 'reverse', 'calendar', 'either', 'cta']
for i, n in enumerate(names):
    s = 0 if n == 'hook' else scene_start(n) - 0.12
    SC[n] = s
SC_END = {n: (SC[names[i + 1]] if i + 1 < len(names) else T_END) for i, n in enumerate(names)}
def which(t):
    cur = 'hook'
    for n in names:
        if t >= SC[n]: cur = n
    return cur

# word timings
WORDS = []
for m in M:
    toks = m['text'].split()
    wts = []
    for tk in toks:
        w = len(re.sub(r'[^\w]', '', tk)) + 1.5
        if re.search(r'\d', tk): w = 12 + (6 if '-' in tk else 0)
        if tk.endswith(('.', ',', '?', ':')): w += 2.5
        if tk.endswith('...'): w += 4
        wts.append(w)
    tot = sum(wts); t = m['start']; d = m['end'] - m['start']
    for tk, w in zip(toks, wts):
        WORDS.append(dict(w=tk, s=t, e=t + d * w / tot, scene=m['scene'], sent=m['start']))
        t += d * w / tot
if os.path.exists(B + 'words.json'):
    WORDS = json.load(open(B + 'words.json'))
# group into chunks of up to 3 words (break at punctuation)
CHUNKS = []
cur = []
for wd in WORDS:
    # a negation always starts its own chunk, so "NOT FINANCIAL ADVICE." stays together
    # ("FINANCIAL ADVICE." alone on screen reads as the opposite)
    neg = re.sub(r'[^A-Z]', '', wd['w'].upper()) in ('NOT', 'NO', 'NEVER')
    if cur and (cur[0]['sent'] != wd['sent'] or neg):
        CHUNKS.append(cur); cur = []
    cur.append(wd)
    if len(cur) >= 3 or wd['w'].endswith(('.', ',', '?', ':', '...')):
        CHUNKS.append(cur); cur = []
if cur: CHUNKS.append(cur)

# ---------------- SFX cues ----------------
HOOK2 = M[0]['end'] - 0.6   # the word "jobs!"
cues = [('impact', 0.22), ('riser', 0.3), ('impact', HOOK2), ('pop', HOOK2)]
for n in names[1:]:
    cues.append(('whoosh', SC[n] - 0.15))
cues += [('pop', SC['ask'] + 0.5), ('pop', SC['ask'] + 1.1), ('pop', SC['ask'] + 1.7),
         ('impact', SC['step1'] + 0.05), ('pop', SC['step1'] + 0.4), ('neg', M[3]['start'] + 0.2),
         ('impact', SC['step2'] + 0.05), ('pop', SC['step2'] + 0.5), ('pop', SC['step2'] + 1.0), ('ding', M[5]['start'] + 1.2),
         ('impact', SC['step3'] + 0.05), ('pop', SC['step3'] + 0.4), ('neg', M[7]['start'] + 0.6),
         ('impact', SC['reverse'] + 0.1), ('pop', SC['reverse'] + 0.5), ('pop', SC['reverse'] + 0.9), ('pop', SC['reverse'] + 1.3), ('ding', SC['reverse'] + 1.7),
         ('pop', SC['calendar'] + 0.4), ('pop', SC['calendar'] + 1.1), ('impact', SC['either'] + 0.2),
         ('impact', SC['cta'] + 0.1), ('ding', M[11]['start'] + 1.0), ('pop', M[12]['start']), ('ding', M[13]['start'])]
for k in range(12):
    cues.append(('tick', SC['hook'] + 0.3 + k * 0.06))
json.dump(cues, open(B + 'cues.json', 'w'))

# ---------------- helpers ----------------
def ease(x): x = max(0, min(1, x)); return 1 - (1 - x) ** 3
def easeio(x): x = max(0, min(1, x)); return x * x * (3 - 2 * x)
def back(x):
    x = max(0, min(1, x)); c1 = 1.70158; c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2
def lerp(a, b, x): return a + (b - a) * x

def make_bg():
    y = np.linspace(0, 1, H)[:, None]; x = np.linspace(-1, 1, W)[None, :]
    base = np.zeros((H, W, 3))
    for i in range(3): base[..., i] = BG1[i] + (BG2[i] - BG1[i]) * (1 - abs(y - 0.45) * 1.6).clip(0, 1)
    # gold glow
    g = np.exp(-((x * 0.9) ** 2 + ((y - 0.38) * 2.2) ** 2) * 2.0)
    base[..., 0] += 40 * g; base[..., 1] += 28 * g; base[..., 2] += 4 * g
    vig = 1 - 0.55 * ((x ** 2) * 0.6 + ((y - 0.5) * 2) ** 2 * 0.5)
    base *= vig[..., None].clip(0.3, 1)
    return Image.fromarray(base.clip(0, 255).astype(np.uint8))
BG = make_bg()
rng = np.random.default_rng(3)
PART = rng.random((60, 4))

def text_size(d, s, f):
    b = d.textbbox((0, 0), s, font=f); return b[2] - b[0], b[3] - b[1], b[1]

def draw_text_c(d, cx, y, s, f, fill, stroke=0, sc=(0, 0, 0)):
    w, h, oy = text_size(d, s, f)
    d.text((cx - w / 2, y - oy), s, font=f, fill=fill, stroke_width=stroke, stroke_fill=sc)
    return w, h

def rrect(d, box, r, fill=None, outline=None, width=1):
    d.rounded_rectangle(box, r, fill=fill, outline=outline, width=width)

def scaled_layer(img, s, cx, cy):
    """scale an RGBA layer about (cx,cy)"""
    if abs(s - 1) < 1e-3: return img
    w, h = img.size; nw, nh = int(w * s), int(h * s)
    im = img.resize((nw, nh), Image.BICUBIC)
    out = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    out.paste(im, (int(cx - cx * s), int(cy - cy * s)), im)
    return out

# ---------------- chart ----------------
CH = (60, 330, 1020, 1130)  # chart box
HB = (60, 200, 1020, 880)

def draw_chart(img, n_vis, i0, i1, pmin, pmax, alpha=255, levels=(), proj=None, glow_last=True, box=CH, dim=False):
    layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x0, y0, x1, y1 = box
    pw = x1 - x0 - 120  # leave price axis
    slots = (i1 - i0)
    cw = pw / slots
    def X(i): return x0 + (i - i0 + 0.5) * cw
    def Y(p): return y1 - (p - pmin) / (pmax - pmin) * (y1 - y0)
    # grid
    step = 50 if pmax - pmin < 500 else 100
    p = math.ceil(pmin / step) * step
    gf = F('SemiBold', 26)
    while p < pmax:
        yy = Y(p)
        d.line([(x0, yy), (x1 - 110, yy)], fill=(255, 255, 255, 22), width=1)
        p += step
    # levels
    for lv in levels:
        kind = lv[0]
        if kind == 'line':
            _, price, col, label, a = lv
            yy = Y(price)
            for xx in range(int(x0), int(x1 - 110), 26):
                d.line([(xx, yy), (xx + 15, yy)], fill=col + (int(220 * a),), width=4)
            lf = F('ExtraBold', 30)
            tw, th, oy = text_size(d, label, lf)
            lx = x1 - 130 - tw - 20
            rrect(d, (lx, yy + 8, lx + tw + 20, yy + 48), 8, fill=col + (int(235 * a),))
            d.text((lx + 10, yy + 12 - oy + 3), label, font=lf, fill=(0, 0, 0, int(255 * a)))
        elif kind == 'zone':
            _, pa, pb, col, label, a = lv
            d.rectangle((x0, Y(pb), x1 - 110, Y(pa)), fill=col + (int(60 * a),))
            lf = F('ExtraBold', 28)
            tw, th, oy = text_size(d, label, lf)
            d.text((x1 - 120 - tw, Y(pb) - 40 - oy), label, font=lf, fill=col + (int(255 * a),))
    # candles
    for i in range(max(i0, 0), min(NC, int(math.ceil(n_vis)))):
        if i > n_vis: break
        frac = min(1, n_vis - i) if i == int(n_vis) else 1
        o, h, l, c = O[i], Hh[i], L[i], Cl[i]
        if frac < 1: c = o + (c - o) * frac; h = max(o, c) + (h - max(o, c)) * frac; l = min(o, c) - (min(o, c) - l) * frac
        col = GRN if c >= o else RED
        xx = X(i)
        a = alpha if not dim else int(alpha * 0.35)
        d.line([(xx, Y(h)), (xx, Y(l))], fill=col + (a,), width=max(2, int(cw * 0.12)))
        top, bot = Y(max(o, c)), Y(min(o, c))
        if bot - top < 2: bot = top + 2
        d.rectangle((xx - cw * 0.36, top, xx + cw * 0.36, bot), fill=col + (a,))
    # live price tag
    if glow_last and n_vis >= 1:
        li = min(NC - 1, int(n_vis) if n_vis < NC else NC - 1)
        fr = n_vis - int(n_vis)
        lp = Cl[li] if n_vis >= NC else O[li] + (Cl[li] - O[li]) * min(1, fr)
        yy = Y(lp)
        d.line([(X(li), yy), (x1 - 110, yy)], fill=GOLD + (120,), width=2)
        tf = F('ExtraBold', 30)
        s = f'{lp:,.0f}'
        tw, th, oy = text_size(d, s, tf)
        rrect(d, (x1 - 112, yy - 24, x1 - 112 + tw + 22, yy + 24), 8, fill=GOLD + (255,))
        d.text((x1 - 101, yy - oy - th / 2), s, font=tf, fill=(0, 0, 0, 255))
    # projection path
    if proj:
        pts, col, prog = proj
        pts2 = [(X(i), Y(p)) for i, p in pts]
        # draw progressive polyline
        segs = len(pts2) - 1
        upto = prog * segs
        drawn = [pts2[0]]
        for k in range(segs):
            if upto <= k: break
            f2 = min(1, upto - k)
            ax, ay = pts2[k]; bx, by = pts2[k + 1]
            drawn.append((ax + (bx - ax) * f2, ay + (by - ay) * f2))
        for k in range(len(drawn) - 1):
            d.line([drawn[k], drawn[k + 1]], fill=col + (255,), width=10, joint='curve')
        if len(drawn) >= 2:
            ax, ay = drawn[-2]; bx, by = drawn[-1]
            ang = math.atan2(by - ay, bx - ax); s = 34
            p1 = (bx + s * math.cos(ang), by + s * math.sin(ang))
            p2 = (bx + s * 0.8 * math.cos(ang + 2.4), by + s * 0.8 * math.sin(ang + 2.4))
            p3 = (bx + s * 0.8 * math.cos(ang - 2.4), by + s * 0.8 * math.sin(ang - 2.4))
            d.polygon([p1, p2, p3], fill=col + (255,))
    img.alpha_composite(layer)
    return X, Y

def view_range(i0, i1, extra=0.08):
    lo = L[max(0, i0):min(NC, i1)].min(); hi = Hh[max(0, i0):min(NC, i1)].max()
    pad = (hi - lo) * extra
    return lo - pad, hi + pad

# ---------------- UI pieces ----------------
LOGO = Image.open(B + 'logo_G.png').convert('RGBA')
def make_badge(sz, glow=True):
    pad = int(sz * 0.35)
    im = Image.new('RGBA', (sz + 2 * pad, sz + 2 * pad), (0, 0, 0, 0))
    if glow:
        g = Image.new('RGBA', im.size, (0, 0, 0, 0))
        ImageDraw.Draw(g).rounded_rectangle((pad, pad, pad + sz, pad + sz), int(sz * 0.26), fill=(255, 190, 40, 150))
        im.alpha_composite(g.filter(ImageFilter.GaussianBlur(sz * 0.14)))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((pad, pad, pad + sz, pad + sz), int(sz * 0.26), fill=(10, 12, 18, 255), outline=(255, 205, 80, 255), width=max(2, sz // 30))
    lw = int(sz * 0.68); lh = int(lw * LOGO.height / LOGO.width)
    lg = LOGO.resize((lw, lh), Image.LANCZOS)
    im.alpha_composite(lg, (pad + (sz - lw) // 2, pad + (sz - lh) // 2))
    return im, pad
BADGE, BPAD = make_badge(84)
BADGE_BIG, BPAD_BIG = make_badge(150)

def header(d, t):
    # progress bar
    d.rectangle((0, 0, W, 10), fill=(255, 255, 255, 40))
    d.rectangle((0, 0, int(W * t / T_END), 10), fill=GOLD + (255,))
    # brand
    f = F('Black', 36)
    d.text((140, 50), 'GOLD-IQ-AI', font=f, fill=WHITE + (255,))
    d.text((141, 94), '@GoldIQAI', font=F('SemiBold', 24), fill=(255, 205, 80, 210))
    f2 = F('ExtraBold', 30)
    s = DATE_TAG
    tw, th, oy = text_size(d, s, f2)
    rrect(d, (W - 60 - tw - 40, 58, W - 60, 114), 28, fill=(255, 255, 255, 30), outline=GOLD + (200,), width=2)
    d.text((W - 60 - tw - 20, 86 - oy - th / 2), s, font=f2, fill=GOLD + (255,))

def footer(d):
    f = F('SemiBold', 26)
    draw_text_c(d, W / 2, 1838, 'Education only · Not financial advice · AI voice', f, (255, 255, 255, 120))

def intro_disclaimer(d, t):
    # Clear 'educational only' strip for the first seconds (ad reviewers see it on frame 1).
    if t >= INTRO_DISCLAIMER_S:
        return
    a = 1.0 if t < INTRO_DISCLAIMER_S - 0.3 else (INTRO_DISCLAIMER_S - t) / 0.3
    f = F('ExtraBold', 34)
    s = 'EDUCATIONAL ONLY · NOT FINANCIAL ADVICE'
    tw, th, oy = text_size(d, s, f)
    rrect(d, (W / 2 - tw / 2 - 30, 140, W / 2 + tw / 2 + 30, 204), 32, fill=(10, 12, 20, int(225 * a)), outline=GOLD + (int(255 * a),), width=3)
    d.text((W / 2 - tw / 2, 172 - oy - th / 2), s, font=f, fill=(255, 255, 255, int(255 * a)))

def captions(img, t):
    d = ImageDraw.Draw(img)
    ch = None
    for c in CHUNKS:
        if c[0]['s'] - 0.05 <= t < c[-1]['e'] + 0.12: ch = c
    if not ch: return
    f = F('Black', 82)
    words = [w['w'].upper() for w in ch]
    gap = 26
    widths = [text_size(d, w, f)[0] for w in words]
    total = sum(widths) + gap * (len(words) - 1)
    lines = [list(range(len(words)))]
    if total > W - 120 and len(words) > 1:
        lines = [list(range(0, len(words) - 1)), [len(words) - 1]]
        if len(words) == 3: lines = [[0, 1], [2]]
    y = 1450 if len(lines) == 1 else 1400
    age = t - ch[0]['s']
    pop = 0.85 + 0.15 * back(age / 0.18)
    def fsz(i):
        wd = ch[i]; active = wd['s'] <= t < wd['e'] + 0.05
        return int(82 * (1.12 * pop if active else pop)), active
    for li, ln in enumerate(lines):
        sizes = [fsz(i) for i in ln]
        ws = [text_size(d, words[i], F('Black', sz))[0] for i, (sz, _) in zip(ln, sizes)]
        lw = sum(ws) + gap * (len(ln) - 1)
        x = W / 2 - lw / 2
        for i, (sz, active), ww0 in zip(ln, sizes, ws):
            wd = ch[i]
            col = YEL if active else WHITE
            hot = any(k in wd['w'].upper() for k in ('JOBS', 'FED', 'HIKE', 'RATES', 'DOLLAR', 'INTEREST', 'STEP', 'FRIDAY', 'SUBSCRIBE', 'LIKE', 'SHARE', 'EDUCATION', 'ADVICE'))
            if hot and not active: col = (255, 230, 150)
            if any(k in wd['w'].upper() for k in ('STRONG', 'LIFT', 'MORE')): col = GRN if active else (150, 255, 190)
            if any(k in wd['w'].upper() for k in ('WEAK', 'REVERSE', 'WEIGH', 'NOBODY')): col = RED if active else (255, 160, 160)
            ff = F('Black', sz)
            ww, hh, oy = text_size(d, words[i], ff)
            yy = y + li * 105 + (82 - hh) / 2
            d.text((x + 5, yy - oy + 7), words[i], font=ff, fill=(0, 0, 0, 160))
            d.text((x, yy - oy), words[i], font=ff, fill=col + (255,), stroke_width=7, stroke_fill=(0, 0, 0, 255))
            x += ww0 + gap

def banner(d, cx, y, s, col, prog, fsz=96, tc=(0, 0, 0)):
    f = F('anton', fsz)
    w, h, oy = text_size(d, s, f)
    sc = back(prog)
    if sc <= 0.01: return
    pw = (w + 70) * sc; ph = (h + 44)
    rrect(d, (cx - pw / 2, y, cx + pw / 2, y + ph), 18, fill=col + (255,))
    if sc > 0.6:
        d.text((cx - w / 2, y + 22 - oy), s, font=f, fill=tc + (255,))

def card(d, box, title, sub, col, prog, icon=None):
    x0, y0, x1, y1 = box
    off = (1 - ease(prog)) * 700
    a = int(255 * ease(prog))
    if a <= 0: return
    bx = (x0 + off, y0, x1 + off, y1)
    rrect(d, bx, 26, fill=(14, 18, 30, int(a * 0.92)), outline=col + (a,), width=4)
    d.rectangle((bx[0], y0 + 20, bx[0] + 10, y1 - 20), fill=col + (a,))
    tx = bx[0] + 50
    if icon:
        icon(d, bx[0] + 90, (y0 + y1) / 2, col, a); tx = bx[0] + 170
    d.text((tx, y0 + 28), title, font=F('anton', 64), fill=col + (a,))
    d.text((tx, y0 + 112), sub, font=F('Bold', 34), fill=(230, 230, 240, a))

def icon_bank(d, cx, cy, col, a):
    d.polygon([(cx - 52, cy - 20), (cx, cy - 56), (cx + 52, cy - 20)], fill=col + (a,))
    for k in range(4): d.rectangle((cx - 44 + k * 26, cy - 14, cx - 32 + k * 26, cy + 30), fill=col + (a,))
    d.rectangle((cx - 56, cy + 34, cx + 56, cy + 46), fill=col + (a,))

def icon_dollar(d, cx, cy, col, a):
    d.ellipse((cx - 54, cy - 54, cx + 54, cy + 54), outline=col + (a,), width=8)
    draw_text_c(d, cx, cy - 40, '$', F('Black', 76), col + (a,))

def icon_arrow_up(d, cx, cy, col, a):
    d.polygon([(cx, cy - 56), (cx + 46, cy), (cx + 18, cy), (cx + 18, cy + 54), (cx - 18, cy + 54), (cx - 18, cy), (cx - 46, cy)], fill=col + (a,))

def icon_arrow_dn(d, cx, cy, col, a):
    d.polygon([(cx, cy + 56), (cx + 46, cy), (cx + 18, cy), (cx + 18, cy - 54), (cx - 18, cy - 54), (cx - 18, cy), (cx - 46, cy)], fill=col + (a,))

def icon_gov(d, cx, cy, col, a):
    icon_bank(d, cx, cy, col, a)

def checkrow(d, x, y, mark, text, col, prog):
    if prog <= 0: return
    a = int(255 * ease(prog)); off = (1 - ease(prog)) * -60
    rrect(d, (x + off, y, x + off + 64, y + 64), 14, fill=col + (a,))
    draw_text_c(d, x + off + 32, y + 8, mark, ImageFont.truetype(B + 'DejaVuSans-Bold.ttf', 44), (0, 0, 0, a))
    d.text((x + off + 88, y + 8), text, font=F('ExtraBold', 44), fill=(255, 255, 255, a), stroke_width=3, stroke_fill=(0, 0, 0, a))

# ---------------- frame ----------------
def frame(fi):
    t = fi / FPS
    sc = which(t); ts = t - SC[sc]; dur = SC_END[sc] - SC[sc]
    img = BG.copy().convert('RGBA')
    d0 = ImageDraw.Draw(img)
    # particles
    for k, (px, py, ps, sp) in enumerate(PART):
        yy = (py * H - t * 30 * (0.4 + sp)) % H
        r = 1 + ps * 3
        d0.ellipse((px * W - r, yy - r, px * W + r, yy + r), fill=GOLD + (int(40 + 60 * ps),))
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    shake = (0, 0); zoom = 1.0
    d = ImageDraw.Draw(lay)

    def step_tag(n, prog):
        banner(d, W / 2, 200, f'STEP {n}', GOLD, prog, fsz=84)

    def arrow_down(cx, y0, y1, col, prog):
        if prog <= 0: return
        yy = y0 + (y1 - y0) * ease(prog)
        d.line([(cx, y0), (cx, yy)], fill=col + (255,), width=12)
        if prog > 0.6:
            d.polygon([(cx - 34, yy - 26), (cx + 34, yy - 26), (cx, yy + 16)], fill=col + (255,))

    if sc == 'hook':
        i0 = I0; i1 = NC + 2
        pmin, pmax = view_range(i0, NC, 0.12)
        n_vis = lerp(I0 + 2, NC, ease((ts - 0.1) / 1.6))
        X, Y = draw_chart(lay, n_vis, i0, i1, pmin, pmax, box=HB, glow_last=False)
        d = ImageDraw.Draw(lay)
        a1 = ease(ts / 0.25)
        draw_text_c(d, W / 2, 940, 'GOLD FUTURES · DAILY', F('Black', 46), GOLD + (int(255 * a1),), stroke=4)
        if t < HOOK2:
            f = F('anton', int(120 * (1.4 - 0.4 * a1)))
            draw_text_c(d, W / 2, 1030, 'SWINGING AGAIN', f, (255, 255, 255, int(255 * a1)), stroke=8)
        else:
            k = t - HOOK2
            sc2 = 1.6 - 0.6 * ease(k / 0.18)
            draw_text_c(d, W / 2, 1010, 'WHAT ARE TRADERS WATCHING?', F('Black', 50), (255, 255, 255, 255), stroke=4)
            banner(d, W / 2, 1090, 'JOBS DATA', YEL, min(1, k / 0.15), fsz=int(130 * sc2))
            if k < 0.3: shake = (int(14 * math.sin(k * 80) * (0.3 - k) / 0.3), 0)
        if n_vis >= NC - 0.5:
            cx, cy = X(TODAY), (Y(Hh[TODAY]) + Y(L[TODAY])) / 2
            rr = 62 + 6 * math.sin(t * 8)
            d.ellipse((cx - rr * 0.7, cy - rr * 1.3, cx + rr * 0.7, cy + rr * 1.3), outline=YEL + (255,), width=6)
            d.text((cx - 150, Y(L[TODAY]) + 70), 'TODAY', font=F('ExtraBold', 32), fill=YEL + (255,))
        if t < 0.5: shake = (int(14 * math.sin(t * 80) * (0.5 - t) / 0.5), 0)
    elif sc == 'ask':
        pmin, pmax = view_range(0, NC, 0.08)
        draw_chart(lay, NC, 0, NC + 2, pmin, pmax, dim=True, glow_last=False)
        d = ImageDraw.Draw(lay)
        a = back(ts / 0.35)
        draw_text_c(d, W / 2, 300, 'WHY DOES', F('anton', 110), (255, 255, 255, int(255 * min(1, a))), stroke=7)
        banner(d, W / 2, 440, 'JOBS DATA', YEL, ts / 0.3, fsz=120)
        draw_text_c(d, W / 2, 640, 'MOVE GOLD?', F('anton', 130), GOLD + (int(255 * min(1, a)),), stroke=8)
        for k, (num, lab) in enumerate([('1', 'ECONOMY'), ('2', 'RATES'), ('3', 'DOLLAR')]):
            pa = back((ts - 0.5 - k * 0.6) / 0.3)
            if pa <= 0.02: continue
            cx = 200 + k * 340; cy = 1000
            w2, h2 = 150 * pa, 120 * pa
            rrect(d, (cx - w2, cy - h2, cx + w2, cy + h2), 26, fill=(14, 18, 30, 240), outline=GOLD + (255,), width=5)
            if pa > 0.6:
                draw_text_c(d, cx, cy - 100, num, F('anton', 110), GOLD + (255,))
                draw_text_c(d, cx, cy + 50, lab, F('Black', 46), (255, 255, 255, 255))
            if k < 2 and pa > 0.8:
                draw_text_c(d, cx + 170, cy - 30, '›', F('Black', 70), GOLD + (255,))
    elif sc == 'step1':
        step_tag(1, ts / 0.3)
        card(d, (70, 420, 1010, 620), 'STRONG JOBS DATA', 'More hiring · solid wages', GRN, (ts - 0.3) / 0.4, icon_arrow_up)
        card(d, (70, 660, 1010, 860), 'STRONG ECONOMY', 'Spending holds up', GRN, (ts - 1.3) / 0.4, icon_gov)
        t4 = M[3]['start'] - SC['step1']
        arrow_down(W / 2, 880, 960, GOLD, (ts - t4) / 0.3)
        card(d, (70, 980, 1010, 1180), 'FED: RATES STAY HIGH', 'Room to hold... or hike again', RED, (ts - t4 - 0.3) / 0.4, icon_bank)
    elif sc == 'step2':
        step_tag(2, ts / 0.3)
        draw_text_c(d, W / 2, 360, 'HIGHER RATES', F('anton', 96), (255, 255, 255, 255), stroke=6)
        t6 = M[5]['start'] - SC['step2']
        for k, (title, sub, col) in enumerate([('CASH & BONDS', 'PAY INTEREST', GRN), ('GOLD', 'PAYS ZERO', RED)]):
            pa = ease((ts - 0.4 - k * 0.5) / 0.35)
            if pa <= 0: continue
            x0 = 80 + k * 470; y0 = 520; x1 = x0 + 450; y1 = 1150
            hi = k == 1 and ts > t6
            oy = (1 - pa) * 80
            rrect(d, (x0, y0 + oy, x1, y1 + oy), 24, fill=(14, 18, 30, int(235 * pa)), outline=(YEL if hi else col) + (int(255 * pa),), width=8 if hi else 5)
            draw_text_c(d, (x0 + x1) / 2, y0 + 40 + oy, title, F('anton', 64), col + (255,))
            base = y1 - 160 + oy
            if k == 0:
                gr = ease((ts - 0.8) / 1.2)
                for j in range(4):
                    hgt = (70 + j * 60) * gr
                    bx = x0 + 70 + j * 85
                    d.rectangle((bx, base - hgt, bx + 55, base), fill=GRN + (255,))
            else:
                cx = (x0 + x1) / 2; cy = base - 90
                w_, h_ = 260, 110
                d.polygon([(cx - w_ * 0.35, cy - h_ / 2), (cx + w_ * 0.35, cy - h_ / 2), (cx + w_ / 2, cy + h_ / 2), (cx - w_ / 2, cy + h_ / 2)], fill=(232, 176, 40, 255))
                d.polygon([(cx - w_ * 0.35, cy - h_ / 2), (cx + w_ * 0.35, cy - h_ / 2), (cx + w_ * 0.3, cy - h_ / 2 + 16), (cx - w_ * 0.3, cy - h_ / 2 + 16)], fill=(255, 226, 120, 255))
            rrect(d, (x0 + 50, y1 - 120 + oy, x1 - 50, y1 - 40 + oy), 16, fill=col + (255,))
            draw_text_c(d, (x0 + x1) / 2, y1 - 106 + oy, sub, F('Black', 42), (0, 0, 0, 255) if k == 0 else (255, 255, 255, 255))
        if ts > t6 + 0.9:
            banner(d, W / 2, 1210, 'THE OPPORTUNITY COST', YEL, (ts - t6 - 0.9) / 0.3, fsz=70)
    elif sc == 'step3':
        step_tag(3, ts / 0.3)
        card(d, (70, 420, 1010, 620), 'DOLLAR STRONGER', 'Higher rates attract cash', GRN, (ts - 0.3) / 0.4, icon_dollar)
        t8 = M[7]['start'] - SC['step3']
        if ts > t8:
            k = ts - t8
            a = ease(k / 0.3)
            draw_text_c(d, W / 2, 690, 'GOLD IS PRICED IN DOLLARS', F('Black', 50), (255, 255, 255, int(255 * a)), stroke=4)
            ang = math.radians(13 * ease((k - 0.6) / 0.8))
            cx, cy = W / 2, 1010
            d.polygon([(cx, cy), (cx - 60, cy + 150), (cx + 60, cy + 150)], fill=(120, 130, 150, int(255 * a)))
            L2 = 420
            ex, ey = L2 * math.cos(ang), L2 * math.sin(ang)
            d.line([(cx - ex, cy - ey), (cx + ex, cy + ey)], fill=(220, 220, 230, int(255 * a)), width=16)
            for sgn, lab, col in ((-1, '$', GRN), (1, 'GOLD', GOLD)):
                px, py = cx + sgn * ex, cy + sgn * ey - 80
                rrect(d, (px - 110, py - 70, px + 110, py + 70), 22, fill=col + (int(255 * a),))
                draw_text_c(d, px, py - 50, lab, F('anton', 80 if lab == '$' else 64), (0, 0, 0, int(255 * a)))
            if k > 1.4:
                draw_text_c(d, W / 2, 1220, 'STRONGER DOLLAR = PRESSURE ON GOLD', F('Black', 44), RED + (int(255 * ease((k - 1.4) / 0.3)),), stroke=4)
    elif sc == 'reverse':
        banner(d, W / 2, 200, 'THE SAME CHAIN IN REVERSE', GOLD, ts / 0.3, fsz=64)
        rows = [('▼', 'WEAK JOBS DATA', RED), ('▼', 'RATE-HIKE BETS CAN COOL', RED), ('▼', 'DOLLAR CAN EASE', RED), ('▲', 'LESS PRESSURE ON GOLD', GRN)]
        for k, (mk, txt, col) in enumerate(rows):
            checkrow(d, 110, 470 + k * 170, mk, txt, col, (ts - 0.35 - k * 0.4) / 0.3)
            if k < 3 and ts - 0.35 - k * 0.4 > 0.3:
                d.line([(142, 540 + k * 170), (142, 630 + k * 170)], fill=(255, 255, 255, 90), width=4)
    elif sc == 'calendar':
        a = ease(ts / 0.3)
        draw_text_c(d, W / 2, 300, 'KEY DATES', F('anton', 150), GOLD + (int(255 * a),), stroke=8)
        for k, (day, num, mon, what, col) in enumerate([('FRI', '4', 'DEC', 'US JOBS REPORT', YEL), ('WED', '9', 'DEC', 'FED DECISION', RED)]):
            pa = back((ts - 0.4 - k * 0.7) / 0.35)
            if pa <= 0.02: continue
            x0 = 90 + k * 470; y0 = 560; x1 = x0 + 430; y1 = 1080
            cx = (x0 + x1) / 2
            s = pa
            bx = (cx - (x1 - x0) / 2 * s, y0, cx + (x1 - x0) / 2 * s, y0 + (y1 - y0) * s)
            rrect(d, bx, 26, fill=(245, 245, 250, 255))
            d.rounded_rectangle((bx[0], bx[1], bx[2], bx[1] + 110 * s), 26, fill=col + (255,))
            if pa > 0.7:
                draw_text_c(d, cx, y0 + 22, day + ' · ' + mon, F('anton', 62), (0, 0, 0, 255) if col == YEL else (255, 255, 255, 255))
                draw_text_c(d, cx, y0 + 140, num, F('anton', 230), (20, 20, 30, 255))
                draw_text_c(d, cx, y0 + 420, what, F('Black', 40), (20, 20, 30, 255))
    elif sc == 'either':
        i0 = 10; i1 = NC + 8
        cp = Cl[-1]
        pmin, pmax = min(L[i0:].min(), cp - 230) - 30, max(Hh[i0:].max(), cp + 230) + 30
        prog = ease((ts - 0.3) / 1.4)
        up = [(TODAY, cp), (TODAY + 1.5, cp + 40), (TODAY + 3, cp + 20), (TODAY + 4.5, cp + 120), (TODAY + 6, cp + 200)]
        dn = [(TODAY, cp), (TODAY + 1.5, cp - 30), (TODAY + 3, cp - 10), (TODAY + 4.5, cp - 120), (TODAY + 6, cp - 200)]
        draw_chart(lay, NC, i0, i1, pmin, pmax, proj=(up, GRN, prog), glow_last=False)
        draw_chart(lay, 0, i0, i1, pmin, pmax, proj=(dn, RED, prog), glow_last=False)
        d = ImageDraw.Draw(lay)
        banner(d, W / 2, 200, 'NOBODY KNOWS IN ADVANCE', YEL, ts / 0.3, fsz=72)
        if ts > 1.0:
            draw_text_c(d, W / 2, 1170, 'MARKETS CAN MOVE EITHER WAY', F('Black', 52), (255, 255, 255, int(255 * ease((ts - 1.0) / 0.3))), stroke=4)
        draw_text_c(d, W / 2, 1250, 'ILLUSTRATION ONLY · NOT A FORECAST', F('Bold', 32), (255, 255, 255, 170))
    elif sc == 'cta':
        a = back(ts / 0.35)
        tsub = M[11]['start'] - SC['cta'] + 0.6; tcom = M[12]['start'] - SC['cta']; tdis = M[13]['start'] - SC['cta'] - 0.1
        if ts < tdis:
            draw_text_c(d, W / 2, 300, 'GOLD EXPLAINED', F('Black', 50), GOLD + (255,), stroke=4)
            draw_text_c(d, W / 2, 380, 'WHAT MATTERS MORE?', F('anton', 100), (255, 255, 255, 255), stroke=8)
            for k, (s_, col) in enumerate([('RATES', YEL), ('DOLLAR', GRN)]):
                cx = W / 4 + k * W / 2
                pulse = 1 + 0.05 * math.sin(ts * 9 + k * 3)
                w2 = 225 * a * pulse; h2 = 105 * a * pulse
                if w2 > 5:
                    rrect(d, (cx - w2, 650 - h2, cx + w2, 650 + h2), 30, fill=col + (255,))
                    if a > 0.6: draw_text_c(d, cx, 650 - 50, s_, F('anton', 88), (0, 0, 0, 255))
            if ts > tsub:
                b = ease((ts - tsub) / 0.3)
                rrect(d, (W / 2 - 120, 820, W / 2 + 300, 910), 45, fill=(230, 30, 40, int(255 * b)))
                draw_text_c(d, W / 2 + 90, 840, 'SUBSCRIBE', F('Black', 52), (255, 255, 255, int(255 * b)))
                bs = 0.6 + 0.4 * back(min(1, (ts - tsub) / 0.35))
                bb = BADGE_BIG.resize((int(BADGE_BIG.width * bs), int(BADGE_BIG.height * bs)), Image.LANCZOS)
                lay.alpha_composite(bb, (int(W / 2 - 230 - bb.width / 2), int(865 - bb.height / 2)))
                d = ImageDraw.Draw(lay)
                lb = ease((ts - tsub - 0.6) / 0.3)
                if lb > 0:
                    rrect(d, (W / 2 - 330, 950, W / 2 - 20, 1030), 40, fill=(255, 255, 255, int(235 * lb)))
                    draw_text_c(d, W / 2 - 175, 966, 'LIKE  ♥', ImageFont.truetype(B + 'DejaVuSans-Bold.ttf', 46), (220, 30, 40, int(255 * lb)))
                sb = ease((ts - tsub - 1.4) / 0.3)
                if sb > 0:
                    rrect(d, (W / 2 + 20, 950, W / 2 + 330, 1030), 40, fill=(255, 255, 255, int(235 * sb)))
                    draw_text_c(d, W / 2 + 175, 966, 'SHARE  ➦', ImageFont.truetype(B + 'DejaVuSans-Bold.ttf', 46), (20, 20, 30, int(255 * sb)))
            if ts > tcom:
                b = ease((ts - tcom) / 0.3)
                draw_text_c(d, W / 2, 1090, 'COMMENT ONE WORD', F('Black', 60), GOLD + (int(255 * b),), stroke=4)
                draw_text_c(d, W / 2, 1170, 'AGREE? OR A DIFFERENT VIEW?', F('Black', 44), (255, 255, 255, int(255 * b)), stroke=3)
                n = int(max(0, ts - tcom - 0.5) * 8)
                txt = 'DOLLAR' if int(ts * 0.6) % 2 else 'RATES'
                rrect(d, (W / 2 - 260, 1240, W / 2 + 260, 1320), 30, fill=(255, 255, 255, int(230 * b)))
                d.text((W / 2 - 230, 1256), (txt[:min(len(txt), n)] + ('|' if int(ts * 3) % 2 else '')), font=F('Black', 44), fill=(20, 20, 30, int(255 * b)))
        else:
            # disclaimer card (Boss: always end with this)
            b = back((ts - tdis) / 0.35)
            rrect(d, (W / 2 - 470 * b, 420, W / 2 + 470 * b, 1180), 34, fill=(14, 18, 30, 245), outline=GOLD + (255,), width=6)
            if b > 0.7:
                d.ellipse((W / 2 - 55, 470, W / 2 + 55, 580), outline=GOLD + (255,), width=9)
                draw_text_c(d, W / 2, 487, 'i', F('Black', 76), GOLD + (255,))
                draw_text_c(d, W / 2, 640, 'EDUCATIONAL VIDEO', F('anton', 100), (255, 255, 255, 255), stroke=4)
                draw_text_c(d, W / 2, 780, 'NOT FINANCIAL ADVICE', F('anton', 100), YEL + (255,), stroke=4)
                draw_text_c(d, W / 2, 940, 'Not a buy or sell signal · No guaranteed results', F('Bold', 34), (230, 230, 240, 255))
                draw_text_c(d, W / 2, 1000, 'Trading involves risk · Do your own research', F('Bold', 34), (230, 230, 240, 255))
                draw_text_c(d, W / 2, 1080, 'Subscribe · Like · Comment · Share', F('ExtraBold', 40), GOLD + (255,))
    if zoom != 1.0:
        lay = scaled_layer(lay, zoom, W / 2, 760)
    # scene transition: punch-in + flash
    tin = t - SC[sc]
    if sc != 'hook' and tin < 0.22:
        k = tin / 0.22
        lay = scaled_layer(lay, 1.12 - 0.12 * ease(k), W / 2, 760)
    if shake != (0, 0):
        lay = lay.transform(lay.size, Image.AFFINE, (1, 0, -shake[0], 0, 1, -shake[1]))
    img.alpha_composite(lay)
    d2 = ImageDraw.Draw(img)
    header(d2, t)
    img.alpha_composite(BADGE, (40 - BPAD, 44 - BPAD))
    # shine sweep across the badge every 6 s
    ph = (t % 6.0) / 0.6
    if ph < 1:
        sh = Image.new('RGBA', (84, 84), (0, 0, 0, 0)); sd = ImageDraw.Draw(sh)
        x = -40 + ph * 160
        sd.polygon([(x, 0), (x + 22, 0), (x - 18, 84), (x - 40, 84)], fill=(255, 255, 255, 90))
        m = Image.new('L', (84, 84), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, 83, 83), 22, fill=255)
        sh.putalpha(Image.fromarray(np.minimum(np.array(sh.getchannel('A')), np.array(m))))
        img.alpha_composite(sh, (40, 44))
    footer(d2)
    intro_disclaimer(d2, t)
    captions(img, t)
    if sc != 'hook' and tin < 0.12:
        fl = Image.new('RGBA', (W, H), (255, 255, 255, int(140 * (1 - tin / 0.12))))
        img.alpha_composite(fl)
    if t < 0.1:
        fl = Image.new('RGBA', (W, H), (255, 255, 255, int(200 * (1 - t / 0.1)))); img.alpha_composite(fl)
    return img.convert('RGB')

def render_range(args):
    a, b = args
    out = []
    for fi in range(a, b):
        frame(fi).save(f'{B}frames/f{fi:05d}.jpg', quality=92)
    return b - a

if __name__ == '__main__':
    os.makedirs(B + 'frames', exist_ok=True)
    if len(sys.argv) > 1 and sys.argv[1] == 'test':
        for tt in map(float, sys.argv[2:]):
            frame(int(tt * FPS)).save(f'{B}test_{tt:05.2f}.jpg', quality=85)
        print('scenes', {k: round(v, 2) for k, v in SC.items()}, 'T_END', T_END)
        sys.exit()
    step = 30
    jobs = [(i, min(NF, i + step)) for i in range(0, NF, step)]
    with Pool(os.cpu_count()) as p:
        n = sum(p.map(render_range, jobs))
    print('frames', n, 'T_END', T_END)
