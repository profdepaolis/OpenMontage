#!/usr/bin/env bash
# Anteprima di KORA in un ambiente effimero (sandbox): porta 8040, host 0.0.0.0.
# Non tocca kora_data/ e non modifica l'app: prepara solo l'ambiente e avvia il server.
#
#   ./tools/preview_locale.sh            # porta 8040
#   KORA_PORT=8041 ./tools/preview_locale.sh
#
# Serve perché in un sandbox nuovo mancano uvicorn, ffmpeg/ffprobe (qui sostituiti da
# PyAV per l'analisi e dal binario di imageio-ffmpeg per la codifica) e il server deve
# accettare l'origine della preview (*.e2b.app) altrimenti il browser riceve 403.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 1

PORT="${KORA_PORT:-8040}"
PY=".venv/bin/python"

if [ ! -x "$PY" ]; then
  echo "· creo l'ambiente .venv"
  python3 -m venv .venv || exit 1
fi

echo "· installo le dipendenze di runtime"
.venv/bin/pip install -q --upgrade pip >/dev/null 2>&1
.venv/bin/pip install -q \
  fastapi uvicorn pydantic pyyaml jsonschema python-dotenv python-multipart \
  requests Pillow numpy soundfile httpx pytest av imageio-ffmpeg || exit 1

# ffmpeg: binario statico dentro il wheel di imageio-ffmpeg, esposto in .venv/bin
if [ ! -x ".venv/bin/ffmpeg" ]; then
  FFMPEG_BIN="$("$PY" -c 'import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())' 2>/dev/null)"
  [ -n "$FFMPEG_BIN" ] && ln -sf "$FFMPEG_BIN" .venv/bin/ffmpeg
fi

if [ ! -f "kora_studio/frontend/out/index.html" ]; then
  echo "KO  interfaccia compilata assente: kora_studio/frontend/out/index.html"
  exit 1
fi

echo "· controlli rapidi"
"$PY" - <<'PY' || exit 1
from kora_studio.api.app import app
from kora_studio.media_tools import find_ffmpeg
print("  app:", app.version, "· ffmpeg:", find_ffmpeg())
PY

echo "· avvio su 0.0.0.0:${PORT} (preview)"
KORA_HOST=0.0.0.0 \
KORA_PORT="$PORT" \
KORA_TRUSTED_HOST_SUFFIXES="${KORA_TRUSTED_HOST_SUFFIXES:-.e2b.app}" \
exec ./start.sh
