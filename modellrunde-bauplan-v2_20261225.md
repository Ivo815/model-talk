# Bauplan Modellrunde (Version 2)

Auftrag an Claude Code. Zugehörige Datei: `modellrunde-regelwerk-v1_20261225.md`. Leg beide in denselben Projektordner.

## Ziel

Eine lokale Web-App, in der mehrere Sprachmodelle verschiedener Anbieter selbständig über einen Auftrag diskutieren. Der Benutzer startet, beantwortet Rückfragen und liest danach live mit. Im Vordergrund steht, dass er die Dynamik des Gesprächs verfolgen kann.

Nicht Teil von Version 1: Benutzerkonten, Hosting, Websuche durch die Modelle, Datei-Uploads.

## Auswahl der Modelle

- Jeder Platz am Tisch wird einzeln mit einem Modell besetzt. Mehrere Modelle desselben Anbieters sind erlaubt, ebenso dasselbe Modell auf mehreren Plätzen, auch gleichzeitig als Leitung und als Diskutierender.
- Jeder Platz hat eine eigene Kennung, einen eigenen Namen, eine eigene Rolle und eigene Notizen. Das Programm unterscheidet Teilnehmer nie anhand von Modell oder Anbieter.
- Kommt die Leitung vom selben Anbieter wie ein Teil der Diskutierenden, zeigt die Oberfläche einen Hinweis auf mögliche Bevorzugung. Der Start bleibt möglich.

## Ablauf

1. **Einrichten.** Der Benutzer schreibt Auftrag und Kontext, wählt mindestens zwei Diskutierende und ein Modell für die Leitung und setzt die Grenzen. Die Zahl der Diskutierenden ist frei, Vorgabe ist drei. Ab sechs weist die Oberfläche auf höhere Kosten und längere Gespräche hin.
2. **Rollen.** Drei Möglichkeiten: keine Rollen, selbst vergeben oder von der Leitung vorschlagen lassen und bestätigen.
3. **Rückfragen.** Alle Diskutierenden fragen parallel und unabhängig, höchstens zwei Fragen pro Modell. Die Leitung fasst auf höchstens fünf zusammen. Der Benutzer antwortet oder überspringt. Übersprungene Fragen werden zu sichtbaren Annahmen. Gibt es keine Fragen, entfällt der Schritt.
4. **Eröffnung.** Alle geben parallel ihre erste Position ab, ohne die anderen zu sehen.
5. **Diskussion.** Die Leitung bestimmt den nächsten Sprecher, dieser antwortet, dann ist wieder die Leitung an der Reihe. Ab hier läuft alles ohne den Benutzer.
6. **Abstimmung.** Bei vorgeschlagenem Konsens stimmen alle verdeckt ab. Bei mindestens einer Ablehnung geht es zurück zu Schritt 5.
7. **Schlussbericht** der Leitung.

Zustände: `einrichten`, `rollen`, `rueckfragen`, `eroeffnung`, `diskussion`, `abstimmung`, `beendet`, dazu `pausiert`.

Endgründe: `konsens`, `dissens`, `erschoepft`, `limit`, `abbruch`, `fehler`.

## Regeln, die das Programm durchsetzt

Diese Punkte dürfen nicht vom Verhalten der Modelle abhängen.

- Vorgabewerte: höchstens 8 Diskussionsbeiträge mal Zahl der Diskutierenden (bei drei also 24), mindestens 3 pro Person vor einem Abschluss, 150 Wörter pro Beitrag, Kostengrenze 3 USD. Alles einstellbar.
- Vor jedem Aufruf wird die Kostengrenze geprüft. Ein Rest bleibt für den Schlussbericht reserviert.
- Einen Abschluss vor der Mindestzahl an Beiträgen weist das Programm zurück.
- Niemand spricht zweimal hintereinander. Nennt die Leitung keinen gültigen Namen, spricht, wer am längsten geschwiegen hat.
- Notizen gehen nie an andere Teilnehmer oder an die Leitung. Jedes Modell bekommt nur seine eigene letzte Notiz zurück.
- Konsens gilt erst, wenn alle zustimmen oder zustimmen mit Vorbehalt. Das zählt das Programm, nicht die Leitung.

## Eingreifen

