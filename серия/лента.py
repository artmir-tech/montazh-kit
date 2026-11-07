# лента.py <файл.mp4> <выход.jpg> <секунды…> — лист кадров из черновика: по 4 кадра вокруг каждой секунды (−0,1 +0,1 +0,3 +0,6). Для проверки переходов глазами.
import subprocess,sys
v,o=sys.argv[1],sys.argv[2];ts=[float(x) for x in sys.argv[3:]]
sel=[]
for t in ts:
    for d in (-0.1,0.1,0.3,0.6): sel.append(max(0,t+d))
inp=[]
for s in sel: inp+=['-ss',f'{s:.3f}','-i',v]
n=len(sel);f=''.join(f'[{i}:v]scale=170:-2,trim=end_frame=1[v{i}];' for i in range(n))
cols=4;rows=(n+cols-1)//cols
L='|'.join(f'{(i%cols)*170}_{(i//cols)*303}' for i in range(n))
f+=''.join(f'[v{i}]' for i in range(n))+f'xstack=inputs={n}:layout={L}:fill=black[o]'
subprocess.run(['ffmpeg','-v','error','-y']+inp+['-filter_complex',f,'-map','[o]','-frames:v','1','-q:v','4',o],check=True)
print('лента',o,n,'кадров')
