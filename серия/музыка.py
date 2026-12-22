# Музыкальная подложка ролика серии (правило — ТЗ_ШАБЛОН.md, 2.7 «Музыкальная подложка»).
# Последний шаг финала, когда картинка принята: видео не перекодируется, меняется только звук.
#
# Запуск из папки системы (одна строка):
#   tools/.venv-gigaam/bin/python -I серия/музыка.py <папка ролика> [--проба] [--заново]
#
# Нужен трек LOOP (ниже). По умолчанию — Apple Loop «Stealth Synth Pad» из GarageBand: он есть, если на Маке стоит
# GarageBand и скачана его библиотека звуков. Можно поставить любой свой трек-петлю (wav, aif, caf, m4a): поменять LOOP
# или задать переменную окружения MUSIC_LOOP=<путь к треку> перед командой. Права на трек — на тебе (Apple Loops разрешено использовать в своих роликах).
#
# Берёт   renders/финал.mp4 (голос) и renders/финал_посмотреть_на_телефоне.mp4 (картинка для телефона);
#         заготовки/запикано.json — если есть, тон запикивания считается речью;
#         заготовки/музыка_правка.json — необязательно, ручная поправка разметки, секунды ролика:
#             {"речь": [[от, до], ...], "пауза": [[от, до], ...]}
# Делает  renders/финал.mp4 → renders/финал_без_музыки.mp4,
#         renders/финал_посмотреть_на_телефоне.mp4 → renders/финал_без_музыки_посмотреть_на_телефоне.mp4
#         (переименование, ничего не удаляется), и пишет новые:
#         финал.mp4 — видеопоток прежнего финала копией + голос с музыкой (aac 192k);
#         финал_посмотреть_на_телефоне.mp4 — видеопоток прежней копии для телефона + звук нового финала, оба копией.
# Пишет   заготовки/музыка/: голос.wav, подложка.wav (луп без уровня), музыка.wav, смесь.wav,
#         голос.json и смесь.json (GigaAM), замеры.json, проверка.txt, для_отчёта.md (готовый раздел «Музыка»).
# --проба   всё собрать и проверить, но renders/ не трогать (новые файлы остаются в заготовки/музыка/_*.mp4).
# --заново  повторная сборка: голос берётся из финал_без_музыки.mp4, финал с музыкой перезаписывается.
import sys, os, json, re, subprocess, difflib, datetime, shutil
import numpy as np

# ---- под свою машину и вкус ----
LOOP = os.environ.get('MUSIC_LOOP', '/Library/Audio/Apple Loops/Apple/01 Hip Hop/Stealth Synth Pad.caf')
SYS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # папка системы (где tools/ и серия/)


def _ffmpeg(name):
    # обычный ffmpeg из Homebrew, а не ffmpeg-full из ~/.local/bin: тот пишет пустые wav при вырезании
    for d in ('/opt/homebrew/bin', '/usr/local/bin'):
        if os.path.exists(os.path.join(d, name)):
            return os.path.join(d, name)
    return shutil.which(name) or name

