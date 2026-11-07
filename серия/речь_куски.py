# Куски речи по уровню звука: где можно резать в тишине. Запускать из заготовки/:
# ~/Монтаж/tools/video-use/.venv/bin/python речь_куски.py <кусок.mp4> <секунда записи, с которой начат кусок> [от] [до]
# Печатает куски речи во времени записи (м:сс), длину, уровень левого (он) и правого (она) каналов.
import subprocess,numpy as np,json,sys
sr=16000
f=sys.argv[1];st=float(sys.argv[2])
def rec(s):
    if ':' in s:
        m,x=s.split(':');return int(m)*60+float(x)
    return float(s)
lo=rec(sys.argv[3]) if len(sys.argv)>3 else None; hi=rec(sys.argv[4]) if len(sys.argv)>4 else None
a=np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',f,'-af','pan=mono|c0=c0','-ar',str(sr),'-f','s16le','-'],capture_output=True).stdout,np.int16).astype(float)/32768
b=np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',f,'-af','pan=mono|c0=c1','-ar',str(sr),'-f','s16le','-'],capture_output=True).stdout,np.int16).astype(float)/32768
hop=int(sr*.01);n=len(a)//hop
db=20*np.log10(np.array([np.sqrt((a[i*hop:(i+1)*hop]**2).mean()+1e-12) for i in range(n)]))
dr=20*np.log10(np.array([np.sqrt((b[i*hop:(i+1)*hop]**2).mean()+1e-12) for i in range(n)]))
db=np.convolve(db,np.ones(3)/3,'same');dr=np.convolve(dr,np.ones(3)/3,'same')
floor=float(np.percentile(db,10));th=floor+9
floorR=float(np.percentile(dr,10));thR=floorR+9
print('левый: фон',round(floor,1),'порог',round(th,1),'пики',round(float(np.percentile(db,98)),1),'| правый: фон',round(floorR,1),'пики',round(float(np.percentile(dr,98)),1))
on=(db>th)|(dr>thR);segs=[];s=None
for i,v in enumerate(on):
    if v and s is None:s=i
    if not v and s is not None:segs.append((s/100,i/100));s=None
if s is not None:segs.append((s/100,n/100))
m=[]
for x,y in segs:
    if m and x-m[-1][1]<.10:m[-1]=(m[-1][0],y)
    else:m.append((x,y))
fmt=lambda t:f"{int(t//60)}:{t%60:05.2f}"
prev=None
for x,y in m:
    if y-x>=.05:
        X=x+st;Y=y+st
        if lo is not None and Y<lo: continue
        if hi is not None and X>hi: break
        i0,i1=int(x*100),int(y*100)
        gap=f"  пауза {X-prev:.2f}" if prev is not None else ''
        who='ОНА' if dr[i0:i1].mean()>db[i0:i1].mean()+3 else '   '
        print(f'{fmt(X)}-{fmt(Y)} {y-x:5.2f}с  Л {db[i0:i1].mean():6.1f}  П {dr[i0:i1].mean():6.1f} {who}{gap}')
        prev=Y
json.dump([[round(x+st,3),round(y+st,3)] for x,y in m],open('речь_куски.json','w'))
