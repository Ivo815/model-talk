"""Gespräch als Markdown. Nur für den Auftraggeber, auf Wunsch mit Notizen."""
import time

from .. import config

GRUENDE = {"konsens": "Konsens", "dissens": "Dissens", "erschoepft": "keine neuen Argumente",
           "limit": "Grenze erreicht", "abbruch": "abgebrochen", "fehler": "Fehler"}


def sicher(text):
    """Modelltext darf im Betrachter weder HTML ausführen noch etwas nachladen."""
    return (str(text).replace("&", "&amp;").replace("<", "&lt;")
            .replace("![", "!\\[").replace("](", "]\\("))


def _zitat(text):
    return "\n".join("> " + zeile for zeile in sicher(text).split("\n"))


def _zeile(text):
    return " ".join(sicher(text).split())


def markdown(gespraech, teilnehmer, ereignisse, mit_notizen):
    namen = {t["id"]: t["name"] for t in teilnehmer}
    e_ = gespraech["einstellungen"]
    datum = time.strftime("%d.%m.%Y %H:%M", time.localtime(gespraech["erstellt"]))
    stand = GRUENDE.get(gespraech["endgrund"]) if gespraech["zustand"] == "beendet" else "nicht abgeschlossen"
    z = [f"# {config.APP_NAME}: Gespräch {gespraech['id']}", "",
         f"Datum: {datum}. Ergebnis: {stand}. Kosten: {gespraech['kosten']:.4f} USD.", "",
         "## Auftrag", "", _zitat(gespraech["auftrag"])]
    if gespraech["kontext"]:
        z += ["", "## Kontext", "", _zitat(gespraech["kontext"])]
    z += ["", "## Am Tisch", ""]
    for t in teilnehmer:
        rolle = f", Rolle: {_zeile(t['rolle'])}" if t["rolle"] else ""
        z.append(f"- {_zeile(t['name'])}: {_zeile(t['modell'])}{rolle}")
    z += ["", f"Grenzen: höchstens {e_['beitraege_pro_kopf']} Beiträge je Person, mindestens "
              f"{e_['min_beitraege']} vor einem Abschluss, {e_['max_woerter']} Wörter je Beitrag, "
              f"{e_['kostengrenze']:.2f} USD.", "", "## Verlauf"]

    nummer = 0
    for e in ereignisse:
        typ, i, wer = e["typ"], e["inhalt"], _zeile(namen.get(e["platz"], ""))
        if typ in ("eroeffnung", "beitrag"):
            if typ == "beitrag":
                nummer += 1
            kopf = "Eröffnung" if typ == "eroeffnung" else f"Beitrag {nummer}"
            z += ["", f"### {wer} ({kopf})", "", _zitat(i["text"])]
            n = e["notiz"]
            if mit_notizen and n:
                z += ["", f"Notiz: {_zeile(n['position'])} Sicherheit {n['sicherheit']} von 100."]
                if n["geaendert"]:
                    z.append(f"Position geändert, Auslöser: {_zeile(n['ausloeser']) or 'nicht genannt'}.")
                if n["staerkstes_gegenargument"]:
                    z.append(f"Stärkstes Gegenargument: {_zeile(n['staerkstes_gegenargument'])}")
        elif typ == "klaerung":
            z += ["", "### Geklärt vor dem Start", ""]
            for p in i["punkte"]:
                zusatz = f"Antwort: {p['antwort']}" if p["antwort"] else f"Annahme: {p['annahme']}"
                z.append(f"- {_zeile(p['frage'])} {_zeile(zusatz)}")
        elif typ == "leitung" and i.get("zwischenfrage"):
            z += ["", f"**Zwischenfrage der Leitung:** {_zeile(i['zwischenfrage'])}"]
        elif typ == "leitung" and i.get("grund") and i["grund"] != "konsens":
            z += ["", f"**Die Leitung beendet ({GRUENDE[i['grund']]}):** "
                      f"{_zeile(i.get('formulierung') or i.get('begruendung', ''))}"]
        elif typ == "einwurf":
            z += ["", "### Auftraggeber", "", _zitat(i["text"])]
        elif typ == "vorschlag":
            z += ["", f"**Vorschlag für den Schluss:** {_zeile(i['formulierung'])}"]
        elif typ == "stimme":
            z += ["", f"- {wer}: {i['stimme']}. {_zeile(i.get('begruendung', ''))}"]
        elif typ == "abstimmung":
            z += ["", "Ergebnis der Abstimmung: " + ("Konsens." if i["konsens"] else "kein Konsens.")]
        elif typ == "auslassung":
            z += ["", f"Ausfall: {wer} ({i['aufgabe']}), {_zeile(i['grund'])}"]
        elif typ == "hinweis":
            z += ["", f"Programm: {_zeile(i['text'])}"]
        elif typ == "bericht":
            z += ["", "## Schlussbericht", "", _zitat(i["text"])]
    return "\n".join(z) + "\n"
