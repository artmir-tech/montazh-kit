# Собирает index.html и compositions/captions.html ролика серии по заготовки/план_экранов.json. Формат 9:16 (1080×1920).
# Запускать из папки заготовки/: python3 собрать_html.py
# Графику (compositions/graphic.html) чат пишет руками, здесь только окно, подписи, цитата и карточка над головой.
# Форматы по калибровке Т1: голова в окне целиком (большое окно масштаб 0,87, маленькое 0,46), окно без лица,
# заголовок на чистом фоне при смене записи, запись поднимается снизу.
#
# план_экранов.json:
# {
#  "caption_top": 1290,   # верх плашки подписи; при крупном лице ниже, чтобы не закрыть подбородок
#  "duration": 45.2, "mono": "НАЗВАНИЕ СЕРИИ",   # моно-строка над текстом карточек (прописные)
#  "states": [   # по порядку, время в ролике (с); x,y,s — положение кадра в окне (по лицу), для FULL не нужны
#    {"t": 12.9,  "to": "SMALL", "how": "cut",     "x": -76, "y": 873, "s": 0.46},   # резкая склейка в кремовый мир
#    {"t": 16.9,  "to": "BIG",   "how": "move",    "x": 70,  "y": 714, "s": 0.87},   # окно плавно меняет размер
#    {"t": 32.5,  "to": "FULL",  "how": "move"},                                      # окно вырастает в живой кадр
#    {"t": 35.8,  "to": "SMALL", "how": "lift",    "x": -91, "y": 873, "s": 0.46},   # подъём: размытие, затемнение
#    {"t": 40.1,  "to": "NONE",  "how": "fadeout"},                                   # окно растворяется, чистый фон
#    {"t": 41.3,  "to": "FULL",  "how": "rise"},                                      # запись поднимается снизу
#    {"t": 50.0,  "to": "BIG",   "how": "fadein",  "x": 70, "y": 700, "s": 0.87}     # окно проявляется на месте
#  ],
#  "captions": [ {"t": 0.3, "end": 1.4, "text": "Загадал желание,", "mark": "желание", "mark_t": 0.5, "her": false}, … ],
#  "quotes": [ { "t": 35.8, "end": 40.1, "style": "lift" | "top",
#                "lines": [ {"t": 35.8, "text": "Это же технология.", "mark": "технология", "mark_t": 36.2}, … ],
#                "aside": "compass" | null, "aside_html": "<svg…>", "aside_t": 36.4 } ]
# }
import json,html,os
P=json.load(open('план_экранов.json'))
DUR=P['duration'];FPS=30
mono=P.get('mono','')
f=lambda x:f"{x:.3f}".rstrip('0').rstrip('.')
def esc(s): return html.escape(s,quote=False)
def with_mark(text,mark,mid,cls='pm'):
    if not mark or mark not in text: return esc(text)
    i=text.index(mark)
    return esc(text[:i])+f'<span id="{mid}" class="{cls}">{esc(mark)}</span>'+esc(text[i+len(mark):])
CLIP={'FULL':'inset(0px 0px 0px 0px round 0px)','BIG':'inset(990px 72px 40px 72px round 28px)','SMALL':'inset(1000px 708px 520px 72px round 22px)'}
DEF={'FULL':(0,0,1),'BIG':(70,700,0.87),'SMALL':(-80,870,0.46)}

