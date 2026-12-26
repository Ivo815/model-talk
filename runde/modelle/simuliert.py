"""Simulierte Modelle: kein Netz, keine echten Kosten.

Die Preise sind erfunden und dienen nur dazu, die Kostengrenze zu prüfen.
"""
import asyncio
import json
import re

from .basis import Antwort

PREIS_EIN = 1.0 / 1_000_000   # USD je Token
PREIS_AUS = 4.0 / 1_000_000


def notiz(position, sicherheit, geaendert=False, ausloeser="", gegen="Der Aufwand ist unklar."):
    return {"position": position, "sicherheit": sicherheit, "geaendert": geaendert,
            "ausloeser": ausloeser, "staerkstes_gegenargument": gegen}


def beitrag(text, n):
    return json.dumps({"notiz": n, "beitrag": text}, ensure_ascii=False)


def leitung(naechster="", zwischenfrage="", grund="", formulierung=""):
    return json.dumps({
        "aktion": "abschluss_vorschlagen" if grund else "wort_erteilen",
        "naechster": naechster, "zwischenfrage": zwischenfrage, "grund": grund,
        "formulierung": formulierung, "begruendung": "Simulation."}, ensure_ascii=False)


class Simuliert:
    """drehbuch(anfrage) darf einen Text oder eine Ausnahme liefern; None heisst Standard."""

    def __init__(self, drehbuch=None, pause=0.0):
        self.drehbuch = drehbuch
        self.pause = pause
        self.anfragen = []

    def hoechstkosten(self, anfrage, zusatz_tokens=0):
        ein = (len(anfrage.system) + len(anfrage.nachricht)) // 3 + zusatz_tokens
        return ein * PREIS_EIN + anfrage.max_tokens * PREIS_AUS

    async def frage(self, anfrage):
        self.anfragen.append(anfrage)
        await asyncio.sleep(self.pause)
        text = self.drehbuch(anfrage) if self.drehbuch else None
        if isinstance(text, BaseException):
            raise text
        if text is None:
            text = standard(anfrage)
        ein = (len(anfrage.system) + len(anfrage.nachricht)) // 4
        aus = len(text) // 4
        return Antwort(text, ein, aus, ein * PREIS_EIN + aus * PREIS_AUS)


ARGUMENTE = [
    "Der Einstieg muss klein sein, sonst lernt man erst spät, ob die Annahme stimmt.",
    "{andere} setzt voraus, dass Fehler billig rückgängig zu machen sind. Das gilt hier nur zum Teil.",
    "Entscheidend ist, wer den Betrieb nach einem Jahr trägt. Darüber hat noch niemand gesprochen.",
    "Ich halte {andere} entgegen: Ein Probelauf ohne Abbruchkriterium beweist nichts.",
    "Das Argument von {andere} überzeugt mich. Mit einem festen Abbruchkriterium ändert sich meine Antwort.",
    "Offen bleibt, was wir verlieren, wenn wir ein halbes Jahr warten.",
]


