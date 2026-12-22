#!/bin/bash
# Установка системы монтажа. Запуск из папки системы (куда склонирован репозиторий):
#     bash tools/install.sh
# Один раз, около 3 ГБ и 15–30 минут (зависит от интернета). Повторный запуск безопасен: что уже стоит — пропускается.
# Ключ --без-проверки — не запускать самопроверку в конце.
#
# Что ставится: программы через Homebrew (uv, node, ffmpeg, ffmpeg-full, yt-dlp), чужие скиллы на проверенных
# версиях (их код смотрели), распознавание речи GigaAM, HyperFrames (через Herk Edit Kit), шрифт Montserrat,
# глобальные скиллы HyperFrames для Claude Code, сборка face_track. Платные сервисы и ключи не нужны.
set -euo pipefail
M="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"   # папка системы — там, где лежит этот репозиторий
T="$M/tools"
CHECK=1; [ "${1:-}" = "--без-проверки" ] && CHECK=0
exec > >(tee -a "$T/install.log") 2>&1
step() { echo; echo "=== $(date +%H:%M:%S) $*"; }
stop() { echo; echo "СТОП: $*"; exit 1; }
warn() { echo "ВНИМАНИЕ: $*"; WARN+=("$*"); }
WARN=()
# окружение Python от Intel на Маке с процессором Apple (осталось от старого Homebrew) — убрать в сторону, создать заново
intel_venv() {
  local v="$1"
  if [ "$(uname -m)" = "arm64" ] && [ -x "$v/bin/python" ] && ! file -L "$v/bin/python" | grep -q arm64; then
    mv "$v" "$(dirname "$v")/старые_$(basename "$v")-intel-$(date +%s)"; echo "окружение $v было для Intel — убрал в сторону"
  fi
}

step "0/11 проверяю Мак: папка системы $M"
[ "$(uname)" = "Darwin" ] || stop "система рассчитана на Mac (macOS)."
xcode-select -p >/dev/null 2>&1 || stop "нет инструментов разработчика Apple. Выполни в Терминале: xcode-select --install — дождись окна установки, потом запусти этот скрипт снова."
# Мак на процессоре Apple: брать родной Homebrew (/opt/homebrew), а не старый от Intel (/usr/local, через Rosetta)
if [ "$(uname -m)" = "arm64" ] && [ -x /opt/homebrew/bin/brew ]; then eval "$(/opt/homebrew/bin/brew shellenv)"; fi
if ! command -v brew >/dev/null 2>&1; then
  for b in /opt/homebrew/bin/brew /usr/local/bin/brew; do [ -x "$b" ] && eval "$("$b" shellenv)"; done
fi
command -v brew >/dev/null 2>&1 || stop "нет Homebrew. Поставь одной строкой с сайта https://brew.sh (команда «Install Homebrew»), закрой и открой Терминал и запусти этот скрипт снова."
if [ "$(uname -m)" = "arm64" ] && [ "$(brew --prefix)" = "/usr/local" ]; then
  stop "Мак на процессоре Apple, а Homebrew старый, от Intel (/usr/local): он собирает всё из исходников и падает. Поставь родной Homebrew: в Терминале выполни sudo mkdir -p /opt/homebrew && sudo chown -R \$(whoami):admin /opt/homebrew && git clone https://github.com/Homebrew/brew /opt/homebrew — и запусти этот скрипт снова."
fi
# программы от Intel (/usr/local/bin) не должны перебивать родные
for f in git uv node; do
  p=$(command -v "$f" 2>/dev/null || true)
  if [ -n "$p" ] && [ "$(uname -m)" = "arm64" ] && file -L "$p" | grep -q 'x86_64' && ! file -L "$p" | grep -q arm64; then
    echo "$f ($p) — версия для Intel, ставлю родную"; brew install "$f"; hash -r
  fi
done
FREE_GB=$(df -g "$M" | awk 'NR==2{print $4}')
[ "${FREE_GB:-0}" -ge 6 ] || stop "на диске свободно ${FREE_GB} ГБ, нужно хотя бы 6."
case "$M" in *" "*) warn "в пути к папке системы есть пробел ($M). Работать будет, но лучше держать её в ~/Монтаж.";; esac
echo "ok Mac $(sw_vers -productVersion) $(uname -m), свободно ${FREE_GB} ГБ"