# ---------- index.html ----------
tl=[]
tl.append('place(FULL, 0, 0, 1, 0);')
tl.append(f'tl.fromTo("#bg", {{ backgroundPosition: "0px 0px" }}, {{ backgroundPosition: "{f(DUR)}px {f(DUR*0.57)}px", duration: {f(DUR)}, ease: "none" }}, 0);')
cur='FULL';dim=False
sh={'BIG':'#big-shadow','SMALL':'#small-shadow'}
for s in P['states']:
    t=f(s['t']);to=s['to'];how=s.get('how','cut')
    x,y,sc=DEF.get(to,(0,0,1))
    x=s.get('x',x);y=s.get('y',y);sc=s.get('s',sc)
    if how=='cut':
        tl.append(f'place({to}, {x}, {y}, {sc}, {t});')
        for k,v in sh.items(): tl.append(f'tl.set("{v}", {{ opacity: {1 if k==to else 0} }}, {t});')
        if dim: tl.append(f'tl.set("#dim", {{ opacity: 0 }}, {t});tl.set("#blur-wrap", {{ opacity: 0 }}, {t});');dim=False
    elif how=='move':
        if to=='NONE': raise SystemExit('move в NONE нельзя, нужен fadeout')
        tl.append(f'go({to}, {x}, {y}, {sc}, {t});')
        if cur in sh: tl.append(f'tl.to("{sh[cur]}", {{ opacity: 0, duration: 0.2, ease: "none" }}, {t});')
        if to in sh: tl.append(f'tl.to("{sh[to]}", {{ opacity: 1, duration: 0.2, ease: "none" }}, {t} + MOVE - 0.2);')
        if dim:
            tl.append(f'tl.to("#dim", {{ opacity: 0, duration: 11 / 30, ease: "none" }}, {t});')
            tl.append(f'tl.set("#blur-wrap", {{ opacity: 0 }}, {t} + MOVE);');dim=False
    elif how=='lift':
        tl.append(f'tl.set("#blur-wrap", {{ opacity: 1 }}, {t});')
        tl.append(f'tl.fromTo("#dim", {{ opacity: 0 }}, {{ opacity: 0.33, duration: 11 / 30, ease: bez(0.18, 0, 0.25, 0.85) }}, {t});')
        tl.append(f'go(SMALL, {x}, {y}, {sc}, {t});')
        if cur in sh and cur!='SMALL': tl.append(f'tl.to("{sh[cur]}", {{ opacity: 0, duration: 0.2, ease: "none" }}, {t});')
        tl.append(f'tl.to("#small-shadow", {{ opacity: 1, duration: 0.2, ease: "none" }}, {t} + MOVE - 0.2);')
        dim=True;to='SMALL'
    elif how=='fadeout':
        tl.append(f'tl.to("#win-clip", {{ opacity: 0, duration: 7 / 30, ease: "none" }}, {t});')
        for k,v in sh.items(): tl.append(f'tl.to("{v}", {{ opacity: 0, duration: 7 / 30, ease: "none" }}, {t});')
        if dim:
            tl.append(f'tl.to("#dim", {{ opacity: 0, duration: 7 / 30, ease: "none" }}, {t});')
            tl.append(f'tl.set("#blur-wrap", {{ opacity: 0 }}, {t} + 7 / 30);');dim=False
        to='NONE'
    elif how=='fadein':
        tl.append(f'place({to}, {x}, {y}, {sc}, {t});')
        tl.append(f'tl.to("#win-clip", {{ opacity: 1, duration: 7 / 30, ease: "power2.out" }}, {t});')
        if to in sh: tl.append(f'tl.to("{sh[to]}", {{ opacity: 1, duration: 7 / 30, ease: "power2.out" }}, {t});')
    elif how=='rise':
        tl.append(f'place("inset(1920px 0px 0px 0px round 0px)", {x}, {y}, {sc}, {t} - 0.02);')
        tl.append(f'tl.set("#win-clip", {{ opacity: 1 }}, {t} - 0.01);')
        tl.append(f'tl.to("#win-clip", {{ clipPath: {to}, duration: MOVE, ease: WIN }}, {t});')
        if to in sh: tl.append(f'tl.to("{sh[to]}", {{ opacity: 1, duration: 0.2, ease: "none" }}, {t} + MOVE - 0.2);')
    cur=to
