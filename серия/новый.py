# новый.py <папка ролика> — заводит папку нового ролика серии: подпапки, шрифты, скрипты, настройки HyperFrames.
# Запуск из папки системы (~/Монтаж):  python3 серия/новый.py проекты/<серия>/<ролик>
# Путь можно дать и полный. Уже существующие файлы не перезаписываются (кроме скриптов в заготовки/ — они свежие).
import os, shutil, sys, json, datetime

W = os.path.dirname(os.path.abspath(__file__))          # папка серия/ в системе
if len(sys.argv) != 2:
    sys.exit('Запуск: python3 серия/новый.py <папка ролика>, например проекты/моя_серия/р1_первый')
d = os.path.abspath(sys.argv[1])
name = os.path.basename(d.rstrip('/'))
for s in ['assets/fonts', 'compositions', 'renders', 'заготовки', 'стоп-кадры']:
    os.makedirs(os.path.join(d, s), exist_ok=True)

def put(src, dst, always=False):
    if always or not os.path.exists(dst):
        shutil.copy(src, dst)

# шрифты с кириллицей файлами (встроенный Montserrat HyperFrames подменяет кириллицу)
for f in ['Montserrat-VariableFont_wght.ttf', 'JetBrainsMono-full.woff2']:
    put(os.path.join(W, 'шрифты', f), os.path.join(d, 'assets/fonts', f))
# настройки HyperFrames
put(os.path.join(W, 'шаблон', 'hyperframes.json'), os.path.join(d, 'hyperframes.json'))
put(os.path.join(W, 'шаблон', 'package.json'), os.path.join(d, 'package.json'))
put(os.path.join(W, 'шаблон', 'graphic.html'), os.path.join(d, 'compositions', 'graphic.html'))
meta = os.path.join(d, 'meta.json')
if not os.path.exists(meta):
    now = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z')
    open(meta, 'w').write(json.dumps({'id': name, 'name': name, 'createdAt': now}, ensure_ascii=False))
# рабочие скрипты — в заготовки/ ролика (запускаются оттуда)
for f in ['речь_куски.py', 'склейка_и_звук.py', 'найти.py', 'слова_куска.py', 'собрать_html.py', 'окно.py', 'стоп.py',
          'проверка.py', 'лента.py', 'кусок.py', 'face_track.swift']:
    put(os.path.join(W, f), os.path.join(d, 'заготовки', f), always=True)
ft = os.path.join(W, 'face_track')
if os.path.exists(ft):
    put(ft, os.path.join(d, 'заготовки', 'face_track'), always=True)
    os.chmod(os.path.join(d, 'заготовки', 'face_track'), 0o755)
else:
    print('face_track ещё не собран: bash tools/install.sh соберёт его (или swiftc -O серия/face_track.swift -o серия/face_track)')
print('готово', d)