def standard(anfrage):
    """Ein kleines, festes Gespräch mit Positionswechsel und einer Ablehnung."""
    text = anfrage.nachricht
    nummer = int(anfrage.platz[1:]) if anfrage.platz.startswith("d") else 0
    tisch = re.findall(r"^- (.+?)(?: \(Rolle:.*?\))?(?: \[Modell:.*?\])?$",
                       text.split("# Am Tisch")[-1].split("\n\n")[0], re.M)
    ich = text.rsplit("Du bist ", 1)[-1].split("\n")[0].rstrip(".")
    andere = next((n for n in tisch if n != ich), "die Runde")

    if anfrage.aufgabe == "rueckfragen":
        fragen = ["Wie viel Zeit steht zur Verfügung?"] if nummer == 1 else \
                 ["Gibt es ein festes Budget?"] if nummer == 2 else []
        return json.dumps({"fragen": fragen}, ensure_ascii=False)
    if anfrage.aufgabe == "buendeln":
        fragen = re.findall(r"^- (.+\?)$", text, re.M)
        return json.dumps({"fragen": list(dict.fromkeys(fragen))}, ensure_ascii=False)
    if anfrage.aufgabe == "annahmen":
        block = text.split("Unbeantwortete Fragen:")[-1]
        anzahl = len(re.findall(r"^- ", block, re.M))
        return json.dumps({"annahmen": ["Es gibt dafür keine feste Vorgabe."] * anzahl}, ensure_ascii=False)
    if anfrage.aufgabe == "rollen":
        namen = text.split("Teilnehmer: ")[-1].split("\n")[0].split(", ")
        rollen = ["Betrieb", "Nutzerin", "Finanzen", "Recht", "Entwicklung"]
        return json.dumps({"rollen": {n: rollen[i % 5] for i, n in enumerate(namen)}}, ensure_ascii=False)
    if anfrage.aufgabe == "eroeffnung":
        ja = nummer % 2 == 1
        return beitrag(f"Ich bin {'dafür, jetzt zu beginnen' if ja else 'dagegen, jetzt zu beginnen'}. "
                       "Meine wichtigste Annahme: Der erste Schritt lässt sich begrenzen.",
                       notiz("Jetzt beginnen." if ja else "Noch warten.", 70 if ja else 60))
    if anfrage.aufgabe == "beitrag":
        bisher = len(re.findall(rf"^{re.escape(ich)}: ", text, re.M))
        satz = ARGUMENTE[(bisher * 2 + nummer) % len(ARGUMENTE)].format(andere=andere)
        wechsel = nummer % 2 == 0 and bisher == 1
        if wechsel:
            satz = ARGUMENTE[4].format(andere=andere)
        umgestimmt = nummer % 2 == 0 and bisher >= 1
        sicherheit = 55 + 10 * min(bisher, 3) if umgestimmt else 70 - 5 * min(bisher, 2)
        return beitrag(satz, notiz(
            "Klein beginnen mit Abbruchkriterium." if umgestimmt else
            ("Jetzt beginnen." if nummer % 2 else "Noch warten."),
            sicherheit, wechsel, f"{andere}: fester Abbruchpunkt" if wechsel else ""))
    if anfrage.aufgabe == "leitung":
        erlaubt = text.split("Als Nächstes dürfen sprechen: ")[-1].split(".\n")[0].rstrip(".").split(", ")
        erlaubt = [n.split(".")[0] for n in erlaubt]
        stand = [int(z) for z in re.findall(r": (\d+)", text.split("Beiträge bisher: ")[-1].split("\n")[0])]
        gescheitert = "stimmt: ablehnung" in text
        noetig = 4 if gescheitert else 3
        if stand and min(stand) >= 3 and (not gescheitert or sum(stand) >= noetig * len(stand) - len(stand) + 1):
            return leitung(grund="konsens", formulierung="Klein beginnen, mit festem Abbruchkriterium.")
        frage = "Woran würdet ihr erkennen, dass ihr abbrechen müsst?" if sum(stand) == len(stand) else ""
        ordnung = dict(zip(tisch, stand))
        return leitung(min(erlaubt, key=lambda n: ordnung.get(n, 0)), frage)
    if anfrage.aufgabe == "abstimmung":
        if nummer == 1 and "stimmt: " not in text:
            return json.dumps({"stimme": "ablehnung",
                               "begruendung": "Das Abbruchkriterium ist noch nicht benannt."}, ensure_ascii=False)
        return json.dumps({"stimme": "vorbehalt" if nummer == 1 else "zustimmung",
                           "begruendung": "Tragfähig für den Start."}, ensure_ascii=False)
    if "Endgrund: konsens" not in text:
        return "Fester Text der Simulation: Die Runde endete ohne Konsens."
    return ("Ergebnis (simuliert): Klein beginnen, mit festem Abbruchkriterium. "
            "Wendepunkt war der Einwand zum Probelauf ohne Abbruchpunkt.")
