# проверка.py — запускает hyperframes check в папке ролика и печатает только ошибки и замечания коротко. Запускать из заготовки/.
import subprocess,json,os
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
r=subprocess.run(HF+['check','--json'],cwd='..',capture_output=True,text=True)
try: d=json.loads(r.stdout[r.stdout.index('{'):])
except Exception as e: print(r.stdout[-1500:],r.stderr[-500:]);raise SystemExit
for k,v in d.items():
    if not isinstance(v,dict): continue
    fs=v.get('findings') or v.get('issues') or []
    if v.get('errorCount') or v.get('warningCount') or fs:
        print(k,'ошибок',v.get('errorCount'),'предупр',v.get('warningCount'))
        for f in fs[:14]:
            print('  ',str(f.get('severity','')),str(f.get('code','')),str(f.get('selector',f.get('elementId','')))[:40],str(f.get('message',''))[:150],f.get('time',f.get('t','')))
print('ok' if d.get('ok') else 'есть ошибки', d.get('errorCount'))
