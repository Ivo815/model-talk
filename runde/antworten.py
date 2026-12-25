"""Antworten der Modelle lesen und streng prüfen."""
import json
import re

NOTIZFELDER = ("position", "sicherheit", "geaendert", "ausloeser", "staerkstes_gegenargument")
STIMMEN = ("zustimmung", "vorbehalt", "ablehnung")
GRUENDE = ("konsens", "dissens", "erschoepft")


class Ungueltig(ValueError):
    pass


def _objekt(text):
    """Genau ein JSON-Objekt, höchstens in einem Code-Block."""
    text = text.strip()
    treffer = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, re.S)
    if treffer:
        text = treffer.group(1)
    try:
        wert = json.loads(text)
    except json.JSONDecodeError as fehler:
        raise Ungueltig(f"Kein gültiges JSON: {fehler.msg}") from None
    if not isinstance(wert, dict):
        raise Ungueltig("Erwartet wird ein JSON-Objekt.")
    return wert


def _text(wert, feld, pflicht=True):
    inhalt = wert.get(feld, "")
    if inhalt is None and not pflicht:
        return ""
    if not isinstance(inhalt, str) or (pflicht and not inhalt.strip()):
        raise Ungueltig(f"Feld «{feld}» fehlt oder ist kein Text.")
    return inhalt.strip()


def _textliste(wert, feld):
    liste = wert.get(feld)
    if not isinstance(liste, list) or not all(isinstance(x, str) for x in liste):
        raise Ungueltig(f"Feld «{feld}» muss eine Liste von Texten sein.")
    return [x.strip() for x in liste if x.strip()]


def beitrag(text):
    wert = _objekt(text)
    notiz = wert.get("notiz")
    if not isinstance(notiz, dict):
        raise Ungueltig("Feld «notiz» fehlt.")
    sicherheit = notiz.get("sicherheit")
    if type(sicherheit) not in (int, float) or not 0 <= sicherheit <= 100:
        raise Ungueltig("«sicherheit» muss eine Zahl von 0 bis 100 sein.")
    if not isinstance(notiz.get("geaendert"), bool):
        raise Ungueltig("«geaendert» muss true oder false sein.")
    sauber = {
        "position": _text(notiz, "position"),
        "sicherheit": round(sicherheit),
        "geaendert": notiz["geaendert"],
        "ausloeser": _text(notiz, "ausloeser", pflicht=False),
        "staerkstes_gegenargument": _text(notiz, "staerkstes_gegenargument", pflicht=False),
    }
    return {"text": _text(wert, "beitrag")}, sauber


_SPUR = re.compile(
    r"notiz|staerkstes[_ ]gegenargument|stärkstes[_ ]gegenargument|ausl(oe|ö)ser"
    r"|[\"'](" + "|".join(NOTIZFELDER) + r")[\"']\s*:"
    r"|^[\s*#>-]*(position|sicherheit|geaendert|geändert)[\s*]*[:=]",
    re.I | re.M,
)


def rette_beitrag(text):
    """Nach zwei Fehlversuchen: nur veröffentlichen, was sicher keine Notiz enthält.

    Gibt den öffentlichen Text zurück oder None (dann zählt es als Ausfall).
    """
    try:
        wert = _objekt(text)
    except Ungueltig:
        pass
    else:
        inhalt = wert.get("beitrag")
        return inhalt.strip() if isinstance(inhalt, str) and inhalt.strip() else None

    treffer = re.findall(r'"beitrag"\s*:\s*("(?:\\.|[^"\\])*")\s*(?=[,}])', text)
    if len(treffer) == 1:
        try:
            return json.loads(treffer[0]).strip() or None
        except json.JSONDecodeError:
            return None
    if "{" in text or "}" in text or _SPUR.search(text):
        return None
    return text.strip() or None


def bericht(text):
    """Fliesstext. JSON ist kein Schlussbericht."""
    text = text.strip()
    if not text:
        raise Ungueltig("Leere Antwort.")
    if text.startswith(("{", "```")) or re.search(r'"aktion"\s*:', text):
        raise Ungueltig("Der Schlussbericht muss Fliesstext sein, kein JSON.")
    return text


def rette_bericht(text):
    """Nach zwei Fehlversuchen: die Formulierung aus dem JSON retten, sonst None."""
    treffer = re.search(r'"(?:formulierung|begruendung)"\s*:\s*("(?:\\.|[^"\\])+")', text)
    if not treffer:
        return None
    try:
        inhalt = json.loads(treffer.group(1)).strip()
    except json.JSONDecodeError:
        return None
    return ("Die Leitung hat keinen Schlussbericht in Textform geliefert. Ihre Einschätzung:\n\n" + inhalt
            if inhalt else None)


def rueckfragen(text, hoechstens):
    return _textliste(_objekt(text), "fragen")[:hoechstens]


def stimme(text):
    wert = _objekt(text)
    if wert.get("stimme") not in STIMMEN:
        raise Ungueltig("«stimme» muss zustimmung, vorbehalt oder ablehnung sein.")
    return {"stimme": wert["stimme"], "begruendung": _text(wert, "begruendung", pflicht=False)}


def rollen(text):
    zuordnung = _objekt(text).get("rollen")
    if not isinstance(zuordnung, dict):
        raise Ungueltig("Feld «rollen» fehlt.")
    return {str(k): str(v).strip() for k, v in zuordnung.items()}


def annahmen(text):
    return _textliste(_objekt(text), "annahmen")


def leitung(text):
    wert = _objekt(text)
    if wert.get("aktion") not in ("wort_erteilen", "abschluss_vorschlagen"):
        raise Ungueltig("«aktion» muss wort_erteilen oder abschluss_vorschlagen sein.")
    ergebnis = {f: _text(wert, f, pflicht=False) for f in
                ("aktion", "naechster", "zwischenfrage", "grund", "formulierung", "begruendung")}
    if ergebnis["aktion"] == "abschluss_vorschlagen":
        if ergebnis["grund"] not in GRUENDE:
            raise Ungueltig("«grund» muss konsens, dissens oder erschoepft sein.")
        if ergebnis["grund"] == "konsens" and not ergebnis["formulierung"]:
            raise Ungueltig("Bei konsens ist eine «formulierung» nötig.")
    return ergebnis
