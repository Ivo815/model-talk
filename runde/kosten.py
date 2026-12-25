"""Kostengrenze: vor jedem Aufruf den schlimmsten Fall reservieren."""


class Grenze(Exception):
    pass


class Kasse:
    """Der gebuchte Stand steht in der Datenbank. Bricht das Programm während
    eines Aufrufs ab, bleibt die Reservation als Ausgabe stehen."""

    def __init__(self, speicher, gid):
        self.speicher = speicher
        self.gid = gid

    def reserviere(self, betrag, ruecklage=0.0):
        g = self.speicher.gespraech(self.gid)
        if g["kosten"] + betrag + ruecklage > g["einstellungen"]["kostengrenze"] + 1e-9:
            raise Grenze()
        self.speicher.buche(self.gid, betrag)
        return betrag

    def abrechnen(self, reserviert, tatsaechlich):
        self.speicher.buche(self.gid, tatsaechlich - reserviert)
