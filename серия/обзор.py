# Собирает страницу ОБЗОР.html серии: ролики по порядку, у каждого черновик (или финал), стоп-кадры,
# краткий отчёт и поле для правок; кнопка «скопировать все правки». Без серверов, пути относительные,
# открывается двойным кликом и с телефона (если папка серии в iCloud/AirDrop).
#
# Запуск из любой папки:  python3 серия/обзор.py <папка серии> [--название "Название серии"]
# Страница ложится в <серия>/продукт/ОБЗОР.html, если папка продукт/ есть, иначе в <серия>/ОБЗОР.html.
# Порядок роликов: файл <серия>/порядок.txt (строки «код | папка | название»), иначе все папки серии,
# где есть сценарий.md, отчёт.md или index.html, по алфавиту; код — начало имени папки до «_».
import os,re,html,json,datetime,sys
argv=sys.argv[1:];TITLE=None;rest=[];i=0
while i<len(argv):
    if argv[i]=='--название' and i+1<len(argv): TITLE=argv[i+1];i+=2;continue
    rest.append(argv[i]);i+=1
if len(rest)!=1: sys.exit('Запуск: python3 серия/обзор.py <папка серии> [--название "…"]')
ROOT=os.path.abspath(rest[0])
TITLE=TITLE or os.path.basename(ROOT.rstrip('/'))
OUTDIR=os.path.join(ROOT,'продукт') if os.path.isdir(os.path.join(ROOT,'продукт')) else ROOT
UP='../' if OUTDIR!=ROOT else ''
ORDER=[]
po=os.path.join(ROOT,'порядок.txt')
if os.path.exists(po):
    for line in open(po):
        if line.strip() and not line.startswith('#'):
            p=[x.strip() for x in line.split('|')]
            ORDER.append((p[0],p[1],p[2] if len(p)>2 else p[1]))
else:
    for f in sorted(os.listdir(ROOT)):
        d=os.path.join(ROOT,f)
        if os.path.isdir(d) and any(os.path.exists(os.path.join(d,x)) for x in ('сценарий.md','отчёт.md','index.html')):
            title=f
            sc=os.path.join(d,'сценарий.md')
            if os.path.exists(sc):
                for line in open(sc):
                    if line.startswith('# '): title=line[2:].strip();break
            ORDER.append((f.split('_')[0].upper(),f,title))
if not ORDER: sys.exit(f'В {ROOT} нет папок роликов (нужен сценарий.md, отчёт.md или index.html)')
def md(text):
    out=[];ul=False
    for line in text.splitlines():
        if line.startswith('## '):
            if ul: out.append('</ul>');ul=False
            out.append(f'<h4>{html.escape(line[3:])}</h4>');continue
        if line.startswith('# '): continue
        m=re.match(r'^\s*(?:[-*]|\d+\.)\s+(.*)',line)
        if m:
            if not ul: out.append('<ul>');ul=True
            out.append(f'<li>{html.escape(m.group(1))}</li>');continue
        if ul: out.append('</ul>');ul=False
        if line.strip(): out.append(f'<p>{html.escape(line)}</p>')
    if ul: out.append('</ul>')
    s='\n'.join(out)
    s=re.sub(r'`([^`]+)`',r'<code>\1</code>',s)
    s=re.sub(r'\*\*([^*]+)\*\*',r'<b>\1</b>',s)
    return s
def section(text,names):
    parts=re.split(r'\n(?=## )',text)
    keep=[p for p in parts if any(p.startswith('## '+n) for n in names)]
    return '\n'.join(keep)