index=f'''<!DOCTYPE html>
<html lang="ru" data-resolution="portrait">
  <head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=1080, height=1920">
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
    <style>
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ margin: 0; width: 1080px; height: 1920px; overflow: hidden; background: #f7eee1; }}
      #bg {{
        position: absolute; inset: 0; z-index: 1; background-color: #f7eee1;
        background-image: linear-gradient(#e9e0d2 1.5px, transparent 1.5px), linear-gradient(90deg, #e9e0d2 1.5px, transparent 1.5px);
        background-size: 90px 90px;
      }}
      #blur-wrap {{ position: absolute; inset: 0; z-index: 3; opacity: 0; }}
      #blur-wrap video, #win-move video {{ position: absolute; left: 0; top: 0; width: 1080px; height: 1920px; object-fit: cover; }}
      #dim {{ position: absolute; inset: 0; z-index: 4; background: #000; opacity: 0; }}
      .shadow {{ position: absolute; z-index: 5; opacity: 0; box-shadow: 0 18px 50px rgba(70, 50, 30, 0.22), 0 2px 8px rgba(70, 50, 30, 0.1); }}
      #big-shadow {{ left: 72px; top: 990px; width: 936px; height: 890px; border-radius: 28px; }}
      #small-shadow {{ left: 72px; top: 1000px; width: 300px; height: 400px; border-radius: 22px; box-shadow: 0 14px 40px rgba(0, 0, 0, 0.35); }}
      #win-clip {{ position: absolute; inset: 0; z-index: 6; overflow: hidden; }}
      #win-move {{ position: absolute; left: 0; top: 0; width: 1080px; height: 1920px; transform-origin: 0 0; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{f(DUR)}" data-width="1080" data-height="1920">
      <div id="bg"></div>
      <div id="graphic" data-composition-id="graphic" data-composition-src="compositions/graphic.html" data-start="0" data-duration="{f(DUR)}" data-track-index="1" data-track-kind="graphics" data-width="1080" data-height="1920" style="z-index: 2"></div>
      <div id="blur-wrap">
        <video id="clipblur" class="clip" data-start="0" data-duration="{f(DUR)}" data-track-index="2" src="assets/clip_blur.mp4" muted playsinline></video>
      </div>
      <div id="dim"></div>
      <div id="big-shadow" class="shadow"></div>
      <div id="small-shadow" class="shadow"></div>
      <div id="win-clip">
        <div id="win-move">
          <video id="clip" class="clip" data-start="0" data-duration="{f(DUR)}" data-track-index="3" src="assets/clip.mp4" data-has-audio="true" playsinline></video>
        </div>
      </div>
      <div id="captions" data-composition-id="captions" data-composition-src="compositions/captions.html" data-start="0" data-duration="{f(DUR)}" data-track-index="4" data-track-kind="captions" data-width="1080" data-height="1920" style="z-index: 7"></div>
    </div>
    <script>
      // Кривая окна из рецепта: два кадра разгон, рывок, долгое торможение
      function bez(x1, y1, x2, y2) {{
        const f = (a, b, u) => 3 * (1 - u) * (1 - u) * u * a + 3 * (1 - u) * u * u * b + u * u * u;
        return (t) => {{
          let lo = 0, hi = 1;
          for (let i = 0; i < 24; i++) {{ const m = (lo + hi) / 2; if (f(x1, x2, m) < t) lo = m; else hi = m; }}
          return f(y1, y2, (lo + hi) / 2);
        }};
      }}
      const WIN = bez(0.42, 0.05, 0.2, 1);
      const MOVE = 16 / 30;
      const FULL = "{CLIP['FULL']}";
      const BIG = "{CLIP['BIG']}";
      const SMALL = "{CLIP['SMALL']}";
      window.__timelines = window.__timelines || {{}};
      const tl = gsap.timeline({{ paused: true }});
      const go = (clip, x, y, s, t) => {{
        tl.to("#win-clip", {{ clipPath: clip, duration: MOVE, ease: WIN }}, t);
        tl.to("#win-move", {{ x, y, scale: s, duration: MOVE, ease: WIN }}, t);
      }};
      const place = (clip, x, y, s, t) => {{
        tl.set("#win-clip", {{ clipPath: clip }}, t);
        tl.set("#win-move", {{ x, y, scale: s }}, t);
      }};
      {chr(10).join('      '+x for x in tl)}
      window.__timelines["main"] = tl;
    </script>
  </body>
</html>
'''
open('../index.html','w').write(index)

# ---------- captions.html ----------
# Высота подписи: поле caption_top (по умолчанию 1290). Сверка с лицом: плашка должна быть ниже подбородка (лицо.csv, раз в 1 с).
CT=P.get('caption_top',1290)
if os.path.exists('лицо.csv'):
    import csv
    for r in csv.DictReader(open('лицо.csv')):
        if not r['x']: continue
        t=float(r['t']);z=[s for s in P['states'] if s['t']<=t]
        z=z[-1] if z else {'to':'FULL'}
        if z['to']!='FULL' or not any(c['t']<=t<c['end'] for c in P.get('captions',[])): continue
        chin=(float(r['y'])+float(r['h'])/2)*1920*z.get('s',1)+z.get('y',0)
        if chin+20>CT: print(f'ПОДПИСЬ НА ЛИЦЕ: {t:.0f} с, подбородок y {chin:.0f}, плашка с y {CT}; нужен caption_top от {chin+20:.0f}')
