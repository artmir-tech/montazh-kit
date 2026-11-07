# кусок.py <запись> <имя> <старт в секундах или м:сс> <длина в секундах> [ещё четвёрки…] — кусок записи через avconvert (цвет Apple).
# Запускать из заготовки/. Выход: кусок_<запись>_<имя>.mp4. В конце печатает длины.
#
# <запись> — путь к файлу записи (например ../../IMG_E7615.MOV) или короткий номер (7615), если ниже задан ШАБЛОН_ЗАПИСИ.
# avconvert — перевод цвета Apple для съёмки iPhone в HDR (HLG): обычный ffmpeg даёт там тёмную картинку.
# Для обычной (не HDR) записи можно резать и ffmpeg, но этот скрипт работает и с ней.
import os, subprocess, sys

# Под свою серию: где лежат записи и как они называются. {} заменяется номером записи.
# Пример владельца: '/Users/<имя>/Монтаж/проекты/Компас/IMG_E{}.MOV'
ШАБЛОН_ЗАПИСИ = os.environ.get('RECORDING_PATTERN', '')   # или переменная окружения RECORDING_PATTERN


def rec(s):
    if ':' in s:
        m, x = s.split(':'); return int(m) * 60 + float(x)
    return float(s)


def source(f):
    if os.path.exists(f):
        return os.path.abspath(f), os.path.splitext(os.path.basename(f))[0]
    if ШАБЛОН_ЗАПИСИ:
        p = os.path.expanduser(ШАБЛОН_ЗАПИСИ.format(f))
        if os.path.exists(p):
            return p, f
    sys.exit(f'Не нашёл запись «{f}». Дай путь к файлу или задай ШАБЛОН_ЗАПИСИ в начале кусок.py.')


a = sys.argv[1:]
if not a or len(a) % 4:
    sys.exit('Запуск: python3 кусок.py <запись> <имя> <старт> <длина> [ещё четвёрки…]')
for i in range(0, len(a), 4):
    f, n, st, d = a[i:i + 4]; st = rec(st)
    src, short = source(f)
    o = f'кусок_{short}_{n}.mp4'
    r = subprocess.run(['avconvert', '--source', src, '--output', o, '--preset', 'Preset1920x1080', '--start', str(st),
                        '--duration', str(d), '--replace'], capture_output=True, text=True)
    dur = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', o],
                         capture_output=True, text=True).stdout.strip()
    print(o, 'старт', st, 'длина', dur, '' if r.returncode == 0 else r.stdout[-300:] + r.stderr[-300:])
