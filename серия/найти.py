# найти.py "фраза" [ещё фразы…] — время фразы в готовом куске по заготовки/clip_слова.json (нестрогое совпадение).
# Запускать из заготовки/. Печатает начало первого слова, конец последнего и слова, как их услышал GigaAM.
import json,sys,re,difflib
d=json.load(open('clip_слова.json'))
W=[w for w in d['words'] if w['type']=='word']
norm=lambda s:re.sub(r'[^а-яёa-z0-9]','',s.lower())
def sim(a,b):
    a,b=norm(a),norm(b)
    if not a or not b: return 0
    if a==b or a.startswith(b) or b.startswith(a): return 1
    return difflib.SequenceMatcher(None,a,b).ratio()
pos=0
def find(phrase,start):
    toks=phrase.split()
    best=None
    for i in range(start,len(W)):
        j=i;k=0;hits=[]
        while k<len(toks) and j<len(W) and j<i+len(toks)*2:
            if sim(W[j]['text'],toks[k])>=0.6: hits.append(j);k+=1
            j+=1
        if k==len(toks):
            return hits
    return None
for ph in sys.argv[1:]:
    h=find(ph,pos)
    if h is None: print(f'НЕ НАЙДЕНО: {ph}');continue
    pos=h[-1]+1
    print(f"{W[h[0]]['start']:7.3f} {W[h[-1]]['end']:7.3f}  {ph}   ← {' '.join(W[i]['text'] for i in range(h[0],h[-1]+1))}")