rows=[];js=[]
for i,c in enumerate(P.get('captions',[])):
    cid=f'c{i+1}';mid=f'c{i+1}m'
    her=c.get('her',False)
    text=('— '+c['text']) if her and not c['text'].startswith('—') else c['text']
    if len(text)>24: print('ДЛИННАЯ ПОДПИСЬ (>24 знаков):',text)
    inner=with_mark(text,c.get('mark'),mid)
    rows.append(f'    <div id="{cid}" class="row clip" data-start="{f(c["t"])}" data-duration="{f(c["end"]-c["t"])}" data-track-index="1"><div id="{cid}p" class="plate{" her" if her else ""}">{inner}</div></div>')
    js.append(f'appear("#{cid}p", {f(c["t"])});')
    if c.get('mark') and c['mark'] in text and not her:
        js.append(f'mark("#{mid}", {f(c.get("mark_t",c["t"]+0.07))}, "100% 70%");')
qrows=[]
for qi,q in enumerate(P.get('quotes',[])):
    qid=f'q{qi+1}';style=q.get('style','lift')
    lines=[]
    for li,l in enumerate(q['lines']):
        lid=f'{qid}l{li+1}';mid=f'{qid}m{li+1}'
        if len(l['text'])>26: print('ДЛИННАЯ СТРОКА КАРТЫ (>26 знаков):',l['text'])
        lines.append(f'        <div id="{lid}">{with_mark(l["text"],l.get("mark"),mid,"qm")}</div>')
        if li>0 or style=='top': js.append(f'appear("#{lid}", {f(l["t"])});')
        if l.get('mark'): js.append(f'mark("#{mid}", {f(l.get("mark_t",l["t"]+0.1))}, "100% 66%");')
    aside=''
    at=q.get('aside_t',q['t']+0.7)
    if q.get('aside')=='compass':
        aside=f'''    <svg id="{qid}a" class="clip" data-start="{f(at)}" data-duration="{f(q['end']-at)}" data-track-index="3" viewBox="0 0 400 400" style="position:absolute;left:470px;top:1040px;width:320px;height:320px;overflow:visible;filter:drop-shadow(0 12px 30px rgba(0,0,0,0.3))">
      <circle cx="200" cy="200" r="170" fill="#fdf8f3" stroke="#226a89" stroke-width="10" />
      <g stroke="#cfc8ba" stroke-width="5" stroke-linecap="round">
        <line x1="200" y1="48" x2="200" y2="66" /><line x1="200" y1="334" x2="200" y2="352" />
        <line x1="48" y1="200" x2="66" y2="200" /><line x1="334" y1="200" x2="352" y2="200" />
      </g>
      <path d="M200 66 L226 200 L174 200 Z" fill="#226a89" />
      <path d="M200 334 L226 200 L174 200 Z" fill="#e6dfd2" />
      <circle cx="200" cy="200" r="13" fill="#0a0808" />
    </svg>'''
        js.append(f'appear("#{qid}a", {f(at)});')
        js.append(f'tl.to("#{qid}a", {{ opacity: 0, duration: 6 / 30, ease: "none" }}, {f(q["end"])} - 6 / 30);')
        js.append(f'tl.set("#{qid}a", {{ opacity: 0 }}, {f(q["end"])});')
    elif q.get('aside_html'):
        aside=f'''    <div id="{qid}a" class="clip" data-start="{f(at)}" data-duration="{f(q['end']-at)}" data-track-index="3" data-layout-allow-overflow="" style="position:absolute;left:0;top:0;width:1080px;height:1920px;pointer-events:none">{q['aside_html']}</div>'''
        js.append(f'appear("#{qid}a", {f(at)});')
        js.append(f'tl.to("#{qid}a", {{ opacity: 0, duration: 6 / 30, ease: "none" }}, {f(q["end"])} - 6 / 30);')
        js.append(f'tl.set("#{qid}a", {{ opacity: 0 }}, {f(q["end"])});')
    cls='qcard' if style=='lift' else 'qcard top'
    hst=f' style="height:{q["height"]}px"' if q.get('height') else ''
    qrows.append(f'''    <div id="{qid}" class="{cls} clip" data-start="{f(q['t'])}" data-duration="{f(q['end']-q['t'])}" data-track-index="2" data-layout-allow-overflow=""{hst}>
      <div class="qmono">{esc(mono)}</div>
      <div class="qtext">
{chr(10).join(lines)}
      </div>
    </div>
{aside}''')
    if style=='lift':
        js.append(f'tl.fromTo("#{qid}", {{ opacity: 0 }}, {{ opacity: 1, duration: 3 / 30, ease: "none" }}, {f(q["t"])});')
        js.append(f'tl.fromTo("#{qid}", {{ y: 690, scale: 0.62 }}, {{ y: 0, scale: 1, duration: 15 / 30, ease: (t) => 1 - Math.pow(1 - t, 3.2) }}, {f(q["t"])});')
    else:
        js.append(f'appear("#{qid}", {f(q["t"])});')
    js.append(f'tl.to("#{qid}", {{ opacity: 0, duration: 6 / 30, ease: "none" }}, {f(q["end"])} - 6 / 30);')
    js.append(f'tl.set("#{qid}", {{ opacity: 0 }}, {f(q["end"])});')
    if q.get('hide_caption'):
        js.append(f'tl.to("#{q["hide_caption"]}p", {{ opacity: 0, duration: 0.07, ease: "none" }}, {f(q["t"])});')
