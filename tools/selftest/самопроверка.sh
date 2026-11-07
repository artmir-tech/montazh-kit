#!/bin/bash
# Самопроверка системы монтажа на маленьком тестовом ролике (голос сделан командой say, 15 с, без людей в кадре).
# Запуск из папки системы:  bash tools/selftest/самопроверка.sh
# Около 2–4 минут; в первый раз дольше: качается модель распознавания GigaAM (~0,5 ГБ) и Chrome для рендера.
# Проверяет по-настоящему: распознавание речи, склейку и звук, сборку ролика серии, проверку и черновой рендер
# HyperFrames, стоп-кадры с кириллицей, face_track, музыкальную подложку (если есть Apple Loop).
# Всё складывается в tools/selftest/результат/ (в репозиторий не попадает). Ничего платного, ключи не нужны.
set -uo pipefail
M="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
S="$M/tools/selftest"
OUT="$S/результат"
GA="$M/tools/.venv-gigaam/bin/python"
HF="$M/herk-edit-kit/node_modules/.bin/hyperframes"
R="$OUT/проверочный_ролик"
LOOP="${MUSIC_LOOP:-/Library/Audio/Apple Loops/Apple/01 Hip Hop/Stealth Synth Pad.caf}"
OK=0; BAD=0; FAILS=()
pass() { echo "  да   $*"; OK=$((OK+1)); }
fail() { echo "  НЕТ  $*"; BAD=$((BAD+1)); FAILS+=("$*"); }
t0=$(date +%s)
mkdir -p "$OUT"

echo "== 1. Распознавание речи GigaAM"
cp "$S/test_take.mp4" "$OUT/test_take.mp4"
if "$GA" "$M/tools/gigaam_words.py" "$OUT/test_take.mp4" --force >"$OUT/gigaam.log" 2>&1 \
   && python3 -c "import json,sys; t=json.load(open(sys.argv[1]))['text'].lower(); sys.exit(0 if 'компас' in t and 'дорогу' in t else 1)" "$OUT/test_take.json"; then
  pass "GigaAM услышал: $(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['text'][:70])" "$OUT/test_take.json")…"
else
  fail "GigaAM: смотри $OUT/gigaam.log"; tail -5 "$OUT/gigaam.log"
fi

echo "== 2. Ролик серии: новый.py → склейка_и_звук.py → собрать_html.py"
python3 "$M/серия/новый.py" "$R" >/dev/null && [ -f "$R/заготовки/склейка_и_звук.py" ] && [ -f "$R/assets/fonts/Montserrat-VariableFont_wght.ttf" ] \
  && pass "новый.py завёл папку ролика" || fail "новый.py"
cp "$S/test_take.mp4" "$R/заготовки/кусок_проба.mp4"
# План речи: первая фраза, повтор «Компас помогает найти дорогу» вырезан, затем последняя фраза
python3 - "$OUT/test_take.json" "$R/заготовки/план_речи.json" <<'EOF'
import json,sys
w=[x for x in json.load(open(sys.argv[1]))['words'] if x['type']=='word']
ends=[i for i,x in enumerate(w) if x['text'].lower().startswith('дорог')]
eto=[i for i,x in enumerate(w) if x['text'].lower().strip('.,!?')=='это']
a0=max(0,w[0]['start']-0.12); a1=w[ends[0]]['end']+0.12
b0=w[eto[-1]]['start']-0.12; b1=w[-1]['end']+0.15
json.dump({"inputs":{"a":{"file":"кусок_проба.mp4","start":0.0}},
           "segments":[{"n":"начало","f":"a","a":round(a0,2),"b":round(a1,2),"mode":"L"},
                       {"n":"конец","f":"a","a":round(b0,2),"b":round(b1,2),"mode":"L"}],
           "beeps":[],"hold":0.3},open(sys.argv[2],'w'),ensure_ascii=False,indent=1)
EOF
if (cd "$R/заготовки" && python3 склейка_и_звук.py >"$OUT/склейка.log" 2>&1) && [ -s "$R/assets/clip.mp4" ] && [ -s "$R/assets/clip_blur.mp4" ]; then
  pass "склейка_и_звук.py: $(grep 'итог' "$OUT/склейка.log" | head -1)"
else
  fail "склейка_и_звук.py: смотри $OUT/склейка.log"; tail -5 "$OUT/склейка.log"
