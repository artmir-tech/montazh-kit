# Склейка речи ролика серии и звук. Запускать из папки заготовки/: python3 склейка_и_звук.py
# План лежит рядом в план_речи.json (его пишет чат). Нужен только ffmpeg.
# Что умеет: режим звука на кусок («L» монолог, левый канал; «LR» разговор, сумма каналов,
# правый канал (собеседник) с множителем her; это под запись двумя петличками в двух каналах — см. CLAUDE.md),
# запикивание мата тоном 1000 Гц −20 dBFS с краями 10 мс (речь под тоном вырезана),
# (sine в ffmpeg сам даёт пик −18 dBFS, поэтому до −20 убавляем на 2 дБ; поправлено в финале Т5, 5 ноября: было −20 дБ и выходило −38),
# придержка последнего кадра, усиление до −16 LUFS, пик не выше −1 дБ, ключевой кадр каждые 30.
# Выход: ../assets/clip.mp4, ../assets/clip_blur.mp4, склейки.json (куски во времени ролика и записи), запикано.json.
import subprocess,json,re,math,os,sys
FPS=30
def rec(s):
    if isinstance(s,(int,float)): return float(s)
    if ':' in s:
        m,x=s.split(':');return int(m)*60+float(x)
    return float(s)
plan=json.load(open('план_речи.json'))
IN=plan['inputs']            # ключ: {file, start (секунда записи, с которой начат кусок), shift, gain, her, quiet}
raw=plan['segments']         # [{n, f, a, b, sa, sb, mode}] время по записи
BEEPS=plan.get('beeps',[])   # [{f, a, b, label}] время по записи
HOLD=float(plan.get('hold',0.10))
TONE_LEN=0.40
floor=lambda t:math.floor(t*FPS+1e-6)/FPS
ceil=lambda t:math.ceil(t*FPS-1e-6)/FPS
keys=list(IN);idx={k:i for i,k in enumerate(keys)}
def pan(f,mode):
    her=IN[f].get('her',1.0)
    return 'pan=mono|c0=c0' if mode=='L' else f'pan=mono|c0=c0+{her}*c1'
seg=[]
for r in raw:
    f=r['f'];st=IN[f]['start'];sh=IN[f].get('shift',0.0)
    A=rec(r['a'])-st;B=rec(r['b'])-st
    va=floor(A);vb=ceil(B)
    sa=(rec(r['sa'])-st if r.get('sa') else A)+sh
    sb=(rec(r['sb'])-st if r.get('sb') else B)+sh
    seg.append(dict(n=r['n'],f=f,va=va,vb=vb,sa=sa-va,sb=sb-va,mode=r.get('mode','L')))
vf='';af='';v=[];au=[]
last=len(seg)-1
for i,s in enumerate(seg):
    k=idx[s['f']];d=s['vb']-s['va']
    tail=f",tpad=stop_mode=clone:stop_duration={HOLD}" if i==last and HOLD>0 else ''
    vf+=f"[{k}:v]trim=start={s['va']:.6f}:end={s['vb']:.6f},setpts=PTS-STARTPTS,fps={FPS}{tail}[v{i}];"
    pad=f",apad=pad_dur={HOLD}" if i==last and HOLD>0 else ''
    g=IN[s['f']].get('gain',0)
    af+=(f"[{k}:a]{pan(s['f'],s['mode'])},volume={g}dB,atrim=start={s['va']:.6f}:end={s['vb']:.6f},asetpts=PTS-STARTPTS,"
         f"afade=t=in:st={max(s['sa'],0):.4f}:d=0.012,afade=t=out:st={s['sb']-0.015:.4f}:d=0.015{pad}[a{i}];")
    head=s['sa']>0.05;tail=s['sb']<d-0.05
    q=IN[s['f']].get('quiet')
    if (head or tail) and q is not None:
        q=rec(q)-IN[s['f']]['start']
        src=f"[{k}:a]pan=mono|c0=c0,volume={g}dB,atrim=start={q:.3f}:end={q+TONE_LEN:.3f},asetpts=PTS-STARTPTS"
        if head: tone=f"{src},afade=t=out:st={s['sa']:.4f}:d=0.012"
        else:    tone=f"{src},afade=t=in:d=0.015,adelay={int((s['sb']-0.015)*1000)}:all=1"
        af+=f"{tone}[t{i}];[a{i}][t{i}]amix=inputs=2:normalize=0:duration=first[m{i}];"
        au.append(f'[m{i}]')
    else: au.append(f'[a{i}]')
    v.append(f'[v{i}]')