cards=[];done=0
for code,folder,title in ORDER:
    d=os.path.join(ROOT,folder)
    rep=os.path.join(d,'отчёт.md');vid=os.path.join(d,'renders','черновик.mp4');frames=os.path.join(d,'стоп-кадры')
    vname='черновик.mp4';final=False
    if os.path.exists(os.path.join(d,'renders','финал_посмотреть_на_телефоне.mp4')):
        vname='финал_посмотреть_на_телефоне.mp4';vid=os.path.join(d,'renders',vname);final=True
    has_vid=os.path.exists(vid)
    status=('финал' if final else 'черновик готов') if has_vid else ('в работе' if os.path.exists(rep) else 'ещё не начат')
    if has_vid: done+=1
    rtext=open(rep).read() if os.path.exists(rep) else ''
    last=''
    for line in rtext.splitlines()[::-1]:
        if line.startswith('остановился на:'): last=line;break
    short=md(section(rtext,['Сценарий','Что вырезано','Где запикано','Решения','Что спросил бы','Что не получилось','Правки владельца'])) if rtext else '<p>Отчёта пока нет.</p>'
    fr=''
    if os.path.isdir(frames):
        fs=sorted(f for f in os.listdir(frames) if f.endswith('.jpg'))
        fr=''.join(f'<a href="{UP}{folder}/стоп-кадры/{f}" target="_blank"><img loading="lazy" src="{UP}{folder}/стоп-кадры/{f}" alt="{html.escape(f)}"><span>{html.escape(f.split("_",1)[1].replace(".jpg",""))}</span></a>' for f in fs)
    if not fr and os.path.isdir(os.path.join(d,'snapshots')):
        fs=sorted(f for f in os.listdir(os.path.join(d,'snapshots')) if f.startswith('contact-sheet') and f.endswith('.jpg'))
        fr=''.join(f'<a href="{UP}{folder}/snapshots/{f}" target="_blank"><img loading="lazy" src="{UP}{folder}/snapshots/{f}" alt="{html.escape(f)}"><span>лист кадров</span></a>' for f in fs)
    vhtml=f'<video controls preload="metadata" playsinline src="{UP}{folder}/renders/{vname}"></video>' if has_vid else '<div class="novid">Черновика ещё нет</div>'
    dur=''
    if has_vid:
        try:
            import subprocess
            dur=subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',vid],capture_output=True,text=True).stdout.strip()
            dur=f' · {float(dur):.1f} с'
        except Exception: dur=''
    cards.append(f'''
<section class="card" id="{code}">
  <h2><span class="code">{code}</span> {html.escape(title)} <span class="st {'ok' if has_vid else 'no'}">{status}{dur}</span></h2>
  <div class="row">
    <div class="vid">{vhtml}</div>
    <div class="rep">{short}<p class="last">{html.escape(last)}</p><p class="files"><a href="{UP}{folder}/сценарий.md" target="_blank">сценарий.md</a> · <a href="{UP}{folder}/отчёт.md" target="_blank">отчёт.md</a></p></div>
  </div>
  <div class="frames">{fr}</div>
  <label>Правки по {code}:<textarea data-code="{code}" placeholder="например: 12-я секунда — заголовок ниже; финал обрезать на «взлёт»"></textarea></label>
</section>''')
page=f'''<!DOCTYPE html>
<html lang="ru"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(TITLE)} — обзор черновиков</title>
<style>
 body{{font-family:-apple-system,"Helvetica Neue",Arial,sans-serif;background:#f7eee1;color:#0a0808;margin:0;padding:16px;line-height:1.4}}
 h1{{font-size:22px;margin:0 0 6px}} .sub{{color:#5b5651;font-size:14px;margin-bottom:18px}}
 .card{{background:#fdf8f3;border-radius:16px;padding:14px;margin:0 0 18px;box-shadow:0 6px 20px rgba(0,0,0,.08)}}
 h2{{font-size:18px;margin:0 0 10px}} .code{{display:inline-block;background:#0a0808;color:#f7eee1;border-radius:8px;padding:2px 8px;font-size:14px;margin-right:4px}}
 .st{{font-size:13px;font-weight:400;border-radius:8px;padding:2px 8px;margin-left:6px}} .st.ok{{background:#faecc1}} .st.no{{background:#e9e0d2;color:#5b5651}}
 .row{{display:flex;gap:14px;flex-wrap:wrap}} .vid{{flex:0 0 260px}} video{{width:260px;max-width:100%;border-radius:12px;background:#000;aspect-ratio:9/16}}
 .novid{{width:260px;aspect-ratio:9/16;border-radius:12px;background:#e9e0d2;display:flex;align-items:center;justify-content:center;color:#5b5651}}
 .rep{{flex:1 1 280px;font-size:14px}} .rep h4{{margin:10px 0 4px;font-size:14px}} .rep ul{{margin:0 0 6px 18px;padding:0}} .rep p{{margin:4px 0}} .rep code{{background:#f3ead9;padding:0 4px;border-radius:4px}}
 .last{{color:#226a89;font-size:13px}} .files a{{color:#226a89}}
 .frames{{display:flex;gap:8px;overflow-x:auto;padding:10px 0;-webkit-overflow-scrolling:touch}} .frames a{{flex:0 0 auto;text-align:center;font-size:11px;color:#5b5651;text-decoration:none}}
 .frames img{{height:200px;border-radius:8px;display:block;background:#ddd}} .frames span{{display:block;margin-top:2px}}
 label{{display:block;font-size:14px;margin-top:6px}} textarea{{display:block;width:100%;box-sizing:border-box;min-height:80px;margin-top:4px;border:1px solid #d9d2c4;border-radius:10px;padding:8px;font:inherit;font-size:15px;background:#fff}}
 .bar{{position:sticky;top:0;background:#f7eee1;padding:8px 0;z-index:5;display:flex;gap:10px;align-items:center;flex-wrap:wrap}}
 button{{background:#226a89;color:#fff;border:0;border-radius:10px;padding:10px 16px;font-size:15px}} button.sec{{background:#e9e0d2;color:#0a0808}}
 #out{{width:100%;box-sizing:border-box;min-height:120px;margin-top:8px;display:none}}
 .open-note{{background:#faecc1;border-radius:10px;padding:10px 14px;margin:0 0 12px;font-size:15px;font-weight:700}}
 .toc a{{color:#226a89;margin-right:8px;font-size:14px;white-space:nowrap}}
</style></head><body>
<h1>{html.escape(TITLE)} — обзор черновиков</h1>
<div class="sub">Собрано {datetime.datetime.now().strftime('%d.%m.%Y %H:%M')} · черновиков готово: {done} из {len(ORDER)} · правки сохраняются в этом браузере, пока не нажмёте «скопировать»</div>
<div class="open-note">Открывать двойным кликом в Chrome или Safari. В окне Claude видео не играет</div>
<div class="toc">{' '.join(f'<a href="#{c}">{c}</a>' for c,_,_ in ORDER)}</div>
<div class="bar"><button id="copy">Скопировать все правки</button><button class="sec" id="clear">Очистить поля</button><span id="msg"></span></div>
<textarea id="out" readonly></textarea>
{''.join(cards)}
<script>
const K={json.dumps('правки_'+TITLE,ensure_ascii=False)};
const store=JSON.parse(localStorage.getItem(K)||'{{}}');
document.querySelectorAll('textarea[data-code]').forEach(t=>{{t.value=store[t.dataset.code]||'';t.addEventListener('input',()=>{{store[t.dataset.code]=t.value;localStorage.setItem(K,JSON.stringify(store));}});}});
function all(){{let s=[];document.querySelectorAll('textarea[data-code]').forEach(t=>{{if(t.value.trim())s.push(t.dataset.code+': '+t.value.trim());}});return s.join('\\n\\n')||'(правок нет)';}}
document.getElementById('copy').onclick=async()=>{{const txt=all();const o=document.getElementById('out');o.value=txt;o.style.display='block';try{{await navigator.clipboard.writeText(txt);document.getElementById('msg').textContent='скопировано';}}catch(e){{o.focus();o.select();document.getElementById('msg').textContent='выделите текст ниже и скопируйте';}}}};
document.getElementById('clear').onclick=()=>{{if(confirm('Очистить все поля правок?')){{document.querySelectorAll('textarea[data-code]').forEach(t=>t.value='');localStorage.removeItem(K);}}}};
</script></body></html>'''
out=os.path.join(OUTDIR,'ОБЗОР.html')
open(out,'w').write(page)
print(out,'обновлён: роликов с видео',done,'из',len(ORDER))
