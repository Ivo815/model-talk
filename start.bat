@echo off
rem Start Model-Talk (Windows). Quit with Ctrl+C.
cd /d "%~dp0"

if exist .venv\Scripts\python.exe goto pakete
set "PY=py -3"
%PY% -c "import sys; sys.exit(sys.version_info < (3, 13))" 2>nul && goto anlegen
set "PY=python"
%PY% -c "import sys; sys.exit(sys.version_info < (3, 13))" 2>nul && goto anlegen
echo Python 3.13 or newer is missing / fehlt: https://www.python.org/downloads/
goto ende

:anlegen
echo First start, setting up / Erster Start, wird eingerichtet ...
%PY% -m venv .venv || goto ende

:pakete
fc /b requirements.txt .venv\requirements.installiert >nul 2>&1 && goto starten
echo Installing packages / Pakete werden installiert ...
.venv\Scripts\python.exe -m pip install --quiet --disable-pip-version-check -r requirements.txt || goto ende
copy /y requirements.txt .venv\requirements.installiert >nul

:starten
if not exist .env copy .env.example .env >nul
.venv\Scripts\python.exe -m runde.web.server --oeffnen %*

:ende
pause
