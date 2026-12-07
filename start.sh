#!/bin/sh
# Pornește serverul (port 8787) și simulatorul (port 5173). Ctrl+C oprește tot.
cd "$(dirname "$0")"
(cd server && PYTHONPATH=. uv run uvicorn app.main:app --host 0.0.0.0 --port 8787) &
API=$!
trap 'kill $API 2>/dev/null' EXIT INT TERM
sleep 2
IP=$(ipconfig getifaddr en0 2>/dev/null)
echo ""
echo "  Terminalul:          http://localhost:5173/"
echo "  Aplicația (telefon): http://$IP:5173/app"
echo "  Vocile:              http://localhost:5173/voices"
echo ""
cd sim && npx vite --host 0.0.0.0 --port 5173
