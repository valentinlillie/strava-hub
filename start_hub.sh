#!/usr/bin/env bash
# Lanceur Strava Hub pour Linux

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"
cd "$DIR"

python3 -m pip install -r requirements.txt --quiet 2>/dev/null || python3 -m pip install -r requirements.txt

pkill -f "python3 app.py" 2>/dev/null
fuser -k 5000/tcp 2>/dev/null
sleep 0.5

echo "============================================================"
echo "                   Lancement de Strava Hub"
echo "============================================================"
echo "Interface Web:  http://127.0.0.1:5000"
echo "============================================================"

python3 app.py
