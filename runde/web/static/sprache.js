// Oberflächensprache. Deutsche Texte sind die Schlüssel; Beiträge der Modelle werden nie übersetzt.
"use strict";

const SPRACHE = localStorage.getItem("sprache") === "en" ? "en" : "de";
const DATUMSFORMAT = SPRACHE === "en" ? "en-GB" : "de-CH";

const EN = {
  // Reiter und Kurztext
  "Neues Gespräch": "New conversation",
  "Einstellungen": "Settings",
  "Verlauf": "History",
  "Hilfe": "Help",
  "Mehrere Sprachmodelle diskutieren deine Frage, du liest live mit. So geht es: Auftrag eintragen, Modelle wählen, Gespräch starten. Danach beantwortest du kurze Rückfragen.":
    "Several language models discuss your question while you follow live. How it works: enter a task, choose models, start the conversation. Then answer a few short questions.",
  "Mehr in der Hilfe": "More in Help",
  "Leeres Formular": "Empty form",
  "Noch keine Gespräche.": "No conversations yet.",
  "Diese Werte merkt sich der Browser für neue Gespräche.": "Your browser remembers these values for new conversations.",
  "Auf Vorgaben zurücksetzen": "Reset to defaults",
  "ändern": "change",
  "Diese Werte gelten nur für den Neustart von Gespräch {nr}. Deine gemerkten Einstellungen bleiben.":
    "These values apply only to the restart of conversation {nr}. Your saved settings stay as they are.",
  "Kostengrenze {betrag} USD, höchstens {zahl} Beiträge je Person.":
    "Cost limit {betrag} USD, at most {zahl} contributions per person.",

  // Dateien
  "Datei einfügen": "Insert file",
  "PDF, Text oder Markdown. Der Text erscheint im Kontext, du kannst ihn kürzen.":
    "PDF, text or Markdown. The text appears under Context, where you can shorten it.",
  "Kontext: rund {zahl} Tokens. Er geht bei jedem Aufruf mit und erhöht die Kosten.":
    "Context: about {zahl} tokens. It is sent with every call and adds to the cost.",
  "Datei": "File",

  // Einrichten
  "Frühere Gespräche": "Earlier conversations",
  "Auftrag": "Task",
  "Kontext": "Context",
  "Am Tisch": "At the table",
  "Simulation: keine echten Modelle, keine Kosten": "Simulation: no real models, no cost",
  "Rollen": "Roles",
  "keine Rollen": "no roles",
  "selbst vergeben": "assign yourself",
  "von der Leitung vorschlagen lassen": "let the facilitator suggest",
  "Ab sechs Diskutierenden steigen die Kosten und die Gespräche werden länger.":
    "With six or more participants, cost rises and conversations get longer.",
  "Platz hinzufügen": "Add seat",
  "Rollen um einen Platz weitergeben": "Pass roles on by one seat",
  "Modell der Leitung": "Facilitator model",
  "Besetzung merken": "Remember line-up",
  "Gemerkte Besetzung löschen": "Forget saved line-up",
  "Kennung eintippen; die Liste mit Preisen (USD je Million Tokens) kommt von OpenRouter.":
    "Type a model ID; the list with prices (USD per million tokens) comes from OpenRouter.",
  "Grenzen": "Limits",
  "Höchstens Beiträge je Person": "Maximum contributions per person",
  "Mindestens je Person vor Abschluss": "Minimum per person before closing",
  "Wörter je Beitrag": "Words per contribution",
  "Kostengrenze in USD": "Cost limit in USD",
  "Zeitlimit je Aufruf in Sekunden": "Time limit per call in seconds",
  "Internes Nachdenken": "Internal reasoning",
  "so niedrig wie möglich": "as low as possible",
  "Vorgabe des Modells": "model default",
  "Nur Anbieter, die Eingaben nicht speichern": "Only providers that do not store inputs",
  "Teilnehmer und Leitung erfahren, welches Modell hinter einem Namen steckt":
    "Participants and facilitator learn which model is behind a name",
  "Gespräch starten": "Start conversation",
  "Name": "Name",
  "Modell": "Model",
  "Rolle": "Role",
  "Entfernen": "Remove",
  "Gemerkte Besetzung eingesetzt.": "Saved line-up applied.",
  "Bitte zuerst jedem Platz und der Leitung ein Modell geben.":
    "Please give every seat and the facilitator a model first.",
  "Gemerkt. Neue Gespräche beginnen mit dieser Besetzung.": "Saved. New conversations start with this line-up.",
  "Gelöscht. Neue Gespräche beginnen mit leeren Plätzen.": "Removed. New conversations start with empty seats.",
  "Einstellungen aus Gespräch {nr}. Es gilt das aktuelle Regelwerk.":
    "Settings from conversation {nr}. The current rulebook applies.",
  "Rückfragen samt Antworten übernehmen ({zahl}). Sonst werden sie neu gestellt.":
    "Reuse clarifying questions and answers ({zahl}). Otherwise they are asked again.",
  "Ohne Rückfragen starten wie damals. Sonst werden sie neu gestellt.":
    "Start without clarifying questions, as before. Otherwise they are asked again.",
  "offen": "open",
  "Die Modellliste von OpenRouter ist gerade nicht abrufbar. Die Simulation geht trotzdem.":
    "The OpenRouter model list is currently unavailable. The simulation still works.",
  "Eingabe {ein} / Ausgabe {aus}": "input {ein} / output {aus}",
  "Geschätzte Kosten: rund {betrag} USD.": "Estimated cost: about {betrag} USD.",
  "Obergrenze: {betrag} USD.": "Upper limit: {betrag} USD.",
  "Abbrechen": "Cancel",
  "Kostenpflichtig fortfahren": "Continue (costs money)",
  "Eingabe ungültig. Bitte die Felder prüfen.": "Invalid input. Please check the fields.",

  // Gespräch
  "Notizen und Sicherheitsverlauf anzeigen": "Show notes and confidence chart",
  "Als PDF speichern": "Save as PDF",
  "Als Markdown exportieren": "Export as Markdown",
  "Neu starten mit diesen Einstellungen": "Restart with these settings",
  "Einwurf als Auftraggeber": "Interject as client",
  "Einwerfen": "Interject",
  "Pausieren": "Pause",
  "Fortsetzen": "Resume",
  "Beenden mit Schlussbericht": "End with final report",
  "Sofort abbrechen": "Abort now",
  "Leitung": "Facilitator",
  "Eröffnung": "Opening",
  "über dem Wortlimit": "over the word limit",
  "Zwischenfrage der Leitung": "Question from the facilitator",
  "Die Leitung beendet: {grund}": "The facilitator closes: {grund}",
  "Auftraggeber": "Client",
  "Geklärt vor dem Start": "Clarified before the start",
  "Geklärt vor dem Start (übernommen aus Gespräch {nr})": "Clarified before the start (from conversation {nr})",
  "Antwort": "Answer",
  "Annahme": "Assumption",
  "Vorschlag für den Schluss": "Proposed conclusion",
  "zustimmung": "agree",
  "vorbehalt": "agree with reservation",
  "ablehnung": "reject",
  "Ergebnis: Konsens.": "Result: consensus.",
  "Abstimmung ungültig wegen eines Einwurfs. Es geht weiter.": "Vote void because of an interjection. Continuing.",
  "Kein Konsens. Es geht weiter.": "No consensus. Continuing.",
  "Ausfall: {name} ({aufgabe}), {grund}": "Failed call: {name} ({aufgabe}), {grund}",
  "Gespräch pausiert.": "Conversation paused.",
  "Gespräch fortgesetzt.": "Conversation resumed.",
  "Schlussbericht": "Final report",
  "Beendet: {grund}.": "Ended: {grund}.",
  "Notiz": "Note",
  "Rückfragen": "Clarifying questions",
  "Leere Felder werden zu sichtbaren Annahmen.": "Empty fields become visible assumptions.",
  "Rollen (freiwillig)": "Roles (optional)",
  "Eine eingetragene Rolle gilt für diese Person und steht neben ihrem Namen.":
    "A role you enter applies to this person and is shown next to their name.",
  "Vorgeschlagene Rollen": "Suggested roles",
  "Ändern oder bestätigen.": "Change or confirm.",
  "Antworten senden": "Send answers",
  "Rollen bestätigen": "Confirm roles",
  "Beendet: {grund}": "Ended: {grund}",
  "deine Eingabe ist gefragt": "your input is needed",
  "unterbrochen": "interrupted",
  "Pause folgt": "pausing",
  "Schlussbericht folgt": "final report coming",
  "Beitrag {zahl} von {von}": "Contribution {zahl} of {von}",
  "{kosten} von {grenze} USD": "{kosten} of {grenze} USD",
  "simuliert": "simulated",
  "{name} schreibt …": "{name} is writing …",
  "Die Runde arbeitet …": "The group is working …",
  "Dein Einwurf folgt nach diesem Schritt: {text}": "Your interjection follows after this step: {text}",
  "Fortsetzen ruft wieder kostenpflichtige Modelle auf. Bisher {kosten} USD, Obergrenze {grenze} USD.":
    "Resuming calls paid models again. So far {kosten} USD, upper limit {grenze} USD.",
  "Keine Notiz: Die Antwort war nicht lesbar.": "No note: the reply could not be read.",
  "Notiz (nur für dich): {text}": "Note (only for you): {text}",
  "Sicherheit {wert} von 100": "Confidence {wert} of 100",
  "geändert, Auslöser: {text}": "changed, trigger: {text}",
  "nicht genannt": "not stated",
  "Stärkstes Gegenargument: {text}": "Strongest counter-argument: {text}",

  // Verlauf
  "Sicherheitsverlauf": "Confidence over time",
  "Selbstauskunft der Modelle, 0 bis 100. Zwischen Modellen kaum vergleichbar.":
    "Self-reported by the models, 0 to 100. Hardly comparable between models.",
  "Sicherheit je Teilnehmer über die Beiträge; Werte auch in der Tabelle darunter":
    "Confidence per participant across contributions; values also in the table below",
  "Start": "Start",
  "Beitrag der Runde": "Contribution in the group",
  "Beitrag {zahl}": "Contribution {zahl}",
  "Sicherheit {wert}": "Confidence {wert}",
  "Geändert, Auslöser: {text}": "Changed, trigger: {text}",
  "Positionswechsel (Raute)": "Position changes (diamond)",
  "Auslöser: {text}. Jetzt: {position}": "Trigger: {text}. Now: {position}",
  "Bisher keine.": "None so far.",
  "Werte als Tabelle": "Values as a table",
  "Wo": "Where", "Wer": "Who", "Sicherheit": "Confidence",

  // Endgründe und Phasen
  "Konsens": "consensus", "Dissens": "dissent", "keine neuen Argumente": "no new arguments",
  "Grenze erreicht": "limit reached", "abgebrochen": "aborted", "Fehler": "error",
  "Einrichten": "Setup", "Eröffnung ": "Opening", "Diskussion": "Discussion", "Abstimmung": "Vote",
  "Beendet": "Ended", "Pausiert": "Paused",
};

