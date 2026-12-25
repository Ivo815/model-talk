"""SQLite. Jeder Schritt wird sofort gespeichert."""
import json
import sqlite3
import time
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS gespraech (
  id INTEGER PRIMARY KEY, auftrag TEXT, kontext TEXT, einstellungen TEXT,
  regelwerk TEXT, formate TEXT, zustand TEXT, endgrund TEXT,
  kosten REAL DEFAULT 0, wunsch TEXT, erstellt REAL);
CREATE TABLE IF NOT EXISTS teilnehmer (
  gespraech_id INTEGER, id TEXT, name TEXT, modell TEXT, rolle TEXT, funktion TEXT,
  PRIMARY KEY (gespraech_id, id));
CREATE TABLE IF NOT EXISTS ereignis (
  gespraech_id INTEGER, nr INTEGER, typ TEXT, platz TEXT, inhalt TEXT, notiz TEXT,
  tokens_ein INTEGER, tokens_aus INTEGER, kosten REAL, zeit REAL,
  PRIMARY KEY (gespraech_id, nr));
CREATE TABLE IF NOT EXISTS merker (schluessel TEXT PRIMARY KEY, wert TEXT);
CREATE TABLE IF NOT EXISTS einwurf (
  id INTEGER PRIMARY KEY, gespraech_id INTEGER, text TEXT);
"""


class Speicher:
    def __init__(self, pfad):
        if pfad != ":memory:":
            Path(pfad).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(pfad)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def schliessen(self):
        self.db.close()

    def neu(self, auftrag, kontext, einstellungen, regelwerk, formate, teilnehmer):
        with self.db:
            gid = self.db.execute(
                "INSERT INTO gespraech (auftrag, kontext, einstellungen, regelwerk, formate, zustand, erstellt)"
                " VALUES (?,?,?,?,?,'einrichten',?)",
                (auftrag, kontext, json.dumps(einstellungen), regelwerk, formate, time.time()),
            ).lastrowid
            for t in teilnehmer:
                self.db.execute(
                    "INSERT INTO teilnehmer VALUES (?,?,?,?,?,?)",
                    (gid, t["id"], t["name"], t["modell"], t["rolle"], t["funktion"]),
                )
        return gid

    def gespraech(self, gid):
        zeile = self.db.execute("SELECT * FROM gespraech WHERE id=?", (gid,)).fetchone()
        if zeile is None:
            raise KeyError(f"Gespräch {gid} gibt es nicht.")
        ergebnis = dict(zeile)
        ergebnis["einstellungen"] = json.loads(ergebnis["einstellungen"])
        return ergebnis

    def setze(self, gid, **werte):
        spalten = ", ".join(f"{k}=?" for k in werte)  # Namen stammen nur aus dem Programm
        with self.db:
            self.db.execute(f"UPDATE gespraech SET {spalten} WHERE id=?", (*werte.values(), gid))

    def buche(self, gid, betrag):
        with self.db:
            self.db.execute("UPDATE gespraech SET kosten = kosten + ? WHERE id=?", (betrag, gid))

    def teilnehmer(self, gid):
        zeilen = self.db.execute(
            "SELECT id, name, modell, rolle, funktion FROM teilnehmer WHERE gespraech_id=? ORDER BY rowid",
            (gid,),
        )
        return [dict(z) for z in zeilen]

    def setze_rolle(self, gid, platz, rolle):
        with self.db:
            self.db.execute(
                "UPDATE teilnehmer SET rolle=? WHERE gespraech_id=? AND id=?", (rolle, gid, platz))

    def ereignis(self, gid, typ, platz=None, inhalt=None, notiz=None, tokens_ein=0, tokens_aus=0, kosten=0.0):
        with self.db:
            nr = self.db.execute(
                "SELECT COALESCE(MAX(nr),0)+1 FROM ereignis WHERE gespraech_id=?", (gid,)).fetchone()[0]
            self.db.execute(
                "INSERT INTO ereignis VALUES (?,?,?,?,?,?,?,?,?,?)",
                (gid, nr, typ, platz, json.dumps(inhalt or {}, ensure_ascii=False),
                 json.dumps(notiz, ensure_ascii=False) if notiz else None,
                 tokens_ein, tokens_aus, kosten, time.time()),
            )
        return self.ereignisse(gid, ab=nr)[0]

    def ereignisse(self, gid, ab=1):
        zeilen = self.db.execute(
            "SELECT * FROM ereignis WHERE gespraech_id=? AND nr>=? ORDER BY nr", (gid, ab))
        ergebnis = []
        for z in zeilen:
            e = dict(z)
            e["inhalt"] = json.loads(e["inhalt"])
            e["notiz"] = json.loads(e["notiz"]) if e["notiz"] else None
            ergebnis.append(e)
        return ergebnis

    def merke(self, schluessel, wert):
        """wert=None löscht den Eintrag."""
        with self.db:
            if wert is None:
                self.db.execute("DELETE FROM merker WHERE schluessel=?", (schluessel,))
            else:
                self.db.execute("INSERT OR REPLACE INTO merker VALUES (?,?)",
                                (schluessel, json.dumps(wert, ensure_ascii=False)))

    def gemerkt(self, schluessel):
        zeile = self.db.execute("SELECT wert FROM merker WHERE schluessel=?", (schluessel,)).fetchone()
        return json.loads(zeile["wert"]) if zeile else None

    def merke_einwurf(self, gid, text):
        with self.db:
            self.db.execute("INSERT INTO einwurf (gespraech_id, text) VALUES (?,?)", (gid, text))

    def offene_einwuerfe(self, gid):
        return self.db.execute(
            "SELECT id, text FROM einwurf WHERE gespraech_id=? ORDER BY id", (gid,)).fetchall()

    def uebernimm_einwuerfe(self, gid):
        """Wartende Einwürfe in den Verlauf schreiben."""
        neue = []
        for zeile in self.offene_einwuerfe(gid):
            neue.append(self.ereignis(gid, "einwurf", inhalt={"text": zeile["text"]}))
            with self.db:
                self.db.execute("DELETE FROM einwurf WHERE id=?", (zeile["id"],))
        return neue
