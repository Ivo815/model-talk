"""Laufende Gespräche verwalten und für den Browser aufbereiten.

Notizen gehen nur an den Auftraggeber: über eine eigene Abfrage, nie im Live-Strom.
"""
import asyncio
import logging

from .. import config, regeln
from ..ablauf import Ablauf, hinweise, neues_gespraech
from ..modelle import openrouter
from ..modelle.simuliert import Simuliert
from ..speicher import Speicher
from . import export

log = logging.getLogger("runde")


class Eingabefehler(ValueError):
    pass


class Dienst:
    def __init__(self, db_pfad, transport=None, simulationspause=1.2):
        self.speicher = Speicher(db_pfad)
        self.transport = transport          # nur für Tests
        self.simulationspause = simulationspause
        self._modelle = None
        self.ablaeufe = {}
        self.aufgaben = {}
        self.fehler = {}

    async def schliessen(self):
        for aufgabe in self.aufgaben.values():
            aufgabe.cancel()
        await asyncio.gather(*self.aufgaben.values(), return_exceptions=True)
        self.speicher.schliessen()

    # ---------- Modelle ----------

    async def modelliste(self):
        if self._modelle is None:
            self._modelle = await openrouter.lade_modelle(self.transport)
        return self._modelle

    async def preise(self):
        liste = []
        for mid, modell in sorted((await self.modelliste()).items()):
            ein, aus, _ = openrouter.preise(modell)
            if ein >= 0 and aus >= 0:
                liste.append({"id": mid, "ein": round(ein * 1e6, 4), "aus": round(aus * 1e6, 4)})
        return liste

    async def _zugriff(self, gid):
        teilnehmer = self.speicher.teilnehmer(gid)
        if self.ist_simuliert(teilnehmer):
            return Simuliert(pause=self.simulationspause)
        modelle = await self.modelliste()
        meldungen = openrouter.pruefe_modelle(modelle, [t["modell"] for t in teilnehmer])
        if meldungen:
            raise Eingabefehler(" ".join(meldungen))
        schluessel = openrouter.schluessel()
        if not schluessel:
            raise Eingabefehler("Kein Schlüssel: OPENROUTER_API_KEY fehlt in .env.")
        einstellungen = self.speicher.gespraech(gid)["einstellungen"]
        return openrouter.OpenRouter(schluessel, modelle, einstellungen, transport=self.transport)

    @staticmethod
    def ist_simuliert(teilnehmer):
        return all(t["modell"].startswith("sim") for t in teilnehmer)

    # ---------- Einrichten ----------

    async def pruefe(self, daten):
        """Hinweise und Kostenschätzung vor dem Start. Ruft kein Modell auf."""
        diskutanten = [d["modell"] for d in daten["diskutanten"]]
        leitung = daten["leitung"]["modell"]
        alle = [{"modell": m, "funktion": "diskutant"} for m in diskutanten]
        alle.append({"modell": leitung, "funktion": "leitung"})
        echt = not self.ist_simuliert(alle)
        schaetzung = None
        if echt:
            modelle = await self.modelliste()
            meldungen = openrouter.pruefe_modelle(modelle, diskutanten + [leitung])
            if meldungen:
                raise Eingabefehler(" ".join(meldungen))
            schaetzung = openrouter.schaetze_gespraech(
                modelle, diskutanten, leitung, daten["einstellungen"]["beitraege_pro_kopf"],
                len(daten.get("auftrag", "")) + len(daten.get("kontext", "")))
        return {"echt": echt, "schaetzung": schaetzung, "hinweise": hinweise(alle)}

    async def neu(self, daten):
        pruefung = await self.pruefe(daten)
        if pruefung["echt"]:
            if not daten.get("bestaetigt"):
                raise Eingabefehler("Kostenpflichtiger Start ohne Bestätigung.")
            if not openrouter.schluessel():
                raise Eingabefehler("Kein Schlüssel: OPENROUTER_API_KEY fehlt in .env.")
        quelle = daten.get("uebernehme_von")
        klaerung = self.klaerung(quelle) if quelle else None  # vor dem Anlegen prüfen
        gid = neues_gespraech(
            self.speicher, daten["auftrag"], daten.get("kontext", ""), daten["diskutanten"],
            daten["leitung"], config.Einstellungen(**daten["einstellungen"]))
        if klaerung:
            typ, inhalt = klaerung
            self.speicher.ereignis(gid, typ, "leitung", inhalt=inhalt)
        await self.starte(gid)
        return gid

    def klaerung(self, gid):
        """Ergebnis der Rückfragen eines Gesprächs als (Ereignistyp, Inhalt), sonst None."""
        self.speicher.gespraech(gid)
        for e in self.speicher.ereignisse(gid):
            if e["typ"] == "klaerung":
                return "klaerung", {"punkte": e["inhalt"]["punkte"], "uebernommen_von": gid}
            if e["typ"] == "ohne_fragen":
                return "ohne_fragen", {}
        return None

    # ---------- Lauf ----------

    def laeuft(self, gid):
        aufgabe = self.aufgaben.get(gid)
        return bool(aufgabe) and not aufgabe.done()

    async def starte(self, gid):
        if self.laeuft(gid):
            return
        self.speicher.gespraech(gid)
        zugriff = await self._zugriff(gid)
        if self.laeuft(gid):  # während des Ladens schon gestartet
            return
        ablauf = Ablauf(self.speicher, gid, zugriff)
        self.ablaeufe[gid] = ablauf
        self.fehler.pop(gid, None)
        self.aufgaben[gid] = asyncio.create_task(self._lauf(gid, ablauf))

    async def _lauf(self, gid, ablauf):
        try:
            await ablauf.lauf()
        except asyncio.CancelledError:
            raise
        except Exception as fehler:  # der Stand ist gespeichert, Fortsetzen ist möglich
            log.exception("Gespräch %s unterbrochen", gid)
            self.fehler[gid] = f"Programmfehler ({type(fehler).__name__}). Fortsetzen ist möglich."
        finally:
            if isinstance(ablauf.modelle, openrouter.OpenRouter):
                await ablauf.modelle.schliessen()

    def _ablauf(self, gid):
        """Für Eingriffe: der laufende Ablauf oder einer ohne Modellzugriff."""
        self.speicher.gespraech(gid)
        if self.laeuft(gid):
            return self.ablaeufe[gid]
        return Ablauf(self.speicher, gid, None)

    async def eingriff(self, gid, art, daten):
        g = self.speicher.gespraech(gid)
        if g["zustand"] == "beendet":
            raise Eingabefehler("Das Gespräch ist abgeschlossen.")
        ablauf = self._ablauf(gid)
        if art == "pause":
            ablauf.pausieren()
        elif art == "fortsetzen":
            if not self.ist_simuliert(self.speicher.teilnehmer(gid)) and not daten.get("bestaetigt"):
                raise Eingabefehler("Kostenpflichtiges Fortsetzen ohne Bestätigung.")
            ablauf.fortsetzen()
            await self.starte(gid)
        elif art == "einwurf":
            if not str(daten.get("text", "")).strip():
                raise Eingabefehler("Der Einwurf ist leer.")
            ablauf.einwurf(str(daten["text"]))
        elif art == "beenden":
            ablauf.fortsetzen()
            ablauf.beenden()
            await self.starte(gid)
        elif art == "abbrechen":
            ablauf.abbrechen()
        elif art == "rollen":
            if self.wartet_auf(gid) != "rollen":
                raise Eingabefehler("Im Moment werden keine Rollen erwartet.")
            ids = {t["id"] for t in ablauf.diskutanten}
            rollen = {k: str(v) for k, v in daten.get("rollen", {}).items() if k in ids}
            ablauf.rollen_bestaetigen(rollen)
            await self.starte(gid)
        elif art == "antworten":
            if self.wartet_auf(gid) != "antworten":
                raise Eingabefehler("Im Moment werden keine Antworten erwartet.")
            ablauf.beantworte(daten.get("antworten", []))
            ids = {t["id"] for t in ablauf.diskutanten}
            rollen = {k: str(v).strip() for k, v in daten.get("rollen", {}).items()
                      if k in ids and str(v).strip()}
            if rollen:
                ablauf.rollen_bestaetigen(rollen)
            await self.starte(gid)
        else:
            raise Eingabefehler("Unbekannter Eingriff.")

    # ---------- Ansicht ----------

    def wartet_auf(self, gid):
        g = self.speicher.gespraech(gid)
        typen = {e["typ"] for e in self.speicher.ereignisse(gid)}
        if g["zustand"] == "rollen" and "rollen_vorschlag" in typen and "rollen" not in typen:
            return "rollen"
        if g["zustand"] == "rueckfragen" and "fragen" in typen and "antworten" not in typen:
            return "antworten"
        return None

    def status(self, gid):
        g = self.speicher.gespraech(gid)
        ereignisse = self.speicher.ereignisse(gid)
        teilnehmer = self.speicher.teilnehmer(gid)
        ids = [t["id"] for t in teilnehmer if t["funktion"] == "diskutant"]
        wartet = self.wartet_auf(gid)
        laeuft = self.laeuft(gid)
        am_wort = Ablauf._offene_wortmeldung(ereignisse)
        return {
            "zustand": g["zustand"], "endgrund": g["endgrund"], "laeuft": laeuft,
            "wartet_auf": wartet, "wunsch": g["wunsch"],
            "unterbrochen": not laeuft and not wartet and g["zustand"] not in ("beendet", "pausiert"),
            "fehler": self.fehler.get(gid),
            "beitraege": sum(regeln.anzahl_beitraege(ereignisse, ids).values()),
            "hoechstzahl": regeln.hoechstzahl(ids, g["einstellungen"]),
            "kosten": g["kosten"], "kostengrenze": g["einstellungen"]["kostengrenze"],
            "am_wort": am_wort if laeuft else None,
            "einwuerfe_wartend": [z["text"] for z in self.speicher.offene_einwuerfe(gid)],
        }

    def kopf(self, gid):
        g = self.speicher.gespraech(gid)
        teilnehmer = self.speicher.teilnehmer(gid)
        return {"id": gid, "auftrag": g["auftrag"], "kontext": g["kontext"], "teilnehmer": teilnehmer,
                "echt": not self.ist_simuliert(teilnehmer), "hinweise": hinweise(teilnehmer)}

    def ereignisse(self, gid, ab):
        """Ohne Notizen und ohne Verbrauchsangaben."""
        return [{k: e[k] for k in ("nr", "typ", "platz", "inhalt")}
                for e in self.speicher.ereignisse(gid, ab=ab)]

    def notizen(self, gid):
        self.speicher.gespraech(gid)
        return [{k: e[k] for k in ("nr", "platz", "typ", "notiz")}
                for e in self.speicher.ereignisse(gid) if e["typ"] in ("eroeffnung", "beitrag")]

    def export(self, gid, mit_notizen):
        return export.markdown(self.speicher.gespraech(gid), self.speicher.teilnehmer(gid),
                               self.speicher.ereignisse(gid), mit_notizen)

    def vorlage(self, gid):
        """Einstellungen eines früheren Gesprächs für einen Neustart."""
        g = self.speicher.gespraech(gid)
        teilnehmer = self.speicher.teilnehmer(gid)
        diskutanten = [{k: t[k] for k in ("name", "modell", "rolle")}
                       for t in teilnehmer if t["funktion"] == "diskutant"]
        einstellungen = dict(g["einstellungen"])
        if any(d["rolle"] for d in diskutanten):
            einstellungen["rollen_modus"] = "selbst"  # dieselben Rollen, kein neuer Vorschlag
        klaerung = self.klaerung(gid)
        return {"rueckfragen": None if klaerung is None else len(klaerung[1].get("punkte", [])),
                "auftrag": g["auftrag"], "kontext": g["kontext"], "diskutanten": diskutanten,
                "leitung": {"modell": next(t["modell"] for t in teilnehmer if t["funktion"] == "leitung")},
                "einstellungen": einstellungen, "simulation": self.ist_simuliert(teilnehmer)}

    def liste(self):
        zeilen = self.speicher.db.execute(
            "SELECT id, auftrag, zustand, endgrund, kosten, erstellt FROM gespraech ORDER BY id DESC")
        return [dict(z) for z in zeilen]
