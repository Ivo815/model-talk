"""Einzige Stelle, an der Eingaben für Modelle entstehen.

Gelesen wird nur der öffentliche Inhalt der Ereignisse. Notizen kommen hier
ausschliesslich als eigene letzte Notiz des angefragten Modells vor.
"""
import json
import re

from . import regelwerk


def system(gespraech, teilnehmer, aufgabe):
    teile = regelwerk.teile(gespraech["regelwerk"])
    format_ = regelwerk.formate(gespraech["formate"])[aufgabe]
    einstellungen = gespraech["einstellungen"]
    rolle_b = teilnehmer["funktion"] == "diskutant"
    eigener_teil = teile["B" if rolle_b else "C"]
    if not rolle_b and aufgabe != "leitung":
        # Sonst liefern manche Modelle auch beim Schlussbericht die Steuerantwort als JSON.
        eigener_teil = re.sub(r"(?ms)^### Antwortformat in der Diskussion\b.*?(?=^### |\Z)", "", eigener_teil)
    text = "\n\n".join([teile["A"], eigener_teil, format_])
    return regelwerk.einsetzen(
        text,
        name=teilnehmer["name"],
        rolle=teilnehmer["rolle"] or "keine",
        max_woerter=einstellungen["max_woerter"],
        min_beitraege=einstellungen["min_beitraege"],
    )


def _kopf(gespraech, alle):
    zeilen = ["# Auftrag", gespraech["auftrag"]]
    if gespraech["kontext"]:
        zeilen += ["", "# Kontext", gespraech["kontext"]]
    zeilen += ["", "# Am Tisch"]
    for t in alle:
        if t["funktion"] != "diskutant":
            continue
        zeile = f"- {t['name']}"
        if t["rolle"]:
            zeile += f" (Rolle: {t['rolle']})"
        if gespraech["einstellungen"]["modelle_sichtbar"]:
            zeile += f" [Modell: {t['modell']}]"
        zeilen.append(zeile)
    if gespraech["einstellungen"]["modelle_sichtbar"]:
        leitung = next(t for t in alle if t["funktion"] == "leitung")
        zeilen.append(f"Leitung: Modell {leitung['modell']}")
    return "\n".join(zeilen)


def verlauf(ereignisse, alle, aufgabe):
    """Öffentlicher Gesprächsverlauf.

    Bei Rückfragen und Eröffnung sieht niemand die Beiträge der anderen.
    Stimmen erscheinen erst nach der Auszählung.
    """
    namen = {t["id"]: t["name"] for t in alle}
    ausgezaehlt = set()
    offen = []
    for e in ereignisse:
        if e["typ"] == "stimme":
            offen.append(e["nr"])
        elif e["typ"] == "abstimmung":
            ausgezaehlt.update(offen)
            offen = []
    zeilen = []
    for e in ereignisse:
        typ, inhalt = e["typ"], e["inhalt"]
        wer = namen.get(e["platz"], "")
        if typ == "klaerung":
            zeilen.append("Geklärt vor dem Start:")
            for punkt in inhalt["punkte"]:
                if punkt["antwort"]:
                    zeilen.append(f"- Frage: {punkt['frage']} Antwort: {punkt['antwort']}")
                else:
                    zeilen.append(f"- Frage: {punkt['frage']} Annahme: {punkt['annahme']}")
        elif typ == "eroeffnung" and aufgabe != "eroeffnung":
            zeilen.append(f"{wer} (Eröffnung): {inhalt['text']}")
        elif typ == "beitrag":
            zeilen.append(f"{wer}: {inhalt['text']}")
        elif typ == "leitung" and inhalt.get("zwischenfrage"):
            zeilen.append(f"Leitung fragt: {inhalt['zwischenfrage']}")
        elif typ == "einwurf":
            zeilen.append(f"Auftraggeber: {inhalt['text']}")
        elif typ == "vorschlag":
            zeilen.append(f"Leitung schlägt als Schluss vor: {inhalt['formulierung']}")
        elif typ == "stimme" and e["nr"] in ausgezaehlt:
            zeile = f"{wer} stimmt: {inhalt['stimme']}"
            if inhalt.get("begruendung"):
                zeile += f" ({inhalt['begruendung']})"
            zeilen.append(zeile)
        elif typ == "auslassung" and inhalt["aufgabe"] == "beitrag":
            zeilen.append(f"(Der Beitrag von {wer} ist ausgefallen.)")
    return "\n".join(zeilen)


# Steht am Schluss jeder Eingabe: Die Anweisungen sind deutsch, und ohne diesen Satz
# antworten Modelle auch auf einen englischen Auftrag deutsch.
SPRACHHINWEIS = (
    "Schreib alle Texte deiner Antwort, auch Fragen, Zwischenfragen und Begründungen, "
    "in der Sprache, in der der Auftrag oben steht, "
    "nicht in der Sprache dieser Anweisungen. JSON-Schlüssel und vorgegebene Werte bleiben unverändert.\n"
    "Write all free text in your reply in the language of the task above "
    "(English task: answer in English). Keep JSON keys and fixed values unchanged.")


def nachricht(gespraech, alle, ereignisse, teilnehmer, aufgabe, eigene_notiz=None, zusatz=""):
    bloecke = [_kopf(gespraech, alle)]
    text = verlauf(ereignisse, alle, aufgabe)
    if text:
        bloecke.append("# Bisheriger Verlauf\n" + text)
    if eigene_notiz:
        bloecke.append("# Deine letzte Notiz (nur du siehst sie)\n"
                       + json.dumps(eigene_notiz, ensure_ascii=False))
    if zusatz:
        bloecke.append(zusatz)
    bloecke.append(f"Du bist {teilnehmer['name']}.")
    bloecke.append(SPRACHHINWEIS)
    return "\n\n".join(bloecke)
