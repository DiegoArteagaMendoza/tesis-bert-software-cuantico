#!/usr/bin/env bash
# Renderiza scripts/vp/render/*.html a PNG en scripts/vp/figuras/ con Chromium headless.
# Requiere: .venv/bin/python scripts/vp/generar_vp.py (antes) y conexión a unpkg.com (bpmn-js).
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
CH="${CHROME:-$(ls -d ~/.cache/ms-playwright/chromium_headless_shell-*/*/ | tail -1)chrome-headless-shell}"
mkdir -p "$AQUI/figuras"
python3 - "$AQUI/render/tamanos.json" <<'EOF' | while read -r nombre w h; do
import json, sys
for k, (w, h) in json.load(open(sys.argv[1])).items():
    print(k, w, h or 860)
EOF
  "$CH" --no-sandbox --hide-scrollbars --force-device-scale-factor=2 --window-size="$w,$h" \
        --virtual-time-budget=15000 --screenshot="$AQUI/figuras/$nombre.png" "file://$AQUI/render/$nombre.html" >/dev/null 2>&1
  echo "figuras/$nombre.png"
done