FF = _ffmpeg('ffmpeg')
FP = _ffmpeg('ffprobe')
GA = [os.path.join(SYS, 'tools', '.venv-gigaam', 'bin', 'python'), os.path.join(SYS, 'tools', 'gigaam_words.py')]
GA_ENV = dict(os.environ, PATH=os.path.dirname(FF) + ':' + os.environ.get('PATH', ''))   # распознаванию — тот же ffmpeg
SR = 48000
RESTS = float(os.environ.get('MUSIC_RESTS', 0))      # ритмичный трек с паузами между аккордами: MUSIC_RESTS=0.4; для ровного фона 0
XFADE = 1.5            # стыки лупа: S-кроссфейд (hsin), с
HIGHPASS = 120         # срез низа у музыки, Гц (голос не трогаем)
FADE_IN = 1.5          # вход музыки (половина синуса), с
END_FADE = 0.4         # конец: музыка гаснет за 0,4 с после последнего звука голоса, не позже конца картинки
DUCK = float(os.environ.get('MUSIC_DUCK', -15))      # тише/громче на один ролик: MUSIC_DUCK=-22 перед командой
PAUSE = DUCK + 7.0          # уровень музыки к интегральной громкости голоса: под речью / в паузах, дБ
# паузы — по звуку голоса: полоса 180–4000 Гц, окна 10 мс, порог на 18 дБ ниже типичной речи
BELOW = 18
HOLE, BLIP = 0.15, 0.06    # дыры короче 0,15 с — речь; всплески короче 0,06 с — не речь
MIN_GAP = 0.9              # паузы короче — речь: музыка в них не двигается
HOLD, REL = 0.10, 0.50     # после речи: ждать 0,1 с, подъём 0,5 с
PRE, ATT = 0.05, 0.20      # перед речью: спад 0,2 с, кончается за 0,05 с до слова
PEAK_DB = -1.3             # потолок суммы по отсчётам: под пиками голоса уступает только музыка, лимитера нет
TOL = 1.0                  # допуск замеров уровня музыки, дБ
KW = ('biquad=b0=1.53512485958697:b1=-2.69169618940638:b2=1.19839281085285:a0=1:a1=-1.69065929318241:a2=0.73248077421585:precision=f64,'
      'biquad=b0=1:b1=-2:b2=1:a0=1:a1=-1.99004745483398:a2=0.99007225036621:precision=f64')   # K-фильтр BS.1770, 48 кГц


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, check=True, **kw)


def read(path, ch=2, af=None):
    cmd = [FF, '-v', 'error', '-i', path] + (['-af', af] if af else []) + ['-ac', str(ch), '-ar', str(SR), '-f', 'f32le', '-']
    return np.frombuffer(run(cmd).stdout, dtype=np.float32).reshape(-1, ch).astype(np.float64)


def write(path, x):
    subprocess.run([FF, '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', str(x.shape[1]), '-i', '-',
                    '-c:a', 'pcm_s24le', path], input=x.astype(np.float32).tobytes(), check=True)


def ebur(path):
    r = subprocess.run([FF, '-hide_banner', '-nostats', '-i', path, '-vn', '-af', 'ebur128=peak=true', '-f', 'null', '-'],
                       capture_output=True, text=True).stderr
    r = r[r.rfind('Summary:'):]
    # пик — с 4-кратной передискретизацией и двумя знаками (сводка ebur128 округляет до 0,1)
    p = subprocess.run([FF, '-hide_banner', '-nostats', '-i', path, '-vn', '-af',
                        'aresample=192000,astats=metadata=0:measure_overall=Peak_level:measure_perchannel=none', '-f', 'null', '-'],
                       capture_output=True, text=True).stderr
    return dict(I=float(re.search(r'I:\s+(-?[\d.]+) LUFS', r).group(1)), LRA=float(re.search(r'LRA:\s+(-?[\d.]+) LU', r).group(1)),
                TP=round(float(re.findall(r'Peak level dB:\s*(-?[\d.]+)', p)[-1]), 2))


def lufs(y):
    """Громкость куска K-взвешенного сигнала (как M/S в EBU R128, только на любом отрезке)."""
    if len(y) == 0:
        return float('nan')
    return float(-0.691 + 10 * np.log10((y ** 2).mean(0).sum() + 1e-20))


def runs(a):
    out, i = [], 0
    while i < len(a):
        j = i
        while j < len(a) and a[j] == a[i]:
            j += 1
        out.append((bool(a[i]), i, j))
        i = j
    return out


def probe(path):
    r = json.loads(run([FP, '-v', 'error', '-show_entries', 'format=duration,size:stream=codec_type,duration', '-of', 'json', path]).stdout)
    st = {s['codec_type']: float(s.get('duration', 'nan')) for s in r['streams']}
    return dict(dur=float(r['format']['duration']), size=int(r['format']['size']), v=st.get('video'), a=st.get('audio'))


def md5(path, sel):
    return run([FF, '-v', 'error', '-i', path, '-map', sel, '-c', 'copy', '-f', 'md5', '-']).stdout.decode().strip()