// Meldungen des Programms mit veränderlichen Teilen.
const MUSTER = [
  [/^Fehler: (.*)$/s, "Error: $1"],
  [/^Abschluss zurückgewiesen\. (.*)$/s, (_, rest) => `Closing rejected. ${meldung(rest)}`],
  [/^(.*) ist dreimal in Folge ausgefallen\. Gespräch pausiert\.$/, "$1 failed three times in a row. Conversation paused."],
  [/^Das Guthaben bei OpenRouter reicht für den nächsten Aufruf nicht \((.*?)\)\..*$/,
    "Your OpenRouter credit is not enough for the next call ($1). Top up at https://openrouter.ai/settings/credits, then resume."],
  [/^Das Limit deines OpenRouter-Schlüssels reicht für den nächsten Aufruf nicht \((.*?)\)\..*$/,
    "Your OpenRouter key limit is not enough for the next call ($1). Raise it at https://openrouter.ai/settings/keys, then resume."],
  [/Unbekanntes Modell: /g, "Unknown model: "],
  [/(\S+) hat keinen festen Preis und lässt sich nicht begrenzen\./g, "$1 has no fixed price and cannot be capped."],
  [/^Verbindungsfehler \((.*)\)$/, "Connection error ($1)"],
  [/^Programmfehler \((.*)\)\. Fortsetzen ist möglich\.$/, "Program error ($1). You can resume."],
  [/Antwort ohne Inhalt$/, "empty response"],
];