step "1/11 программы через Homebrew"
need=()
for f in git uv node; do command -v "$f" >/dev/null 2>&1 || need+=("$f"); done   # могут стоять не из Homebrew
for f in ffmpeg ffmpeg-full yt-dlp; do brew list --formula "$f" >/dev/null 2>&1 || need+=("$f"); done
if [ ${#need[@]} -gt 0 ]; then echo "ставлю: ${need[*]}"; brew install "${need[@]}"; else echo "всё уже стоит"; fi
NODE_MAJOR=$(node -p 'process.versions.node.split(".")[0]')
[ "$NODE_MAJOR" -ge 22 ] || stop "Node.js версии $NODE_MAJOR, нужна 22 или новее. Выполни: brew upgrade node (или поставь новый Node с nodejs.org) и запусти скрипт снова."
# Полная сборка ffmpeg (субтитры, drawtext, zscale) — первой в PATH через ~/.local/bin; обычный ffmpeg не трогаем
FULL="$(brew --prefix)/opt/ffmpeg-full/bin"
mkdir -p "$HOME/.local/bin"
for b in ffmpeg ffprobe; do
  if [ -L "$HOME/.local/bin/$b" ] && [ ! -e "$HOME/.local/bin/$b" ]; then
    warn "~/.local/bin/$b — битая ссылка, не трогаю (поправить: ln -sfn $FULL/$b ~/.local/bin/$b)"
  elif [ ! -e "$HOME/.local/bin/$b" ]; then
    ln -s "$FULL/$b" "$HOME/.local/bin/$b"; echo "ссылка ~/.local/bin/$b → ffmpeg-full"
  fi
done
case ":$PATH:" in
  *":$HOME/.local/bin:"*) ;;
  *) if ! grep -qs 'HOME/.local/bin' "$HOME/.zshrc"; then
       printf '\n# монтаж: ffmpeg-full и другие свои программы\nexport PATH="$HOME/.local/bin:$PATH"\n' >> "$HOME/.zshrc"
       echo "добавил ~/.local/bin в PATH (строка в ~/.zshrc; действует в новых окнах Терминала)"
     fi
     export PATH="$HOME/.local/bin:$PATH";;
esac
echo "ok git $(git --version | awk '{print $3}'), uv $(uv --version | awk '{print $2}'), node $(node -v), $(ffmpeg -version | head -1 | awk '{print $1,$3}')"

step "2/11 скачиваю чужие скиллы на проверенных версиях"
# fetch <owner/repo> <папка> <проверенный коммит>: скачать и встать ровно на этот коммит,
# даже если в самом репозитории с тех пор что-то поменялось.
fetch() {
  local url="https://github.com/$1" dir="$2" want="$3" head
  head=$(git -C "$dir" rev-parse -q --verify HEAD 2>/dev/null || true)
  if [ "$head" = "$want" ]; then echo "ok $1 ${want:0:7} (уже стоит)"; return; fi
  if [ ! -d "$dir/.git" ]; then
    mkdir -p "$dir"; git -C "$dir" init -q; git -C "$dir" remote add origin "$url"
  fi
  if git -C "$dir" fetch -q --depth 1 origin "$want" 2>/dev/null || git -C "$dir" fetch -q origin 2>/dev/null; then
    if git -C "$dir" -c advice.detachedHead=false checkout -q "$want" 2>/dev/null; then
      echo "ok $1 ${want:0:7}"; return
    fi
  fi
  # проверенного коммита больше нет на GitHub или в папке свои правки — ставим, что есть, и предупреждаем
  if [ -z "$(git -C "$dir" rev-parse -q --verify HEAD 2>/dev/null || true)" ]; then
    git -C "$dir" fetch -q --depth 1 origin HEAD && git -C "$dir" -c advice.detachedHead=false checkout -q FETCH_HEAD
  fi
  warn "$1: не удалось встать на проверенную версию ${want:0:7}, стоит $(git -C "$dir" rev-parse --short HEAD)."
}
fetch browser-use/video-use              "$T/video-use"               43cfc566833548093455c9d4a46bd69913b7e552
fetch kajisho5/ffmpeg-skill              "$T/ffmpeg-skill"            1ce2c186bf1dba96132d87274eee46df4f537e0e
fetch bradautomates/claude-video         "$T/claude-video"            03ceb42f7fa2c4439aca01752118044baabffb8f
fetch iart-ai/b-roll-skills              "$T/b-roll-skills"           a51e34b0a8def533759373733bde1869c21075fb
fetch charlie947/motion-graphics-skills  "$T/motion-graphics-skills"  229022ebca76972e119e36ada23a1648d51665ab
fetch artemnovitckii/claude-editing-skills "$T/claude-editing-skills" beff6b868a8c1bdfad8661bd8a298497e75568a3
fetch yihui-dev/awesome-opus5-5-videos   "$M/идеи/awesome-opus5-5-videos" 92aee2f586ac0715cb3cbcb6384834f98a33383d
fetch nateherkai/herk-edit-kit           "$M/herk-edit-kit"           10511e5af86fc47756ea89803b397422e2d89284