def faststart(path):
    with open(path, 'rb') as f:
        while True:
            h = f.read(8)
            if len(h) < 8:
                return False
            size, typ = int.from_bytes(h[:4], 'big'), h[4:8]
            if typ == b'moov':
                return True
            if typ == b'mdat':
                return False
            if size == 1:
                size = int.from_bytes(f.read(8), 'big') - 8
            f.seek(size - 8, 1)


def speech_mask(voice_wav, n, beeps, word_starts, fix):
    """Речь по звуку (+ начала слов GigaAM, тон запикивания, ручная правка) на сетке 10 мс."""
    sr = 16000
    x = np.frombuffer(run([FF, '-v', 'error', '-i', voice_wav, '-af', 'pan=mono|c0=c0,highpass=f=180,lowpass=f=4000',
                           '-ar', str(sr), '-f', 'f32le', '-']).stdout, dtype=np.float32)
    hop = sr // 100
    m = len(x) // hop
    db = 10 * np.log10((x[:m * hop].reshape(m, hop).astype(np.float64) ** 2).mean(1) + 1e-12)
    db = np.convolve(db, np.ones(3) / 3, 'same')
    lvl = np.percentile(db[db > np.percentile(db, 30)], 60)
    act = np.concatenate([db > lvl - BELOW, np.zeros(max(0, n - m), bool)])[:n]
    for a, b in beeps:
        act[int(a * 100):int(b * 100) + 1] = True
    for s in word_starts:   # тихие согласные в начале слова звук может пропустить
        act[max(0, int((s - 0.05) * 100)):int((s + 0.15) * 100) + 1] = True
    for v, i, j in runs(act):
        if not v and j - i < HOLE * 100 and i > 0 and j < n:
            act[i:j] = True
    for v, i, j in runs(act):
        if v and j - i < BLIP * 100:
            act[i:j] = False
    for v, i, j in runs(act):
        if not v and j - i < MIN_GAP * 100 and i > 0 and j < n:
            act[i:j] = True
    for a, b in fix.get('речь', []):
        act[int(a * 100):int(b * 100) + 1] = True
    for a, b in fix.get('пауза', []):
        act[int(a * 100):int(b * 100) + 1] = False
    return act, float(lvl)


def envelope(act):
    """Вес паузы 0..1 на сетке 10 мс: 0 — уровень «под речью», 1 — «в паузе». После последнего слова не поднимается."""
    n = len(act)
    t = np.arange(n) / 100
    last_end, next_start = np.full(n, -1e9), np.full(n, 1e9)
    e = -1e9
    for i in range(n):
        if act[i]:
            e = (i + 1) / 100
        last_end[i] = e
    s = 1e9
    for i in range(n - 1, -1, -1):
        if act[i]:
            s = i / 100
        next_start[i] = s
    sm = lambda z: 0.5 - 0.5 * np.cos(np.pi * np.clip(z, 0, 1))
    w = np.minimum(sm((t - last_end - HOLD) / REL), sm((next_start - t - PRE) / ATT))
    w[act] = 0
    idx = np.nonzero(act)[0]
    v0, v1 = (idx[0] / 100, (idx[-1] + 1) / 100) if len(idx) else (0.0, n / 100)
    w[t >= v1] = 0
    return w, v0, v1


def peak_guard(v, m, ceil):
    """Множитель музыки 0..1: где голос + музыка выше потолка, музыка на миг уступает (блоки 1 мс, удержание ±5 мс,
    возврат 50 мс). Голос не меняется."""
    s = v + m
    need = np.ones_like(m)
    over = (np.abs(s) > ceil) & (np.sign(v) == np.sign(m))
    room = np.clip(ceil - np.abs(v), 0, None)
    need[over] = np.clip(room[over] / (np.abs(m[over]) + 1e-12), 0, 1)
    need = need.min(1)
    blk = SR // 1000
    nb = int(np.ceil(len(need) / blk))
    pad = np.ones(nb * blk)
    pad[:len(need)] = need
    gb = pad.reshape(nb, blk).min(1)
    if gb.min() >= 1:
        return np.ones(len(need)), 0, 0
    held = np.array([gb[max(0, i - 5):i + 6].min() for i in range(nb)])
    rel, g = np.exp(-1 / 50), 1.0
    out = np.empty(nb)
    for i in range(nb):
        g = held[i] if held[i] < g else held[i] + (g - held[i]) * rel
        out[i] = g
    return np.repeat(out, blk)[:len(need)], int((out < 0.891).sum()), int((out < 0.5).sum())


