"""Google Ads safety check for GoldIQAI Shorts (added 2 Dec 2026).

Our promo campaigns for the 26, 27 and 30 Nov Shorts were disapproved under
"Misleading content > Unreliable claims". Reviewers judge the video frames,
the cover and the title, so every on-screen string, every voice line and the
title/description must pass this check before a build.

usage: python adsafe.py [extra text files...]
Exit code 1 if anything risky is found. run_all.py calls it before rendering.
"""
import os, re, sys, glob

HERE = os.path.dirname(os.path.abspath(__file__))

# Shown on screen in the first 3 s and on the end card.
DISCLAIMER = 'EDUCATIONAL ONLY · NOT FINANCIAL ADVICE'

# Patterns that read as a promised outcome, a trading signal or hype.
BANNED = [
    (r'\d+(?:\.\d+)?\s*%', 'percent move (show concepts, not % gains/losses)'),
    (r'\bpercent\b', 'percent move in the voice'),
    (r'\bXAU\s*/?\s*USD\b', 'forex ticker (reads as a trading signal)'),
    (r'\bconfirm(?:ed|s)?\b', 'outcome claim'),
    (r'\bpa(?:ying|id) off\b', 'profit claim'),
    (r'\bplayed out\b', 'past-call bragging'),
    (r'\bcrash(?:ed|es|ing)?\b', 'hype word'),
    (r'\bripp(?:ed|ing)\b', 'hype word'),
    (r'\bskyrocket|\bexplod|\bmoon\b', 'hype word'),
    (r'\bguarantee', 'guarantee'),
    (r'\bprofit|\bget rich|\beasy money|\bmake money', 'profit promise'),
    (r'\bbuy\b|\bsell\b|\bgo long\b|\bgo short\b', 'buy/sell call'),
    (r'\bentry\b|\bentries\b|\btarget(?:s)?\b|\bstop[- ]loss\b|\btake[- ]profit\b', 'trade instruction'),
    (r'\bwait for (?:a |the )?(?:completed |candle )?close\b|\bretest\b', 'entry rule (explain what analysts watch instead)'),
    (r'\bwill (?:hit|reach|go to|rise|fall|drop)\b', 'price prediction'),
    (r'\bsignals?\b', 'trading signal'),
    (r'\bquick gains?\b|\bdouble your\b|\brisk[- ]free\b', 'unlikely outcome'),
]
# A claim directly negated ("not a buy or sell signal", "no guaranteed results")
# is a disclaimer. Only words just before the match count, so a disclaimer
# elsewhere on the same line does not hide a real claim.
NEGATION = re.compile(r"\b(?:not|no|never|isn'?t|doesn'?t|nobody|without)\b[\w\s,'-]{0,30}$", re.I)


def strings_in_py(path):
    src = open(path, encoding='utf-8').read()
    out = []
    for n, line in enumerate(src.splitlines(), 1):
        if line.lstrip().startswith('#'):
            continue
        for m in re.finditer(r"'([^'\n]{3,})'|\"([^\"\n]{3,})\"", line):
            s = m.group(1) or m.group(2)
            if re.search(r'[A-Za-z]{3,}', s) and (' ' in s or s.isupper()):
                out.append((n, s))
    return out


def lines_in_txt(path):
    return [(n, l.strip()) for n, l in enumerate(open(path, encoding='utf-8'), 1) if l.strip()]


def check(items, label):
    bad = []
    for n, s in items:
        for pat, why in BANNED:
            hit = next((m for m in re.finditer(pat, s, re.I) if not NEGATION.search(s[:m.start()])), None)
            if hit:
                bad.append(f'{label}:{n}: "{s}" -> {why}')
                break
    return bad


def required(voice_path):
    """Structure Boss asked for: disclaimer in the first 3 s and at the end, full CTA."""
    bad = []
    r = open(os.path.join(HERE, 'render.py'), encoding='utf-8').read()
    m = re.search(r'INTRO_DISCLAIMER_S\s*=\s*([\d.]+)', r)
    if not m or float(m.group(1)) < 3.0 or 'intro_disclaimer(d2, t)' not in r:
        bad.append('render.py: on-screen disclaimer for the first 3 s is missing')
    if 'NOT FINANCIAL ADVICE' not in r:
        bad.append('render.py: end disclaimer card is missing')
    if re.search(r"DATE_TAG\s*=\s*'[^']*XAU", r, re.I):
        bad.append('render.py: ticker in DATE_TAG')
    if voice_path:
        lines = [l.strip().lower() for l in open(voice_path, encoding='utf-8') if l.strip()]
        if not lines or 'not financial advice' not in lines[-1]:
            bad.append(f'{os.path.basename(voice_path)}: last spoken line must say it is not financial advice')
        allv = ' '.join(lines)
        for w in ('subscribe', 'like', 'comment', 'share'):
            if w not in allv:
                bad.append(f'{os.path.basename(voice_path)}: ending must ask viewers to {w}')
    return bad


def main(extra):
    bad = []
    for f in ('render.py', 'thumb.py'):
        p = os.path.join(HERE, f)
        if os.path.exists(p):
            bad += check(strings_in_py(p), f)
    # on-screen captions
    p = os.path.join(HERE, 'build_from_user_voice.py')
    if os.path.exists(p):
        src = open(p, encoding='utf-8').read()
        m = re.search(r'caps=\[(.*?)\]\s*\n', src, re.S)
        if m:
            caps = re.findall(r'"([^"]+)"', m.group(1))
            bad += check(list(enumerate(caps, 1)), 'captions')
    voices = sorted(glob.glob(os.path.join(HERE, 'voice_lines_*.txt')))
    if voices:
        bad += check(lines_in_txt(voices[-1]), os.path.basename(voices[-1]))
    # title / description / tags / pinned comment for the upload
    metas = sorted(glob.glob(os.path.join(HERE, 'meta_*.txt')))
    if metas:
        bad += check(lines_in_txt(metas[-1]), os.path.basename(metas[-1]))
        first = next((l for _, l in lines_in_txt(metas[-1]) if l.lower().startswith('description:')), '')
        if 'not financial advice' not in first.lower():
            bad.append(f'{os.path.basename(metas[-1])}: description must start with "Educational only. Not financial advice."')
    bad += required(voices[-1] if voices else None)
    for p in extra:
        bad += check(lines_in_txt(p), os.path.basename(p))
    if bad:
        print('AD-SAFETY CHECK FAILED (Google Ads "Unreliable claims" risk):')
        print('\n'.join('  ' + b for b in bad))
        print('Fix the wording, or run with --allow-unsafe for an organic-only video that will never be promoted.')
        return 1
    print('ad-safety check passed')
    return 0


if __name__ == '__main__':
    sys.exit(main([a for a in sys.argv[1:] if not a.startswith('--')]))
