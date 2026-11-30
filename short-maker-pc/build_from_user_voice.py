import os
"""python3 build_from_user_voice.py <dir with clean-01..14.wav + timings.json>"""
import sys, json, numpy as np, soundfile as sf
B=os.environ.get('SM_BUILD', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'build')) + os.sep; D=sys.argv[1].rstrip('/')+'/'
caps=["Gold just JUMPED over 4% in one week!","It even POPPED higher this morning... then FADED.",
"But zoom out. November is still DOWN over 5%.","That would be the THIRD RED month in a row!",
"So is this a real REVERSAL... or just a BOUNCE in a downtrend?","Gold is still about 19% below its September HIGH.",
"And the FED is still expected to HIKE on December 9th.","This FRIDAY, the JOBS report could decide the next move.",
"Our RULE has not changed: a bounce is NOT confirmation!","BULL test: a close above 3,742. BEAR test: losing 3,567.",
"Wait for the 15-minute close... then the retest.","Hit SUBSCRIBE and LIKE, and SHARE this with a friend who watches gold!",
"Now comment one word: REVERSAL or BOUNCE. Agree with me, or see it differently? Tell me why!",
"This video is for EDUCATION only. It is NOT financial ADVICE."]
scenes=['hook','hook','low','low','ask','why','why','holiday','notconf','levels','rule','cta','cta','cta']
gap={"hook":0.12,"low":0.18,"ask":0.22,"why":0.2,"notconf":0.22,"holiday":0.22,"levels":0.22,"rule":0.25,"cta":0.3}
T=json.load(open(D+'timings.json'))
T=T if isinstance(T,list) else T.get('clips',T)
sr0=None; out=[]; t=0.25; meta=[]; words=[]
for i in range(14):
    a,sr=sf.read(D+f'clean-{i+1:02d}.wav')
    if a.ndim>1: a=a.mean(1)
    if sr0 is None: sr0=sr; out.append(np.zeros(int(0.25*sr)))
    d=len(a)/sr
    meta.append(dict(scene=scenes[i],text=caps[i],start=round(t,3),end=round(t+d,3)))
    ww=T[i].get('words',[]) if i<len(T) else []
    toks=caps[i].split()
    if ww:
        M=len(ww)
        for k,tk in enumerate(toks):
            j0=min(M-1,int(k*M/len(toks))); j1=min(M-1,max(j0,int((k+1)*M/len(toks))-1))
            words.append(dict(w=tk,s=t+float(ww[j0]['start']),e=t+float(ww[j1]['end']),scene=scenes[i],sent=t))
    out.append(a); g=gap[scenes[i]]; out.append(np.zeros(int(g*sr))); t+=d+g
v=np.concatenate(out); v=v/np.abs(v).max()*0.89
sf.write(B+'voice.wav',v,sr0); json.dump(meta,open(B+'voice.json','w'),indent=1)
json.dump(words,open(B+'words.json','w'),indent=1)
print('total',round(t,2),'words',len(words))