step "3/11 подключаю скиллы к папке системы (.claude/skills, ссылки относительные)"
mkdir -p "$M/.claude/skills" "$M/проекты" "$M/референсы"
cd "$M/.claude/skills"
ln -sfn ../../tools/video-use video-use
ln -sfn ../../tools/ffmpeg-skill ffmpeg-skill
ln -sfn ../../tools/claude-video/skills/watch watch
ln -sfn ../../tools/b-roll-skills/skills/talking-head-b-roll talking-head-b-roll
for s in "$T"/motion-graphics-skills/skills/*/; do n=$(basename "$s"); ln -sfn "../../tools/motion-graphics-skills/skills/$n" "$n"; done
for s in "$T"/claude-editing-skills/skills/*/; do n=$(basename "$s"); ln -sfn "../../tools/claude-editing-skills/skills/$n" "$n"; done
for n in edit-video short-form-edit short-form-video cut-silences cut-mistakes video-storytelling style-library \
         motion-showreel hyperframes-video-beats make-a-video website-to-hyperframes gsap; do
  [ -d "$M/herk-edit-kit/.claude/skills/$n" ] && ln -sfn "../../herk-edit-kit/.claude/skills/$n" "$n"
done
broken=$(find . -maxdepth 1 -type l ! -exec test -e {} \; -print | tr '\n' ' ')
[ -z "$broken" ] || warn "битые ссылки скиллов: $broken"
echo "скиллов в .claude/skills: $(ls -1 | wc -l | tr -d ' ') (ожидается 42)"

step "4/11 GigaAM — распознавание речи на Маке (Python 3.12)"
intel_venv "$T/.venv-gigaam"
[ -x "$T/.venv-gigaam/bin/python" ] || uv venv --quiet --python 3.12 "$T/.venv-gigaam"
uv pip install --quiet --python "$T/.venv-gigaam/bin/python" \
  "gigaam[torch] @ git+https://github.com/salute-developers/GigaAM@7447938d791c4f3e643386ee22c33777004293a5"
"$T/.venv-gigaam/bin/python" -c "import gigaam, torch, numpy; print('gigaam ok, torch', torch.__version__)"

step "5/11 video-use (Python 3.12)"
intel_venv "$T/video-use/.venv"
(cd "$T/video-use" && uv sync --quiet --python 3.12)
"$T/video-use/.venv/bin/python" -c "import librosa, matplotlib, PIL; print('video-use ok')"

step "6/11 Herk Edit Kit и HyperFrames 0.7.109 (npm)"
cd "$M/herk-edit-kit"
if [ "$(node_modules/.bin/hyperframes --version 2>/dev/null || true)" = "0.7.109" ] && [ -f node_modules/.package-lock.json ] && ! [ package-lock.json -nt node_modules/.package-lock.json ]; then
  echo "пакеты Herk уже стоят — не переустанавливаю"
else
  npm ci --no-audit --no-fund
