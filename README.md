# Model-Talk

Stand: alle vier Bauschritte. Mehrere Sprachmodelle diskutieren über einen Auftrag, du liest live mit.

## Weboberfläche

Einmal einrichten:

```bash
python3 -m venv .venv
```

```bash
.venv/bin/pip install -r requirements.txt
```

Starten, dann http://127.0.0.1:8765 im Browser öffnen:

```bash
.venv/bin/python -m runde.web.server
```

Mit dem Häkchen «Simulation» kostet ein Gespräch nichts. Mit echten Modellen nennt die Oberfläche vor dem Start die geschätzten Kosten und fragt nach. Der Server nimmt nur Anfragen von diesem Rechner an. Beenden mit Ctrl+C; offene Gespräche lassen sich danach unter «Verlauf» fortsetzen.

Oben liegen vier Reiter: «Neues Gespräch», «Einstellungen» (Grenzen und Datenschutz, vom Browser gemerkt), «Verlauf» und «Hilfe».

«Datei einfügen» übernimmt den Text aus PDF-, Text- und Markdown-Dateien in den Kontext (höchstens 10 MB, 200 Seiten). Die Datei selbst wird nicht gespeichert, der Text schon, und er geht an alle beteiligten Anbieter. Nach einem Update einmal `.venv/bin/pip install -r requirements.txt` ausführen.

«Besetzung merken» speichert die Plätze mit Namen und Modell samt Leitung. Neue Gespräche beginnen damit, bis du die gemerkte Besetzung löschst. Rollen gehören nicht dazu.

Oben rechts wechselst du zwischen Deutsch und Englisch. Übersetzt wird nur die Oberfläche. Die Modelle richten sich weiter nach dem deutschen Regelwerk, und der Markdown-Export bleibt deutsch.

Rollen vergibst du im Feld «Rollen» beim Einrichten oder zusammen mit den Antworten auf die Rückfragen. Sie stehen neben dem Namen.

«Als PDF speichern» öffnet den Druckdialog des Browsers; dort «Als PDF speichern» wählen. Gedruckt wird, was auf der Seite steht, also die Notizen nur, wenn sie eingeblendet sind.

## Mitlesen und auswerten

Die verdeckten Notizen sind anfangs ausgeblendet. «Notizen und Sicherheitsverlauf anzeigen» blendet beides ein; der Knopf «Notiz» öffnet eine einzelne. Die Sicherheit ist eine Selbstauskunft der Modelle.

Frühere Gespräche stehen unter «Verlauf». Jedes lässt sich als Markdown exportieren (mit Notizen, wenn sie gerade eingeblendet sind) und mit denselben Einstellungen neu starten. «Rollen um einen Platz weitergeben» tauscht dabei die Rollen unter den Modellen. Die früheren Rückfragen samt Antworten werden übernommen, solange das Häkchen gesetzt ist; wenn du Auftrag oder Kontext änderst, nimm es besser weg. Es gilt das aktuelle Regelwerk.

## Konsole

Ohne `--echt` sind die Modelle simuliert: kein Netzzugriff, keine Kosten, die angezeigten Beträge sind erfunden. Sie reden aus festen Textbausteinen und gehen nicht auf den Inhalt ein. Dafür genügt Python 3.13.

## Echte Modelle

Nach dem Einrichten `.env.example` als `.env` speichern und dort den OpenRouter-Schlüssel eintragen. Ein Guthabenlimit auf dem Schlüssel (in den Einstellungen bei OpenRouter) ist eine sinnvolle zweite Sicherung.

Modelle und Preise anzeigen (kostenlos):

```bash
.venv/bin/python konsole.py --modelle-liste gpt
```

Ein kurzes Gespräch. Vor dem ersten bezahlten Aufruf nennt das Programm die geschätzten Kosten und fragt nach:

```bash
.venv/bin/python konsole.py --echt --modelle openai/gpt-6-luna,google/gemini-3.1-flash-lite,mistralai/mistral-small-2603 --leitung anthropic/claude-haiku-5.5 --beitraege 3 --min-beitraege 2 --kostengrenze 0.25 --notizen
```

Standardmässig kommen nur Anbieter zum Zug, die Eingaben nicht speichern. Kein Anbieter darf teurer sein als der Preis in der Modellliste.

## Simuliert ausprobieren

Ein ganzes Gespräch, mit verdeckten Notizen:

```bash
python3 konsole.py --notizen
```

Nach jedem Beitrag anhalten und eingreifen (Einwurf, Pause, Beenden, Abbrechen):

```bash
python3 konsole.py --schritt
```

Rollen von der Leitung vorschlagen lassen, sechs Diskutierende:

```bash
python3 konsole.py --rollen vorschlagen --diskutierende 6
```

Kostengrenze auslösen (simulierte Beträge):

```bash
python3 konsole.py --kostengrenze 0.04
```

Ein pausiertes oder unterbrochenes Gespräch weiterführen (Nummer aus der Kopfzeile):

```bash
python3 konsole.py --fortsetzen 1
```

## Tests

```bash
.venv/bin/python -m unittest
```

Die Tests rufen nie echte Modelle auf. Ohne `.venv` werden die Tests der OpenRouter-Anbindung übersprungen.
