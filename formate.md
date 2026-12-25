# Antwortformate

Ergänzt das Regelwerk um die Phasen, für die es kein Format vorgibt. Das Programm hängt jeweils nur den passenden Abschnitt an. Das Format für Diskussionsbeiträge und für die Wortvergabe steht im Regelwerk.

## rueckfragen

Antworte nur mit JSON. Höchstens zwei Fragen, bei Klarheit eine leere Liste.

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

Fasse die Rückfragen zusammen. Antworte nur mit JSON, höchstens fünf Fragen.

```json
{"fragen": ["..."]}
```

## annahmen

Formuliere zu jeder unbeantworteten Frage eine Annahme, in derselben Reihenfolge. Antworte nur mit JSON.

```json
{"annahmen": ["..."]}
```

## leitung

Entscheide den nächsten Schritt. Antworte nur mit JSON im Antwortformat der Leitung (Teil C).

## bericht

Schreib jetzt den Schlussbericht als Fliesstext, ohne JSON.