const MELDUNGEN = {
  "Die Leitung kommt vom selben Anbieter wie ein Teil der Diskutierenden. Eine Bevorzugung ist möglich.":
    "The facilitator comes from the same provider as some participants. Bias is possible.",
  "Höchstzahl an Beiträgen erreicht.": "Maximum number of contributions reached.",
  "Kostengrenze erreicht.": "Cost limit reached.",
  "Kostengrenze erreicht: kein Schlussbericht.": "Cost limit reached: no final report.",
  "Noch nicht alle haben die Mindestzahl an Beiträgen geleistet.":
    "Not everyone has made the minimum number of contributions yet.",
  "Nach einer gescheiterten Abstimmung folgt zuerst ein Beitrag.": "After a failed vote, a contribution comes first.",
  "Zeitüberschreitung": "Timeout",
  "Antwort nicht lesbar": "Reply could not be read",
  "Keine Verbindung zu OpenRouter": "No connection to OpenRouter",
  "Keine Angabe; die Frage bleibt offen.": "No information; the question stays open.",
  "Kostenpflichtiger Start ohne Bestätigung.": "Paid start without confirmation.",
  "Kostenpflichtiges Fortsetzen ohne Bestätigung.": "Paid resume without confirmation.",
  "Kein Schlüssel: OPENROUTER_API_KEY fehlt in .env.": "No key: OPENROUTER_API_KEY is missing in .env.",
  "Das Gespräch ist abgeschlossen.": "The conversation is closed.",
  "Der Einwurf ist leer.": "The interjection is empty.",
  "Im Moment werden keine Rollen erwartet.": "No roles are expected right now.",
  "Im Moment werden keine Antworten erwartet.": "No answers are expected right now.",
  "Der Auftrag fehlt.": "The task is missing.",
  "Es braucht mindestens zwei Diskutierende.": "At least two participants are needed.",
  "Die Mindestzahl an Beiträgen übersteigt die Höchstzahl.": "The minimum number of contributions exceeds the maximum.",
  "Mindestzahl und Kostengrenze müssen grösser als null sein.": "Minimum and cost limit must be greater than zero.",
  "Namen müssen eindeutig sein; «Auftraggeber» und «Leitung» sind reserviert.":
    "Names must be unique; «Auftraggeber» and «Leitung» are reserved.",
  "Nicht gefunden.": "Not found.",
  "Nur PDF, Text (.txt) und Markdown (.md).": "Only PDF, text (.txt) and Markdown (.md).",
  "Die Datei kam beschädigt an.": "The file arrived damaged.",
  "Die Datei ist grösser als 10 MB.": "The file is larger than 10 MB.",
  "Die Datei enthält keinen lesbaren Text (eingescannte PDF gehen nicht).":
    "The file contains no readable text (scanned PDFs do not work).",
  "Der Text ist zu lang. Bitte nur den nötigen Ausschnitt verwenden.": "The text is too long. Use only the part you need.",
  "Das ist keine Textdatei.": "This is not a text file.",
  "Die PDF ist mit einem Passwort geschützt.": "The PDF is password-protected.",
  "Die PDF hat mehr als 200 Seiten.": "The PDF has more than 200 pages.",
  "Die PDF lässt sich nicht lesen.": "The PDF cannot be read.",
  "OpenRouter ist nicht erreichbar.": "OpenRouter cannot be reached.",
};

