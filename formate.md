# Antwortformate

Ergänzt das Regelwerk um die Phasen, für die es kein Format vorgibt. Das Programm hängt jeweils nur den passenden Abschnitt an. Das Format für Diskussionsbeiträge und für die Wortvergabe steht im Regelwerk.

## rueckfragen

Antworte nur mit JSON. Höchstens zwei Fragen. Prüf zuerst, was du über den Auftraggeber und sein Anliegen nicht weisst. Fehlt eine Angabe, die deine Einschätzung wesentlich ändern würde, etwa Ort, Alter, Zeitraum, Ziel oder Mittel, dann frag danach, statt sie selbst anzunehmen. Eine leere Liste ist nur richtig, wenn nichts Wesentliches fehlt. Frag nicht nach Rollen: Die legt der Auftraggeber in eigenen Feldern fest.

```json
{"fragen": ["..."]}
```

## eroeffnung

Dies ist deine Eröffnung. Antworte nur mit JSON im Antwortformat der Diskussion (Teil B). `geaendert` ist false, `ausloeser` leer. Höchstens {max_woerter} Wörter im Beitrag.

## beitrag

Du hast das Wort. Antworte nur mit JSON im Antwortformat der Diskussion (Teil B).

## abstimmung

Antworte nur mit JSON.

```json
{"stimme": "zustimmung | vorbehalt | ablehnung", "begruendung": "höchstens zwei Sätze"}
```

## rollen

Schlag für jeden genannten Teilnehmer eine Rolle vor. Antworte nur mit JSON. Die Schlüssel sind die Namen.

```json
{"rollen": {"Name": "Rolle"}}
```

## buendeln

Fasse die Rückfragen zusammen. Antworte nur mit JSON, höchstens fünf Fragen. Streiche Fragen nach Rollen: Die legt der Auftraggeber in eigenen Feldern fest.

```json
{"fragen": ["..."]}
```

## annahmen

Formuliere zu jeder unbeantworteten Frage eine Annahme, in derselben Reihenfolge. Antworte nur mit JSON.

```json
{"annahmen": ["..."]}
```

## leitung

Entscheide den nächsten Schritt. Antworte nur mit JSON im Antwortformat der Leitung (Teil C). `zwischenfrage` bleibt leer, ausser einer der drei Fälle aus Teil C liegt vor: Ein Argument wurde übergangen, Begriffe werden verschieden gebraucht oder die Runde dreht sich im Kreis.

## bericht

Schreib jetzt den Schlussbericht als Fliesstext, ohne JSON. Beginne direkt mit dem Ergebnis, ohne Vorbemerkung zu deinem Auftrag oder zum Format. Gliedere in kurze Absätze.
