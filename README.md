# Model-Talk

Mehrere Sprachmodelle verschiedener Anbieter diskutieren über deine Frage, du liest live mit: wie sie argumentieren, wann sie ihre Meinung ändern und warum.

*Model-Talk is a local web app in which several language models discuss your question while you follow live. The interface is available in German and English; the models currently discuss in German. You need your own OpenRouter API key. See “Help” inside the app.*

## Was du brauchst

- Einen Mac, Windows- oder Linux-Rechner. Entwickelt und getestet auf macOS; Windows und Linux sind noch nicht erprobt.
- [Python](https://www.python.org/downloads/) 3.13 oder neuer. Unter Windows bei der Installation «Add python.exe to PATH» ankreuzen.
- Für echte Gespräche einen Schlüssel und Guthaben bei [OpenRouter](https://openrouter.ai). Zum Ausprobieren gibt es eine Simulation ohne Kosten.

## Installieren und starten

1. Auf der GitHub-Seite «Code», dann «Download ZIP» wählen und die Datei entpacken.
2. Im entpackten Ordner doppelklicken:
   - macOS: `start.command`
   - Windows: `start.bat`
   - Linux: im Terminal `./start.command`
3. Der Browser öffnet sich mit der App unter http://127.0.0.1:8765.

Beim ersten Start richtet die Datei alles ein, das braucht eine Internetverbindung und dauert einen Moment. Das Fenster offen lassen; beenden mit Ctrl+C.

Weil die Datei aus dem Internet stammt, warnt das Betriebssystem beim ersten Mal. macOS: in den Systemeinstellungen unter «Datenschutz & Sicherheit» auf «Dennoch öffnen» klicken. Windows: «Weitere Informationen», dann «Trotzdem ausführen». Wenn du unsicher bist, lies die Startdatei vorher in einem Texteditor, sie ist kurz.

## OpenRouter-Schlüssel eintragen

1. Bei OpenRouter ein Konto anlegen, [Guthaben aufladen](https://openrouter.ai/settings/credits) und unter [Keys](https://openrouter.ai/settings/keys) einen Schlüssel erstellen. Ein Limit auf dem Schlüssel ist eine sinnvolle zweite Sicherung.
2. Nach dem ersten Start liegt im Ordner die Datei `.env`. Mit einem Texteditor öffnen, den Schlüssel hinter `OPENROUTER_API_KEY=` einfügen und speichern. Der Finder zeigt die Datei erst nach Cmd+Shift+Punkt.
3. Die App neu starten.

Gib die Datei `.env` niemandem weiter.

## Kosten und Daten

Jeder Beitrag ist ein bezahlter Aufruf bei OpenRouter. Vor dem Start nennt die App die geschätzten Kosten und fragt nach, und eine Kostengrenze je Gespräch (anfangs 3 USD) stoppt es rechtzeitig. Zur Orientierung aus eigenen Läufen: ein kurzes Gespräch mit günstigen Modellen rund 0.01 USD, ein langes mit teurer Leitung über 3 USD.

Auftrag, Kontext, Dateitexte und alle Beiträge gehen an die Anbieter der gewählten Modelle. Voreingestellt kommen nur Anbieter zum Zug, die Eingaben nicht speichern. Gespräche liegen auf deinem Rechner im Ordner `daten`. Die App nimmt nur Anfragen von diesem Rechner an und ist nicht dafür gebaut, auf einem Server für andere zu laufen.

## Bedienung

Oben liegen vier Reiter: «Neues Gespräch», «Einstellungen», «Verlauf» und «Hilfe». Die Hilfe erklärt den Ablauf.

- **Mitlesen:** «Notizen und Sicherheitsverlauf anzeigen» zeigt, was die Modelle verdeckt notieren. Die Sicherheit ist eine Selbstauskunft der Modelle.
- **Eingreifen:** Einwurf, Pause, Fortsetzen, Beenden mit Schlussbericht oder sofort abbrechen.
- **Rollen:** beim Einrichten oder zusammen mit den Antworten auf die Rückfragen vergeben.
- **Dateien:** «Datei einfügen» übernimmt den Text aus PDF-, Text- und Markdown-Dateien in den Kontext (höchstens 10 MB, 200 Seiten).
- **Besetzung merken:** speichert Modelle und Namen für neue Gespräche.
- **Danach:** als PDF oder Markdown speichern, oder mit denselben Einstellungen neu starten, auf Wunsch mit den früheren Rückfragen und vertauschten Rollen.

## Für Entwickler

```bash
python3 -m venv .venv
```

```bash
.venv/bin/pip install -r requirements.txt
```

```bash
.venv/bin/python -m unittest
```

Die Tests rufen nie echte Modelle auf. `konsole.py` führt Gespräche im Terminal (`--help` zeigt die Optionen, ohne `--echt` simuliert). `modellrunde-bauplan-v2_20261225.md` beschreibt, was gebaut wurde; `modellrunde-regelwerk-v1_20261225.md` und `formate.md` sind die Anweisungen an die Modelle und werden zur Laufzeit gelesen.

## Lizenz

[MIT](LICENSE). Kontakt: [www.veith.it](https://www.veith.it)
