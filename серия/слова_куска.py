# слова_куска.py — печатает все слова готового куска со временем (из clip_слова.json). Запускать из заготовки/.
import json
d=json.load(open('clip_слова.json'))
prev=None
for w in d['words']:
    if w['type']!='word': continue
    gap=f"  ←пауза {w['start']-prev:.2f}" if prev is not None and w['start']-prev>0.25 else ''
    print(f"{w['start']:7.2f}–{w['end']:6.2f}  {w['text']}{gap}"); prev=w['end']