fi
npm run setup
npm test
"$M/herk-edit-kit/node_modules/.bin/hyperframes" --version

step "7/11 готовые стили рилсов (claude-editing-skills, своё окружение kit/.venv)"
CK="$T/claude-editing-skills/kit"
intel_venv "$CK/.venv"
[ -x "$CK/.venv/bin/python" ] || uv venv --quiet --seed --python 3.12 "$CK/.venv"
bash "$CK/setup.sh" --cutout
echo "(ключ Groq не нужен: текст речи для этих стилей делает GigaAM — см. CLAUDE.md, «Распознавание речи»)"
"$CK/.venv/bin/python" -c "import numpy, PIL, onnxruntime; print('kit ok')"

step "8/11 talking-head-b-roll (playwright-core) и watch (yt-dlp)"
cd "$M"
if [ -d node_modules/playwright-core ] && [ -f node_modules/.package-lock.json ] && ! [ package-lock.json -nt node_modules/.package-lock.json ]; then echo "playwright-core уже стоит"; else npm ci --no-audit --no-fund; fi
if [ -d "/Applications/Google Chrome.app" ]; then echo "Chrome есть"; else npx --yes playwright install chromium; fi
python3 "$T/claude-video/skills/watch/scripts/setup.py" --check && echo "watch ok" || warn "watch: проверка не прошла (python3 $T/claude-video/skills/watch/scripts/setup.py --check)"

step "9/11 глобальные скиллы HyperFrames для Claude Code (~/.claude/skills)"
if [ -f "$HOME/.claude/skills/hyperframes/SKILL.md" ]; then
  echo "уже стоят — не трогаю (обновить: cd herk-edit-kit && npx hyperframes skills update)"
else
  npx --yes skills@1.5.13 add heygen-com/hyperframes \
    --skill hyperframes hyperframes-cli hyperframes-registry media-use \
    --global --agent claude-code universal --copy --full-depth --yes
fi
for s in hyperframes hyperframes-cli hyperframes-registry media-use; do
  [ -f "$HOME/.claude/skills/$s/SKILL.md" ] || warn "нет глобального скилла $s"
done

step "10/11 face_track (лицо в кадре), шрифт Montserrat, музыка"
if [ ! -x "$M/серия/face_track" ] || [ "$M/серия/face_track.swift" -nt "$M/серия/face_track" ]; then
  swiftc -O -suppress-warnings "$M/серия/face_track.swift" -o "$M/серия/face_track"
fi
echo "ok face_track собран"
if compgen -G "$HOME/Library/Fonts/Montserrat*" >/dev/null || compgen -G "/Library/Fonts/Montserrat*" >/dev/null; then
  echo "Montserrat уже есть"
else
  mkdir -p "$HOME/Library/Fonts"
  cp "$M/серия/шрифты/Montserrat-VariableFont_wght.ttf" "$HOME/Library/Fonts/" && echo "Montserrat поставлен в ~/Library/Fonts"
fi
LOOP="/Library/Audio/Apple Loops/Apple/01 Hip Hop/Stealth Synth Pad.caf"
if [ -f "$LOOP" ]; then echo "музыкальная подложка есть: Stealth Synth Pad"
else warn "нет Apple Loop «Stealth Synth Pad» для музыки (серия/музыка.py). Поставь GarageBand из App Store, открой его и дай скачать библиотеку звуков. Без этого всё остальное работает."; fi

step "11/11 самопроверка"
if [ "$CHECK" = 1 ]; then
  bash "$T/selftest/самопроверка.sh" || warn "самопроверка не прошла — смотри выше"
else
  echo "пропущена (--без-проверки). Запустить позже: bash tools/selftest/самопроверка.sh"
fi

echo
du -sh "$M" 2>/dev/null || true
if [ ${#WARN[@]} -gt 0 ]; then
  echo "ГОТОВО, но есть замечания:"; for w in "${WARN[@]}"; do echo "  — $w"; done
else
  echo "ГОТОВО: всё поставлено и проверено."
fi
echo "Дальше: открой Claude Code в папке $M и напиши, что хочешь смонтировать."
echo "INSTALL DONE"