function t(text, werte = {}) {
  let ergebnis = SPRACHE === "en" ? EN[text] ?? MELDUNGEN[text] ?? text : text;
  for (const [name, wert] of Object.entries(werte)) ergebnis = ergebnis.split(`{${name}}`).join(wert);
  return ergebnis;
}

// Text, den der Server liefert (Hinweise, Fehler).
function meldung(text) {
  if (SPRACHE !== "en" || !text) return text;
  if (MELDUNGEN[text]) return MELDUNGEN[text];
  return MUSTER.reduce((ergebnis, [muster, ersatz]) => ergebnis.replace(muster, ersatz), text);
}

// Nur für das feste Gerüst der Seite, vor dem Einsetzen von Inhalten.
function uebersetzeSeite() {
  document.documentElement.lang = SPRACHE === "en" ? "en" : "de-CH";
  if (SPRACHE !== "en") return;
  const laeufer = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let knoten = laeufer.nextNode(); knoten; knoten = laeufer.nextNode()) {
    const text = knoten.textContent.replace(/\s+/g, " ").trim();
    if (EN[text]) knoten.textContent = knoten.textContent.replace(/\S[\s\S]*\S|\S/, () => EN[text]);
  }
  document.querySelectorAll("[placeholder]").forEach((e) => { e.placeholder = t(e.placeholder); });
}
