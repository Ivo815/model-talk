#!/bin/bash
# Start Model-Talk (macOS and Linux). Quit with Ctrl+C.
cd "$(dirname "$0")" || exit 1

fehler() { echo; echo "$1"; echo; read -r -p "Press Enter to close / Enter schliesst das Fenster. "; exit 1; }

if [ ! -x .venv/bin/python ]; then
  PY=""
  for kandidat in python3.13 python3.14 python3 /opt/homebrew/bin/python3 /usr/local/bin/python3; do
    if "$kandidat" -c 'import sys; sys.exit(sys.version_info < (3, 13))' 2>/dev/null; then PY="$kandidat"; break; fi
  done
  [ -n "$PY" ] || fehler "Python 3.13 or newer is missing / fehlt: https://www.python.org/downloads/"
  echo "First start, setting up / Erster Start, wird eingerichtet ..."
  "$PY" -m venv .venv || fehler "Setup failed / Die Umgebung liess sich nicht anlegen."
fi

if ! cmp -s requirements.txt .venv/requirements.installiert; then
  echo "Installing packages / Pakete werden installiert ..."
  .venv/bin/python -m pip install --quiet --disable-pip-version-check -r requirements.txt \
    || fehler "Installation failed. Internet connection? / Installation fehlgeschlagen."
  cp requirements.txt .venv/requirements.installiert
fi

[ -f .env ] || cp .env.example .env

.venv/bin/python -m runde.web.server --oeffnen "$@" || fehler "Server did not start. Already running? / Server nicht gestartet. Läuft er schon?"
