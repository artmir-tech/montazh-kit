# стоп.py <секунды через пробел> — стоп-кадры ролика: snapshots/frame-…png → стоп-кадры/NN_<t>s.jpg (ширина 540) и лист для просмотра.
# Запускать из заготовки/. Старые стоп-кадры уезжают в заготовки/старые_стопы/. Только для готовых сцен.
import subprocess,sys,os,glob,shutil,time
def найти_hyperframes():
    """HyperFrames системы (закреплённая версия из herk-edit-kit): ищется вверх от папки ролика, потом в ~/Монтаж."""
    e = os.environ.get('HYPERFRAMES')
    if e: return [e]
    for start in (os.environ.get('PWD', ''), os.getcwd(), os.path.dirname(os.path.abspath(__file__))):
        p = start
        while p and p != os.path.dirname(p):
            c = os.path.join(p, 'herk-edit-kit', 'node_modules', '.bin', 'hyperframes')
            if os.path.exists(c): return [c]
            p = os.path.dirname(p)
    c = os.path.expanduser('~/Монтаж/herk-edit-kit/node_modules/.bin/hyperframes')
    return [c] if os.path.exists(c) else ['npx', '--yes', 'hyperframes@0.7.109']
HF = найти_hyperframes()
ts=sys.argv[1:]
os.makedirs('старые_стопы',exist_ok=True)
for f in glob.glob('../стоп-кадры/*.jpg'): shutil.move(f,os.path.join('старые_стопы',str(int(time.time()))+'_'+os.path.basename(f)))
r=subprocess.run(HF+['snapshot','--at',','.join(ts)],cwd='..',capture_output=True,text=True)
print(r.stdout[-300:] if r.returncode==0 else r.stdout[-1500:]+r.stderr[-1500:])
os.makedirs('../стоп-кадры',exist_ok=True)
fr=[]
for t in ts:
    c=glob.glob(f'../snapshots/frame-*-at-{t}s.png')
    fr.append(max(c,key=os.path.getmtime))
out=[]
for i,(t,p) in enumerate(zip(ts,fr),1):
    o=f'../стоп-кадры/{i:02d}_{t}s.jpg'
    subprocess.run(['ffmpeg','-v','error','-y','-i',p,'-vf','scale=540:-2','-q:v','4',o],check=True);out.append(o)
print(len(out),'стоп-кадров')
