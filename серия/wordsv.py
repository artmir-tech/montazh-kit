# wordsv.py <расшифровка.json или номер записи> <m:ss> <m:ss> — каждое слово со временем начала и конца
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
prev=None
for w in ws:
    gap=f" ←пауза {w['start']-prev:.2f}" if prev is not None and w['start']-prev>0.25 else ''
    print(f"{w['start']//60:.0f}:{w['start']%60:05.2f}–{w['end']%60:05.2f}  {w['text']}{gap}")
    prev=w['end']
