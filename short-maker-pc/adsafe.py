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
]
# A line that negates the claim is a disclaimer, not a claim.
NEGATION = re.compile(r"\b(?:not|no|never|isn'?t|doesn'?t|nobody|without)\b", re.I)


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
        if NEGATION.search(s):
            continue
        for pat, why in BANNED:
            if re.search(pat, s, re.I):
                bad.append(f'{label}:{n}: "{s}" -> {why}')
                break
    return bad


def main(extra):
    bad = []
    for f in ('render.py', 'thumb.py'):
        p = os.path.join(HERE, f)
        if os.path.exists(p):
            bad += check(strings_in_py(p), f)
    voices = sorted(glob.glob(os.path.join(HERE, 'voice_lines_*.txt')))
    if voices:
        bad += check(lines_in_txt(voices[-1]), os.path.basename(voices[-1]))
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
