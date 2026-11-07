# окно.py <от> <до> [ещё пары…] — положение кадра в окне по лицу, голова целиком (правила Т1). Запускать из заготовки/.
# Нужен лицо.csv по готовому куску: ./face_track ../assets/clip.mp4 > лицо.csv (face_track кладёт сюда новый.py)
# Числа окон — для 9:16 (1080×1920) и рамок из собрать_html.py; для 16:9 они другие (АДАПТАЦИИ.md, раздел 7).
# Печатает верх волос, подбородок, x и y для маленького (0,46) и большого (0,87) окна; верх волос = минимум по отрезку.
import csv,sys
R=[r for r in csv.DictReader(open('лицо.csv')) if r['x']]
if not R: raise SystemExit('В лицо.csv нет ни одного лица: проверь кусок и face_track')
a=[float(x) for x in sys.argv[1:]]
for i in range(0,len(a),2):
    lo,hi=a[i],a[i+1]
    rows=[r for r in R if lo-0.5<=int(r['t'])+0.5<=hi+0.5] or R
    tops=sorted((float(r['y'])-float(r['h']))*1920 for r in rows)
    chins=[(float(r['y'])+float(r['h'])/2)*1920 for r in rows]
    xs=sorted(float(r['x'])*1080 for r in rows)
    top=tops[0];mx=xs[len(xs)//2]
    sx=round(72+150-mx*.46);sx=max(-125,min(72,sx));sy=round(1028-top*.46);sy=max(517,min(1000,sy))
    by=round(1006-top*.87);by=max(210,min(990,by))
    print(f'{lo:6.2f}-{hi:6.2f} волосы {top:4.0f} (медиана {tops[len(tops)//2]:4.0f}) подбородок {max(chins):4.0f} лицо x {mx:4.0f} | SMALL x {sx} y {sy} s 0.46 | BIG x 70 y {by} s 0.87, подбородок в окне {by+max(chins)*.87:4.0f}')
