import os
"""python3 build_from_user_voice.py <dir with clean-01..14.wav + timings.json>"""
import sys, json, numpy as np, soundfile as sf
B=os.environ.get('SM_BUILD', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'build')) + os.sep; D=sys.argv[1].rstrip('/')+'/'
caps=["Gold SWUNG again today... and traders keep pointing at one thing: JOBS!","So why does a JOBS report move gold? Let's break it down.",
"STEP one: STRONG jobs data means a STRONG economy.","That gives the FED room to keep RATES high... or HIKE again.",
"STEP two: higher RATES make cash and bonds pay MORE.","Gold pays NO interest... so holding it costs MORE.",
"STEP three: higher RATES often LIFT the DOLLAR.","Gold is priced in DOLLARS... so a STRONGER dollar can WEIGH on it.",
"WEAK jobs data? The chain can run in REVERSE.","JOBS report: this FRIDAY. FED decision: December 9th.",
"NOBODY knows the numbers in advance... markets can move either way.","Hit SUBSCRIBE and LIKE, and SHARE this with a friend who follows gold!",
"Comment one word: RATES or DOLLAR. Agree, or see it differently? Tell me why!",
"This video is for EDUCATION only. It is NOT financial ADVICE."]
scenes=['hook','ask','step1','step1','step2','step2','step3','step3','reverse','calendar','either','cta','cta','cta']
gap={"hook":0.12,"ask":0.2,"step1":0.18,"step2":0.18,"step3":0.18,"reverse":0.22,"calendar":0.22,"either":0.22,"cta":0.3}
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