Pausieren, Fortsetzen, Einwurf schreiben, Beenden mit Schlussbericht, sofort abbrechen. Ein Einwurf erscheint im Verlauf als «Auftraggeber» und gilt ab dem nächsten Beitrag.

## Oberfläche

- **Gespräch:** Beiträge mit Name, Rolle und Farbe, live eingeblendet. Zwischenfragen der Leitung optisch abgesetzt.
- **Notizen:** pro Beitrag aufklappbar und global ein- und ausschaltbar. Standard: aus, damit man das Gespräch zuerst unbeeinflusst lesen kann.
- **Verlauf der Sicherheit:** Linie pro Modell über die Beiträge, Positionswechsel markiert mit Auslöser.
- **Statuszeile:** Phase, Beitrag x von y, bisherige Kosten.
- **Archiv:** frühere Gespräche ansehen, als Markdown exportieren, mit denselben Einstellungen neu starten.

Im Neustart lassen sich Rollen unter den Modellen tauschen. So wird sichtbar, ob ein Verhalten von der Rolle oder vom Modell kommt.

Eine Einstellung legt fest, ob die Teilnehmer und die Leitung erfahren, welches Modell hinter einem Namen steckt. Standard: nein. Der Benutzer sieht es immer.

## Technik

- Python mit FastAPI, SQLite, Oberfläche in schlichtem HTML und JavaScript, Live-Anzeige über Server-Sent Events. Der Server bindet nur an `127.0.0.1`.
- Modellzugriff über OpenRouter mit einem einzigen Schlüssel aus `.env`. Der Schlüssel gelangt nie in Browser, Datenbank, Logs oder Git.
- Den Zugriff hinter einer kleinen Schnittstelle kapseln, damit später direkte Anbieter-APIs möglich sind.
- Modellkennungen und Preise nicht aus dem Gedächtnis eintragen, sondern über die Modellliste von OpenRouter abrufen. Vor dem Bau die aktuelle Dokumentation lesen.
- Das Regelwerk wird bei jedem Start aus der Datei geladen und beim Gespräch mitgespeichert, damit ältere Gespräche nachvollziehbar bleiben.
- Modellausgaben als Text darstellen, nie als HTML ausführen.

Fehler: Ungültiges JSON wird einmal mit Korrekturhinweis wiederholt. Danach gilt die Antwort als Beitrag ohne Notiz. Bei Zeitüberschreitung zwei Wiederholungen, danach wird der Beitrag ausgelassen und im Verlauf vermerkt. Fällt ein Modell dreimal aus, pausiert das Gespräch.

## Daten

- `gespraech`: Auftrag, Kontext, Einstellungen, Regelwerk, Zustand, Endgrund, Kosten
- `teilnehmer`: Name, Modell, Rolle, Funktion
- `ereignis`: Reihenfolge, Typ, Teilnehmer, Inhalt, Notiz, Tokens, Kosten, Zeit

Jeder Schritt wird sofort gespeichert. Nach einem Absturz lässt sich das Gespräch fortsetzen.

## Bauschritte

1. Ablauf ohne Oberfläche, mit simulierten Modellen, damit Tests nichts kosten.
2. Anbindung an OpenRouter, ein kurzes echtes Gespräch in der Konsole.
3. Oberfläche mit Live-Anzeige, Rückfragen und Eingriffen.
4. Notizen, Sicherheitsverlauf, Archiv, Export und Rollentausch.

Nach jedem Schritt anhalten und das Ergebnis zeigen.

## Abnahme

- Ein Gespräch mit zwei Modellen desselben Anbieters und eines mit demselben Modell auf zwei Plätzen laufen durch, ohne dass Namen, Rollen oder Notizen vermischt werden.
- Ein Gespräch mit drei Modellen läuft nach den Rückfragen ohne Eingriff bis zu einem Endgrund.
- Ein Test belegt, dass keine Notiz in der Eingabe eines anderen Modells oder der Leitung steht.
- Ein Test belegt, dass Kosten- und Beitragsgrenze greifen, auch wenn die Leitung nie abschliesst.
- Eine Ablehnung in der Abstimmung führt zurück in die Diskussion.
- Pausieren, Einwurf und Abbruch funktionieren während eines laufenden Gesprächs.
- Übersprungene Rückfragen erscheinen als Annahmen bei allen Teilnehmern.
