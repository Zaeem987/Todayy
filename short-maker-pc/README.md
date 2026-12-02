# short-maker-pc
Builds the GoldIQAI gold Short locally from approved voice clips (clean-01..14.wav + timings.json).
```
python -m venv venv && venv\Scripts\pip install pillow numpy scipy soundfile imageio-ffmpeg
venv\Scripts\python run_all.py <assets dir> <output dir> [tempo|auto]
```
No voice files are stored in this repo.

## Ad-safe rules (Google Ads, since 2 Dec 2026)
The promos for the 26, 27 and 30 Nov Shorts were disapproved for "Misleading content > Unreliable claims".
`run_all.py` now runs `adsafe.py` first and stops the build if any on-screen text, thumbnail text or voice line breaks these rules
(use `--allow-unsafe` only for an organic video that will never be promoted):
- No % moves, no "XAUUSD" ticker (header uses `DATE_TAG = 'GOLD · <date>'`).
- No outcome or hype words: confirmed, paying off, played out, crash, ripped, guaranteed, profit, will hit.
- No trade instructions: buy/sell, entry, target, stop-loss, "wait for the close then retest". Explain what analysts watch instead.
- Disclaimer strip "EDUCATIONAL ONLY · NOT FINANCIAL ADVICE" on screen for the first 3 s (`intro_disclaimer`), plus the end card.
- Titles: "<Concept> Explained" style, first description line "Educational only. Not financial advice."
