# words.py <расшифровка.json или номер записи> <m:ss> <m:ss>  — печатает слова с временем из расшифровки
# Расшифровка — JSON GigaAM всей записи (tools/gigaam_words.py <запись>). Можно дать путь к файлу или номер,
# если ниже задан ШАБЛОН_РАСШИФРОВКИ (у владельца: '…/монтаж/расшифровка/IMG_{}.json').
import json,sys,os
ШАБЛОН_РАСШИФРОВКИ = os.environ.get('TRANSCRIPT_PATTERN', '')   # или переменная окружения TRANSCRIPT_PATTERN
def rec(s):
    if ':' in s:
        m,x=s.split(':');return int(m)*60+float(x)
    return float(s)
f=sys.argv[1];a=rec(sys.argv[2]);b=rec(sys.argv[3])
p=f if os.path.exists(f) else os.path.expanduser(ШАБЛОН_РАСШИФРОВКИ.format(f)) if ШАБЛОН_РАСШИФРОВКИ else f
if not os.path.exists(p): sys.exit(f'Нет расшифровки «{f}»: дай путь к JSON или задай ШАБЛОН_РАСШИФРОВКИ')
d=json.load(open(p))
ws=[w for w in d['words'] if w['type']=='word' and w['end']>=a and w['start']<=b]
line=[];t0=None;prev_end=None
for w in ws:
    gap=(w['start']-prev_end) if prev_end is not None else 0
    if t0 is None: t0=w['start']
    if gap>0.6:
        print(f"[{t0//60:.0f}:{t0%60:05.2f}] "+' '.join(line)+f"   (пауза {gap:.2f})"); line=[]; t0=w['start']
    line.append(w['text']); prev_end=w['end']
if line: print(f"[{t0//60:.0f}:{t0%60:05.2f}] "+' '.join(line)+f"  [конец {prev_end//60:.0f}:{prev_end%60:05.2f}]")
