#!/bin/bash
# Model-Talk starten (macOS und Linux). Beenden mit Ctrl+C.
cd "$(dirname "$0")" || exit 1

fehler() { echo; echo "$1"; echo; read -r -p "Enter schliesst das Fenster. "; exit 1; }

if [ ! -x .venv/bin/python ]; then
  PY=""
  for kandidat in python3.13 python3.14 python3 /opt/homebrew/bin/python3 /usr/local/bin/python3; do
    if "$kandidat" -c 'import sys; sys.exit(sys.version_info < (3, 13))' 2>/dev/null; then PY="$kandidat"; break; fi
  done
  [ -n "$PY" ] || fehler "Python 3.13 oder neuer fehlt. Installieren von https://www.python.org/downloads/"
  echo "Erster Start: Umgebung wird eingerichtet ..."
  "$PY" -m venv .venv || fehler "Die Umgebung liess sich nicht anlegen."
fi

if ! cmp -s requirements.txt .venv/requirements.installiert; then
  echo "Pakete werden installiert ..."
  .venv/bin/python -m pip install --quiet --disable-pip-version-check -r requirements.txt \
    || fehler "Installation fehlgeschlagen. Besteht eine Internetverbindung?"
  cp requirements.txt .venv/requirements.installiert
fi

[ -f .env ] || cp .env.example .env

.venv/bin/python -m runde.web.server --oeffnen "$@" || fehler "Der Server ist nicht gestartet. Läuft er schon in einem anderen Fenster?"
