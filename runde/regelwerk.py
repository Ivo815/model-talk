"""Regelwerk und Formate laden und zerlegen."""
import re


def teile(text):
    """Regelwerk in die Teile A, B und C zerlegen."""
    stuecke = re.split(r"(?m)^(?=## Teil [ABC]\b)", text)
    ergebnis = {}
    for stueck in stuecke:
        treffer = re.match(r"## Teil ([ABC])\b", stueck)
        if treffer:
            ergebnis[treffer.group(1)] = stueck.strip()
    if set(ergebnis) != {"A", "B", "C"}:
        raise ValueError("Regelwerk braucht die Abschnitte Teil A, Teil B und Teil C.")
    return ergebnis


def formate(text):
    """formate.md in {Abschnittsname: Inhalt} zerlegen."""
    ergebnis = {}
    for stueck in re.split(r"(?m)^## ", text)[1:]:
        name, _, inhalt = stueck.partition("\n")
        ergebnis[name.strip()] = inhalt.strip()
    return ergebnis


def einsetzen(text, **werte):
    """Nur bekannte Platzhalter ersetzen; JSON-Beispiele bleiben unberührt."""
    for schluessel, wert in werte.items():
        text = text.replace("{" + schluessel + "}", str(wert))
    return text