cap=f'''<template>
  <style>
    @font-face {{ font-family: "MontserratRU"; src: url("assets/fonts/Montserrat-VariableFont_wght.ttf"); font-weight: 100 900; }}
    @font-face {{ font-family: "JetBrainsRU"; src: url("assets/fonts/JetBrainsMono-full.woff2"); font-weight: 400; }}
    #root {{ position: absolute; inset: 0; font-family: "MontserratRU", sans-serif; color: #0a0808; }}
    .row {{ position: absolute; left: 110px; width: 860px; top: {CT}px; display: flex; justify-content: center; }}
    .plate {{ background: #f7eee1; border-radius: 18px; padding: 18px 30px; font-weight: 700; font-size: 54px; line-height: 1.2; box-shadow: 0 8px 26px rgba(0, 0, 0, 0.2); white-space: nowrap; }}
    .plate.her {{ background: #0a0808; color: #f7eee1; }}
    .pm {{ background: linear-gradient(#f3d578, #f3d578) no-repeat 0 60% / 0% 70%; }}
    .qcard {{ position: absolute; left: 72px; top: 450px; width: 936px; height: 290px; background: #fdf8f3; border-radius: 28px; box-shadow: 0 18px 60px rgba(0, 0, 0, 0.28); }}
    .qcard.top {{ top: 226px; height: 322px; }}
    .qmono {{ position: absolute; left: 50px; top: 42px; font: 400 28px "JetBrainsRU", monospace; letter-spacing: 0.16em; color: #5b5651; }}
    .qtext {{ position: absolute; left: 48px; top: 92px; width: 840px; font-weight: 700; font-size: 60px; line-height: 1.2; letter-spacing: -0.01em; }}
    .qtext div {{ white-space: nowrap; }}
    .qm {{ background: linear-gradient(#faecc1, #faecc1) no-repeat 0 60% / 0% 66%; }}
  </style>
  <div id="root" data-composition-id="captions" data-width="1080" data-height="1920">
{chr(10).join(rows)}
{chr(10).join(qrows)}
  </div>
  <script>
    window.__timelines = window.__timelines || {{}};
    const tl = gsap.timeline({{ paused: true }});
    const appear = (sel, t, d = 7 / 30) =>
      tl.fromTo(sel, {{ opacity: 0, filter: "blur(12px)" }}, {{ opacity: 1, filter: "blur(0px)", duration: d, ease: "power2.out" }}, t);
    const mark = (sel, t, to) =>
      tl.fromTo(sel, {{ backgroundSize: to.replace(/^\\d+%/, "0%") }}, {{ backgroundSize: to, duration: 11 / 30, ease: "power1.out" }}, t);
    {chr(10).join('    '+x for x in js)}
    window.__timelines["captions"] = tl;
  </script>
</template>
'''
os.makedirs('../compositions',exist_ok=True)
open('../compositions/captions.html','w').write(cap)
print('index.html и compositions/captions.html собраны; длина',DUR,'подписей',len(P.get('captions',[])),'цитат',len(P.get('quotes',[])))
