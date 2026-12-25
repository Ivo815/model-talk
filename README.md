# Modell-Talk

Stand: Schritt 1 von 4. Der Ablauf läuft im Terminal mit simulierten Modellen. Es gibt keinen Netzzugriff und keine Kosten; die angezeigten Beträge sind erfunden. Die simulierten Modelle reden aus festen Textbausteinen und gehen nicht auf den Inhalt ein.

Voraussetzung ist Python 3.13, weitere Pakete braucht es noch nicht.

## Ausprobieren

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
python3 -m unittest
```