fi
# повтор вырезан: в склеенном ролике «компас» один раз
"$GA" "$M/tools/gigaam_words.py" "$R/assets/clip.mp4" -o "$R/заготовки/clip_слова.json" --force >>"$OUT/gigaam.log" 2>&1
N=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['text'].lower().count('компас'))" "$R/заготовки/clip_слова.json" 2>/dev/null || echo ?)
[ "$N" = "1" ] && pass "склейка убрала повтор (слово «компас» в ролике 1 раз)" || fail "склейка: «компас» в ролике $N раз, ждали 1"
DUR=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['length'])" "$R/заготовки/запикано.json")
python3 - "$R/заготовки/план_экранов.json" "$DUR" <<'EOF'
import json,sys
d=float(sys.argv[2])
json.dump({"duration":d,"mono":"САМОПРОВЕРКА",
  "states":[{"t":round(d*0.35,2),"to":"SMALL","how":"cut","x":-80,"y":870,"s":0.46},
            {"t":round(d*0.62,2),"to":"FULL","how":"move"}],
  "captions":[{"t":0.2,"end":round(d*0.35,2),"text":"Съешь же ещё этих","mark":"ещё","mark_t":0.5},
              {"t":round(d*0.66,2),"end":round(d-0.1,2),"text":"мягких булок — 30 сек","mark":"булок"}],
  "quotes":[{"t":round(d*0.35,2),"end":round(d*0.62,2),"style":"lift",
             "lines":[{"t":round(d*0.35,2),"text":"Компас ищет дорогу","mark":"дорогу"},
                      {"t":round(d*0.45,2),"text":"Ёжик, щука, эхо: 0–9"}]}]},
  open(sys.argv[1],'w'),ensure_ascii=False,indent=1)
EOF
(cd "$R/заготовки" && python3 собрать_html.py >"$OUT/сборка.log" 2>&1) && [ -s "$R/index.html" ] && [ -s "$R/compositions/captions.html" ] \
  && pass "собрать_html.py собрал index.html и подписи" || { fail "собрать_html.py: смотри $OUT/сборка.log"; tail -5 "$OUT/сборка.log"; }

echo "== 3. HyperFrames 0.7.109: проверка, стоп-кадры, черновой рендер"
(cd "$R/заготовки" && python3 проверка.py >"$OUT/check.log" 2>&1)
tail -1 "$OUT/check.log" | grep -q '^ok' && pass "hyperframes check: ошибок нет" || { fail "hyperframes check: смотри $OUT/check.log"; tail -8 "$OUT/check.log"; }
(cd "$R/заготовки" && python3 стоп.py 1 5 >"$OUT/стоп.log" 2>&1)
NS=$(ls "$R/стоп-кадры/"*.jpg 2>/dev/null | wc -l | tr -d ' ')
[ "$NS" -ge 2 ] && pass "стоп-кадры: $R/стоп-кадры/ (посмотри глазами: кириллица Montserrat, не Arial)" || { fail "стоп-кадры: смотри $OUT/стоп.log"; tail -5 "$OUT/стоп.log"; }
if (cd "$R" && "$HF" render --quality draft --fps 30 -o renders/черновик.mp4 >"$OUT/render.log" 2>&1) && [ -s "$R/renders/черновик.mp4" ]; then
  RD=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$R/renders/черновик.mp4")
  python3 -c "import sys; sys.exit(0 if abs(float(sys.argv[1])-float(sys.argv[2]))<0.3 else 1)" "$RD" "$DUR" \
    && pass "черновой рендер: renders/черновик.mp4, $RD с" || fail "рендер: длина $RD с, ждали $DUR"
else
  fail "рендер: смотри $OUT/render.log"; tail -8 "$OUT/render.log"
fi

echo "== 4. face_track (положение лица)"
if (cd "$R/заготовки" && ./face_track ../assets/clip.mp4 > лицо.csv 2>"$OUT/face.log") && head -1 "$R/заготовки/лицо.csv" | grep -q '^t,faces'; then
  pass "face_track работает ($(($(wc -l < "$R/заготовки/лицо.csv")-1)) секунд; в тестовом ролике лица нет — это нормально)"
else
  fail "face_track: смотри $OUT/face.log"
fi

echo "== 5. Музыкальная подложка (серия/музыка.py --проба)"
if [ ! -f "$LOOP" ]; then
  echo "  —    пропущено: нет Apple Loop «Stealth Synth Pad» (GarageBand → библиотека звуков). Остальное от этого не зависит."
elif [ -s "$R/renders/черновик.mp4" ]; then
  cp "$R/renders/черновик.mp4" "$R/renders/финал.mp4"
  ffmpeg -v error -y -i "$R/renders/финал.mp4" -c copy -movflags +faststart "$R/renders/финал_посмотреть_на_телефоне.mp4"
  "$GA" -I "$M/серия/музыка.py" "$R" --проба >"$OUT/музыка.log" 2>&1
  P="$R/заготовки/музыка/проверка.txt"
  if [ -s "$P" ] && ! grep -q '^НЕТ' "$P"; then pass "музыка: $(python3 -c "import sys; print(open(sys.argv[1]).readline().strip()[:90])" "$P")"
  elif [ -s "$P" ]; then fail "музыка: $(grep '^НЕТ' "$P" | head -2 | tr '\n' ' ')"
  else fail "музыка: смотри $OUT/музыка.log"; tail -5 "$OUT/музыка.log"; fi
fi

echo
echo "Самопроверка: прошло $OK, не прошло $BAD, за $(( $(date +%s) - t0 )) с. Результаты: $OUT"
if [ "$BAD" -gt 0 ]; then printf '  не прошло: %s\n' "${FAILS[@]}"; exit 1; fi
echo "САМОПРОВЕРКА ПРОШЛА"