fc=vf+af+''.join(v)+f'concat=n={len(seg)}:v=1:a=0[vc];'+''.join(au)+f'concat=n={len(seg)}:v=0:a=1[ac];[ac]highpass=f=70,acompressor=threshold=-34dB:ratio=2.5:attack=12:release=180:makeup=1[aout]'
os.makedirs('../assets',exist_ok=True)
inp=[]
for k in keys: inp+=['-i',IN[k]['file']]
subprocess.run(['ffmpeg','-v','error','-y']+inp+['-filter_complex',fc,'-map','[vc]','-map','[aout]','-c:v','libx264','-crf','16','-preset','medium','-g','30','-keyint_min','30','-pix_fmt','yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-r','30','-c:a','pcm_s16le','_склейка.mov'],check=True)
# позиции кусков в ролике
pos=0;out=[]
for i,s in enumerate(seg):
    d=s['vb']-s['va']+(HOLD if i==last else 0)
    st=IN[s['f']]['start']
    out.append({'n':s['n'],'file':IN[s['f']]['file'],'f':s['f'],'mode':s['mode'],'src':[round(s['va']+st,3),round(s['vb']+st,3)],'clip':[round(pos,3),round(pos+d,3)]});pos+=d
total=pos
# запикивание: перевод времени записи во время ролика
beeps=[]
for b in BEEPS:
    ba=rec(b['a'])-0.04;bb=rec(b['b'])+0.04
    for o in out:
        if o['f']!=b['f']: continue
        s0,s1=o['src']
        if bb<=s0 or ba>=s1: continue
        ca=o['clip'][0]+max(ba,s0)-s0;cb=o['clip'][0]+min(bb,s1)-s0
        beeps.append({'label':b.get('label',''),'clip':[round(ca,3),round(cb,3)],'src':[round(max(ba,s0),3),round(min(bb,s1),3)]})
def lufs(p):
    r=subprocess.run(['ffmpeg','-hide_banner','-nostats','-i',p,'-af','ebur128=framelog=quiet:peak=true','-f','null','-'],capture_output=True,text=True).stderr
    return float(re.findall(r'I:\s+(-?[\d.]+) LUFS',r)[-1]),re.findall(r'LRA:\s+(-?[\d.]+) LU',r)[-1],re.findall(r'Peak:\s+(-?[\d.]+) dBFS',r)[-1]
i,lra,pk=lufs('_склейка.mov');print('после склейки',i,'LUFS, разброс',lra,'пик',pk)
T=-16.0;gain=T-i
chain=f'volume={gain:.2f}dB,alimiter=limit=0.84:attack=5:release=60:level=disabled'
if beeps:
    en='+'.join(f"between(t,{b['clip'][0]:.3f},{b['clip'][1]:.3f})" for b in beeps)
    fc2=f"[0:a]{chain},volume=0:enable='{en}'[s];"
    tones=[]
    for j,b in enumerate(beeps):
        D=b['clip'][1]-b['clip'][0]
        fc2+=f"sine=frequency=1000:sample_rate=48000:duration={D:.3f},volume=-2dB,afade=t=in:st=0:d=0.01,afade=t=out:st={D-0.01:.3f}:d=0.01,adelay={int(b['clip'][0]*1000)}:all=1[b{j}];"
        tones.append(f'[b{j}]')
    fc2+=f"[s]{''.join(tones)}amix=inputs={len(tones)+1}:normalize=0:duration=first[aout]"
    subprocess.run(['ffmpeg','-v','error','-y','-i','_склейка.mov','-filter_complex',fc2,'-map','0:v','-map','[aout]','-c:v','copy','-c:a','aac','-b:a','192k','-ar','48000','../assets/clip.mp4'],check=True)
else:
    subprocess.run(['ffmpeg','-v','error','-y','-i','_склейка.mov','-c:v','copy','-af',chain,'-c:a','aac','-b:a','192k','-ar','48000','../assets/clip.mp4'],check=True)
print('усиление',round(gain,1),'дБ; итог',lufs('../assets/clip.mp4'))
subprocess.run(['ffmpeg','-v','error','-y','-i','../assets/clip.mp4','-an','-vf','gblur=sigma=26,format=yuv420p','-c:v','libx264','-crf','24','-preset','fast','-g','30','-keyint_min','30','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-r','30','../assets/clip_blur.mp4'],check=True)
for o in out: print(f"{o['clip'][0]:6.2f}-{o['clip'][1]:6.2f}  {o['n']}  ({o['mode']})")
print('длина',round(total,3))
for b in beeps: print('запикано',b)
json.dump(out,open('склейки.json','w'),ensure_ascii=False,indent=0)
json.dump({'beeps':beeps,'length':round(total,3)},open('запикано.json','w'),ensure_ascii=False,indent=0)