def words_of(path):
    return [w for w in json.load(open(path))['words'] if w.get('type') == 'word']


def norm(ws):
    out = []
    for w in ws:
        x = re.sub(r'[^\w-]', '', w['text'].lower().replace('ё', 'е')).strip('-')
        if x:
            out.append(x)
    return out


def ru(x, d=1):
    return f'{x:.{d}f}'.replace('.', ',').replace('-', '−')


def mb(n):
    return ru(n / 1e6, 1) + ' МБ'


def main(folder, trial=False, again=False):
    if not os.path.exists(LOOP):
        sys.exit(f'Нет музыкального трека: {LOOP}\n'
                 'Это Apple Loop из GarageBand. Поставь GarageBand из App Store, открой его один раз и дай скачать '
                 'библиотеку звуков (GarageBand → Настройки → Звуковая библиотека → Загрузить все доступные звуки). '
                 'Или поставь свой трек: MUSIC_LOOP=<путь к файлу> перед командой, либо поменяй LOOP в начале музыка.py.')
    if not os.path.exists(GA[0]):
        sys.exit(f'Нет GigaAM ({GA[0]}): сначала bash tools/install.sh')
    folder = os.path.abspath(folder)
    name = os.path.basename(folder.rstrip('/'))
    rd, work = os.path.join(folder, 'renders'), os.path.join(folder, 'заготовки', 'музыка')
    os.makedirs(work, exist_ok=True)
    final, phone = os.path.join(rd, 'финал.mp4'), os.path.join(rd, 'финал_посмотреть_на_телефоне.mp4')
    final_nm, phone_nm = os.path.join(rd, 'финал_без_музыки.mp4'), os.path.join(rd, 'финал_без_музыки_посмотреть_на_телефоне.mp4')
    if os.path.exists(final_nm):
        if not (again or trial):
            sys.exit(f'{name}: музыка уже добавлена (есть {final_nm}). Пересобрать: --заново.')
        src_final = final_nm
    else:
        src_final = final
        # защита: финал без музыки — моно на двух каналах; стерео-разница значит, что музыка уже есть
        r = subprocess.run([FF, '-hide_banner', '-nostats', '-i', final, '-vn', '-af',
                            'pan=mono|c0=c0-c1,astats=metadata=0:measure_overall=RMS_level:measure_perchannel=none', '-f', 'null', '-'],
                           capture_output=True, text=True).stderr
        d = float(re.findall(r'RMS level dB:\s*(-?[\d.]+|-inf)', r)[-1].replace('-inf', '-200'))
        if d > -45:
            sys.exit(f'{name}: в финале каналы различаются ({d:.0f} дБ), похоже, музыка уже есть. Остановился.')
    src_phone = phone_nm if os.path.exists(phone_nm) else phone
    for p in (src_final, src_phone):
        if not os.path.exists(p):
            sys.exit(f'{name}: нет {p}')

    # 1) голос (без изменений) и его распознавание
    voice_wav = os.path.join(work, 'голос.wav')
    fresh = not os.path.exists(voice_wav) or os.path.getmtime(voice_wav) < os.path.getmtime(src_final)
    if fresh:
        run([FF, '-v', 'error', '-y', '-i', src_final, '-vn', '-map', '0:a:0', '-c:a', 'pcm_s24le', '-ar', str(SR), voice_wav])
    voice = read(voice_wav)
    n = len(voice)
    dur = n / SR
    ev = ebur(voice_wav)
    vI = ev['I']
    print(f'{name}: голос {dur:.3f} с, {vI} LUFS, пик {ev["TP"]} дБ', flush=True)
    vjson = os.path.join(work, 'голос.json')
    if fresh or not os.path.exists(vjson):
        run(GA + [voice_wav, '--force'], env=GA_ENV)
    vwords = words_of(vjson)

    # 2) подложка: копии лупа с S-кроссфейдом, срез низа, до длины ролика
    loop_wav = os.path.join(work, 'луп_48k.wav')
    run([FF, '-v', 'error', '-y', '-i', LOOP, '-ar', str(SR), '-ac', '2', '-c:a', 'pcm_s24le', loop_wav])
    L = len(read(loop_wav)) / SR
    k = 1
    while L + (k - 1) * (L - XFADE) < dur + 0.5:
        k += 1
    chain, prev = '', '[0:a]'
    for i in range(1, k):
        chain += f'{prev}[{i}:a]acrossfade=d={XFADE}:c1=hsin:c2=hsin[x{i}];'
        prev = f'[x{i}]'
    chain += f'{prev}atrim=0:{dur + 0.01:.6f},asetpts=PTS-STARTPTS,highpass=f={HIGHPASS}:poles=2[bed]'
    bed_wav = os.path.join(work, 'подложка.wav')
    cmd = [FF, '-v', 'error', '-y']
    for i in range(k):
        cmd += ['-i', loop_wav]
    run(cmd + ['-filter_complex', chain, '-map', '[bed]', '-c:a', 'pcm_s24le', bed_wav])
    seams = [j * (L - XFADE) for j in range(1, k) if j * (L - XFADE) < dur]
    bed = read(bed_wav)[:n]
    hole = n - len(bed)
    if hole > 0:
        bed = np.concatenate([bed, np.zeros((hole, 2))])
    Lb = ebur(bed_wav)['I']

    # 3) речь и паузы, кривая уровня
    n10 = int(np.ceil(dur * 100))
    bj = os.path.join(folder, 'заготовки', 'запикано.json')
    beeps = [b['clip'] for b in json.load(open(bj)).get('beeps', [])] if os.path.exists(bj) else []
    fj = os.path.join(folder, 'заготовки', 'музыка_правка.json')
    fix = json.load(open(fj)) if os.path.exists(fj) else {}
    act, slvl = speech_mask(voice_wav, n10, beeps, [w['start'] for w in vwords], fix)
    w10, v0, v1 = envelope(act)
    pauses = [(i / 100, j / 100) for v, i, j in runs(act) if not v and i / 100 > v0 and j / 100 < v1]
    t = np.arange(n) / SR
    tg = np.arange(n10) / 100
    w = np.interp(t, tg, w10)
    lvl = DUCK + (PAUSE - DUCK) * w
    sm = lambda z: 0.5 - 0.5 * np.cos(np.pi * np.clip(z, 0, 1))
    E = min(dur, v1 + END_FADE)
    fade = sm(t / FADE_IN) * sm((E - t) / END_FADE)
    base = bed * (10 ** ((lvl + vI - Lb) / 20) * fade)[:, None]
    print(f'  луп {L:.3f} с ×{k}, стыки {[round(s, 2) for s in seams]}; голос {v0:.2f}–{v1:.2f} с, музыка гаснет к {E:.2f} '
          f'(картинка {dur:.2f}); паузы от {MIN_GAP} с: {[(round(a, 2), round(b, 2)) for a, b in pauses]}', flush=True)

    # 4) смесь и mp4: пик выше −1 дБ после сжатия — потолок для музыки ниже (голос не трогаем)
    ceil_db = max(PEAK_DB, 20 * np.log10(np.abs(voice).max()))
    mus_wav, mix_wav = os.path.join(work, 'музыка.wav'), os.path.join(work, 'смесь.wav')
    tmp_final, tmp_phone = os.path.join(work, '_финал.mp4'), os.path.join(work, '_телефон.mp4')
    for attempt in range(3):
        g, ms1, ms6 = peak_guard(voice, base, 10 ** (ceil_db / 20))
        music = base * g[:, None]
        write(mus_wav, music)
        write(mix_wav, voice + music)
        run([FF, '-v', 'error', '-y', '-i', src_final, '-i', mix_wav, '-map', '0:v:0', '-map', '1:a:0', '-c:v', 'copy',
             '-c:a', 'aac', '-b:a', '192k', '-ac', '2', '-ar', str(SR), '-movflags', '+faststart', tmp_final])
        eo = ebur(tmp_final)
        if eo['TP'] <= -1.0:
            break
        ceil_db -= eo['TP'] + 1.0 + 0.1
    run([FF, '-v', 'error', '-y', '-i', src_phone, '-i', tmp_final, '-map', '0:v:0', '-map', '1:a:0', '-c', 'copy',
         '-movflags', '+faststart', tmp_phone])

    # 5) проверка новых файлов (ещё в заготовки/музыка/) против прежних
    lines, bad, hard = [], [], []
    def ok(cond, text, must=False):
        lines.append(('да   ' if cond else 'НЕТ  ') + text)
        if not cond:
            bad.append(text)
            if must:
                hard.append(text)
    new_final, new_phone, old_final, old_phone = tmp_final, tmp_phone, src_final, src_phone
    pf, pp, of, op = probe(new_final), probe(new_phone), probe(old_final), probe(old_phone)
    ok(abs(pf['dur'] - of['dur']) < 0.002 and abs(pp['dur'] - op['dur']) < 0.002 and abs(pf['v'] - of['v']) < 0.001,
       f'длина: финал {pf["dur"]:.3f} с (было {of["dur"]:.3f}), телефон {pp["dur"]:.3f} (было {op["dur"]:.3f}), звук {pf["a"]:.3f}', True)
    mv = (md5(new_final, '0:v:0'), md5(old_final, '0:v:0'), md5(new_phone, '0:v:0'), md5(old_phone, '0:v:0'))
    ok(mv[0] == mv[1] and mv[2] == mv[3], f'видеопотоки побайтно прежние: финал {mv[0] == mv[1]}, телефон {mv[2] == mv[3]}', True)
    ok(md5(new_final, '0:a:0') == md5(new_phone, '0:a:0'), 'звук телефонной копии = звук финала (копия)', True)
    ok(faststart(new_final) and faststart(new_phone), 'faststart (moov в начале) у обоих файлов', True)
    ok(abs(eo['I'] - (-13)) <= 0.5 and eo['TP'] <= -1.0, f'смесь {eo["I"]} LUFS (голос был {vI}), пик {eo["TP"]} дБ (голос был {ev["TP"]})', True)
    # уровни музыки: K-взвешенная громкость music.wav к интегральной громкости голоса
    mk = read(mus_wav, af=KW)
    full = (w <= 1e-3) & (t > FADE_IN) & (t < E - END_FADE)
    under = lufs(mk[full]) - vI
    stretch = []
    for v, i, j in runs(act):
        a, b = max(i / 100, FADE_IN), min(j / 100, E - END_FADE)
        if v and b - a >= 3.0:
            sel = full[int(a * SR):int(b * SR)]
            stretch.append((round(a, 2), round(b, 2), round(lufs(mk[int(a * SR):int(b * SR)][sel]) - vI, 1)))
    ok(abs(under - DUCK) <= TOL, f'музыка под речью {under:+.1f} дБ к голосу (цель {DUCK:+.0f}), по кускам речи от 3 с: '
       + (f'{min(s[2] for s in stretch):+.1f}…{max(s[2] for s in stretch):+.1f}' if stretch else 'нет таких'))
    w3 = [lufs(mk[s:s + 3 * SR]) - vI for s in range(0, n - 3 * SR, 3 * SR) if full[s:s + 3 * SR].all()]
    if w3:   # сам луп то громче, то тише: это его дыхание, а не ошибка уровня
        lines.append(f'     под речью по окнам 3 с: {min(w3):+.1f}…{max(w3):+.1f} дБ ({len(w3)} окон)')
    bk = read(bed_wav, af=KW)[:n]
    if len(bk) < n:
        bk = np.concatenate([bk, np.zeros((n - len(bk), 2))])
    pz = []
    for a, b in pauses:   # луп сам дышит (±1,5 дБ): отклонение в паузе сверяем с его громкостью в этом месте
        sel = (t >= a) & (t < b) & (w >= 0.98)
        pz.append((a, b, round(lufs(mk[sel]) - vI, 1), round(float(sel.sum()) / SR, 2), round(lufs(bk[sel]) - Lb, 1)))
        ok(abs(pz[-1][2] - PAUSE) <= TOL, f'пауза {a:.2f}–{b:.2f} ({b - a:.2f} с): музыка {pz[-1][2]:+.1f} дБ (цель {PAUSE:+.0f}), '
           f'полный уровень держится {pz[-1][3]:.2f} с; сам луп здесь {pz[-1][4]:+.1f} дБ к своей средней громкости')
    if not pauses:
        lines.append('     пауз от 0,9 с нет: музыка весь ролик на уровне «под речью»')
    lines.append(f'     под пиками голоса музыка тише на 1+ дБ всего {ms1} мс, на 6+ дБ {ms6} мс; потолок {ceil_db:.2f} дБ')
    # подложка: без дыр, ровно на стыках, без щелчков
    win, hop = int(0.4 * SR), int(0.05 * SR)
    st = np.arange(int(1.0 * SR), len(bk) - win, hop)
    M = np.array([lufs(bk[s:s + win]) for s in st])
    cen = (st + win / 2) / SR
    med = np.median(M)
    r100 = np.array([lufs(bk[s:s + SR // 10]) for s in range(0, len(bk) - SR // 10, SR // 10)])
    run_len = longest = 0      # самый длинный провал ниже −12 дБ к середине, в шагах по 0,1 с
    for v in r100:
        run_len = run_len + 1 if v <= med - 12 else 0
        longest = max(longest, run_len)
    ok(hole <= 0 and longest / 10 <= RESTS + 1e-6, f'подложка до конца ролика без дыр: самое тихое место {r100.min() - med:+.1f} дБ к середине, '
       f'самый длинный провал {longest / 10:.1f} с (можно до {RESTS:.1f})', True)
    spread = np.percentile(M, 95) - np.percentile(M, 5)
    seam_dev = [round(float(np.mean(M[(cen >= s) & (cen <= s + XFADE)]) - med), 2) for s in seams if s + XFADE < dur]
    d2 = np.abs(bed[2:] - 2 * bed[1:-1] + bed[:-2]).max(1)
    ref = np.percentile(d2, 99.99)
    clicks = [round(float(d2[max(0, int(p * SR) - 960):int(p * SR) + 960].max() / ref), 2) for s in seams for p in (s, s + XFADE) if p < dur]
    ok(all(abs(d) <= max(0.5, spread / 2) for d in seam_dev) and all(c <= 1.5 for c in clicks),
       f'стыки лупа ({len(seam_dev)}): громкость {seam_dev} дБ к середине (разброс самого лупа 5–95% {spread:.1f} дБ); '
       f'резкость на краях стыков к норме лупа {clicks} (щелчок был бы ≫1)')
    tail = np.abs(music[int(E * SR):]).max() if E < dur else 0.0
    ok(tail < 1e-6 and E <= dur, f'конец: голос до {v1:.2f} с, музыка гаснет за {END_FADE} с к {E:.2f}, картинка до {dur:.2f}')
    # речь не пострадала: GigaAM по смеси против GigaAM по голосу
    run(GA + [mix_wav, '--force'], env=GA_ENV)
    a_, b_ = norm(vwords), norm(words_of(os.path.join(work, 'смесь.json')))
    diffs = [(tag, ' '.join(a_[i1:i2]), ' '.join(b_[j1:j2])) for tag, i1, i2, j1, j2 in
             difflib.SequenceMatcher(a=a_, b=b_, autojunk=False).get_opcodes() if tag != 'equal']
    errs = sum(max(len(x.split()), len(y.split())) for _, x, y in diffs)
    ok(errs <= max(1, len(a_) // 50), f'распознавание смеси = распознавание голоса: {len(a_) - errs} из {len(a_)} слов'
       + (f'; отличия: {diffs}' if diffs else ''), True)

    # 6) на место, только если главное прошло: старые → _без_музыки (mv, ничего не удаляется), новые — в renders/
    placed = not trial and not hard
    if placed:
        if not os.path.exists(final_nm):
            os.rename(final, final_nm)
        if not os.path.exists(phone_nm):
            os.rename(phone, phone_nm)
        os.rename(tmp_final, final)
        os.rename(tmp_phone, phone)
    stamp = datetime.datetime.now().strftime('%d.%m.%Y %H:%M')
    where = 'новые файлы в renders/, прежние — *_без_музыки*' if placed else (
        'проба, renders/ не тронут' if trial else 'renders/ НЕ тронут: главное не прошло, новые файлы в заготовки/музыка/_*.mp4')
    head = f'{name} {stamp} ({where}): ' + ('всё в порядке' if not bad else f'НЕ ПРОШЛО {len(bad)}')
    text = head + '\n' + '\n'.join(lines) + '\n'
    open(os.path.join(work, 'проверка.txt'), 'w').write(text)
    print(text, flush=True)
    rep = dict(name=name, stamp=stamp, trial=trial, voice=dict(I=vI, TP=ev['TP'], start=v0, end=v1), dur=dur, loop=LOOP, loop_len=L,
               copies=k, seams=seams, seam_dev=seam_dev, clicks=clicks, bed_I=Lb, speech_level=slvl, beeps=beeps, fix=fix,
               pauses=pz, under=round(under, 1), stretches=stretch, music_end=E, ceil_db=ceil_db, guard_ms=[ms1, ms6],
               out=dict(I=eo['I'], TP=eo['TP'], LRA=eo['LRA']), sizes=dict(final=pf['size'], phone=pp['size']),
               gigaam=dict(words=len(a_), errors=errs, diffs=diffs), bad=bad)
    json.dump(rep, open(os.path.join(work, 'замеры.json'), 'w'), ensure_ascii=False, indent=1)
    pause_txt = '; '.join(f'{ru(a, 2)}–{ru(b, 2)} с {ru(m_)} дБ (луп здесь {"+" if d_ > 0 else ""}{ru(d_)} дБ к своей середине)'
                          for a, b, m_, _, d_ in pz) if pz else 'пауз от 0,9 с нет'
    sec = (f'## Музыка\n\n'
           f'Добавлена {stamp} скриптом `серия/музыка.py` по ТЗ 2.7: {os.path.splitext(os.path.basename(LOOP))[0]}, '
           f'{DUCK:+.0f} дБ к голосу под речью, {PAUSE:+.0f} дБ в паузах. Видео не перекодировалось, видеопотоки побайтно прежние.\n'
           f'- Замеры: смесь {ru(eo["I"])} LUFS, пик {ru(eo["TP"], 2)} дБ. Музыка к голосу под речью {ru(under)} дБ '
           + (f'(по кускам речи {ru(min(s[2] for s in stretch))}…{ru(max(s[2] for s in stretch))})' if stretch else '')
           + f'; в паузах: {pause_txt}. Пауз от 0,9 с: {len(pz)}.\n'
           f'- Конец: голос до {ru(v1, 2)} с, музыка гаснет к {ru(E, 2)} с, картинка до {ru(dur, 2)} с. '
           f'Стыки лупа: громкость {", ".join(ru(d, 2) for d in seam_dev)} дБ к середине, '
           + ('щелчков нет. ' if all(c <= 1.5 for c in clicks) else 'ЕСТЬ резкость на стыке. ') +
           f'Распознавание смеси против голоса без музыки: совпали {len(a_) - errs} из {len(a_)} слов.\n'
           + (f'- Файлы: `renders/финал.mp4` {mb(pf["size"])}, `renders/финал_посмотреть_на_телефоне.mp4` {mb(pp["size"])}. '
              f'Прежние без музыки лежат рядом: `финал_без_музыки.mp4`, `финал_без_музыки_посмотреть_на_телефоне.mp4`.\n'
              if placed else f'- Файлы в `renders/` не заменены ({where}).\n')
           + (f'- Не прошло: {"; ".join(bad)}.\n' if bad else '')
           + f'- На слух никто не слушал.\n\n'
           + f'остановился на: {"финал с музыкой готов" if placed else "музыка не добавлена, см. заготовки/музыка/проверка.txt"} ({stamp}).\n')
    open(os.path.join(work, 'для_отчёта.md'), 'w').write(sec)
    return rep


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if len(args) != 1:
        sys.exit('Запуск: python -I музыка.py <папка ролика> [--проба] [--заново]')
    main(args[0], trial='--проба' in sys.argv, again='--заново' in sys.argv)
