"""Regeln, die das Programm durchsetzt. Reine Funktionen ohne Modellaufrufe."""


def anzahl_beitraege(ereignisse, diskutanten):
    """Diskussionsbeiträge pro Platz. Eröffnungen zählen nicht."""
    zahl = {d: 0 for d in diskutanten}
    for e in ereignisse:
        if e["typ"] == "beitrag":
            zahl[e["platz"]] += 1
    return zahl


def letzter_sprecher(ereignisse):
    for e in reversed(ereignisse):
        if e["typ"] == "beitrag":
            return e["platz"]
    return None


def am_laengsten_still(ereignisse, kandidaten):
    """Ein ausgefallener Versuch gilt dabei als Wortmeldung."""
    zuletzt = {k: -1 for k in kandidaten}
    for e in ereignisse:
        wort = e["typ"] == "beitrag" or (e["typ"] == "auslassung" and e["inhalt"]["aufgabe"] == "beitrag")
        if wort and e["platz"] in zuletzt:
            zuletzt[e["platz"]] = e["nr"]
    return min(kandidaten, key=lambda k: zuletzt[k])  # bei Gleichstand: Sitzreihenfolge


def noetige_plaetze(fehlend, letzter):
    """Wie viele Beiträge braucht es mindestens noch, ohne dass jemand zweimal hintereinander spricht?"""
    summe = sum(fehlend.values())
    if summe == 0:
        return 0
    platz, groesstes = max(fehlend.items(), key=lambda p: (p[1], p[0] == letzter))
    if 2 * groesstes > summe:
        return 2 * groesstes - 1 + (platz == letzter)
    return summe


def erlaubte_sprecher(ereignisse, diskutanten, einstellungen):
    """Wer darf als Nächstes sprechen?

    Nie zweimal hintereinander. Wird die Beitragszahl knapp, nur noch wer
    hilft, die Mindestzahl für alle zu erreichen.
    """
    letzter = letzter_sprecher(ereignisse)
    kandidaten = [d for d in diskutanten if d != letzter]
    zahl = anzahl_beitraege(ereignisse, diskutanten)
    mindest = einstellungen["min_beitraege"]
    rest = hoechstzahl(diskutanten, einstellungen) - sum(zahl.values())
    fehlend = {d: max(0, mindest - zahl[d]) for d in diskutanten}
    if noetige_plaetze(fehlend, letzter) < rest:
        return kandidaten
    passend = [
        k for k in kandidaten
        if noetige_plaetze({**fehlend, k: max(0, fehlend[k] - 1)}, k) <= rest - 1
    ]
    return passend or kandidaten


def hoechstzahl(diskutanten, einstellungen):
    return einstellungen["beitraege_pro_kopf"] * len(diskutanten)


def abschluss_erlaubt(ereignisse, diskutanten, einstellungen):
    """(erlaubt, Grund der Ablehnung)"""
    zahl = anzahl_beitraege(ereignisse, diskutanten)
    if min(zahl.values()) < einstellungen["min_beitraege"]:
        return False, "Noch nicht alle haben die Mindestzahl an Beiträgen geleistet."
    for e in reversed(ereignisse):
        if e["typ"] == "beitrag":
            break
        if e["typ"] == "abstimmung" and not e["inhalt"]["konsens"]:
            return False, "Nach einer gescheiterten Abstimmung folgt zuerst ein Beitrag."
    return True, ""


def konsens(stimmen, diskutanten):
    """Nur wenn alle zustimmen, auch mit Vorbehalt. Fehlende Stimmen zählen nie dafür."""
    return all(stimmen.get(d) in ("zustimmung", "vorbehalt") for d in diskutanten)


ERFOLG = ("rueckfrage", "eroeffnung", "beitrag", "stimme", "leitung", "bericht")


def ausfaelle_in_folge(ereignisse, platz):
    zahl = 0
    for e in reversed(ereignisse):
        if e["typ"] == "fortgesetzt":
            break
        if e["platz"] != platz:
            continue
        if e["typ"] == "auslassung":
            zahl += 1
        elif e["typ"] in ERFOLG and not e["inhalt"].get("ausgefallen"):
            break
    return zahl
