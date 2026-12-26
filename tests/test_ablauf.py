"""Tests zur Abnahmeliste. Nur simulierte Modelle, kein Netz."""
import asyncio
import json
import tempfile
import unittest
from pathlib import Path

from runde import antworten, regeln
from runde.ablauf import Ablauf, hinweise, neues_gespraech
from runde.config import Einstellungen
from runde.modelle.basis import Modellfehler
from runde.modelle.simuliert import Simuliert, beitrag, leitung, notiz
from runde.speicher import Speicher

DREI = [{"modell": f"sim/m{i}"} for i in (1, 2, 3)]


class Basis(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.speicher = Speicher(":memory:")

    def tearDown(self):
        self.speicher.schliessen()

    def starte(self, drehbuch=None, diskutanten=DREI, **einstellungen):
        gid = neues_gespraech(self.speicher, "Sollen wir beginnen?", "Kleiner Betrieb.", diskutanten,
                              {"modell": "sim/leitung"}, Einstellungen(**einstellungen))
        self.sim = Simuliert(drehbuch)
        return Ablauf(self.speicher, gid, self.sim)

    async def bis_ende(self, ablauf, antworten_=None):
        for _ in range(10):
            status = await ablauf.lauf()
            if status == "antworten":
                fragen = ablauf.ereignisse("fragen")[-1]["inhalt"]["fragen"]
                ablauf.beantworte(antworten_ if antworten_ is not None else ["Ja."] * len(fragen))
            elif status == "rollen":
                ablauf.rollen_bestaetigen(ablauf.ereignisse("rollen_vorschlag")[-1]["inhalt"]["rollen"])
            else:
                return status
        self.fail("Gespräch kommt nicht zum Ende.")

    def sprecher(self, ablauf):
        return [e["platz"] for e in ablauf.ereignisse("beitrag")]


class Abnahme(Basis):
    async def test_drei_modelle_laufen_bis_zum_konsens(self):
        ablauf = self.starte()
        self.assertEqual(await self.bis_ende(ablauf), "beendet")
        g = ablauf.gespraech
        self.assertEqual((g["zustand"], g["endgrund"]), ("beendet", "konsens"))
        self.assertTrue(ablauf.ereignisse("bericht"))
        zahl = regeln.anzahl_beitraege(ablauf.ereignisse(), ablauf.ids)
        self.assertGreaterEqual(min(zahl.values()), 3)
        folge = self.sprecher(ablauf)
        self.assertFalse(any(a == b for a, b in zip(folge, folge[1:])))

    async def test_ablehnung_fuehrt_zurueck_in_die_diskussion(self):
        ablauf = self.starte()
        await self.bis_ende(ablauf)
        erste, *rest = ablauf.ereignisse("abstimmung")
        self.assertFalse(erste["inhalt"]["konsens"])
        self.assertTrue(rest and rest[-1]["inhalt"]["konsens"])
        self.assertTrue(any(e["nr"] > erste["nr"] for e in ablauf.ereignisse("beitrag")))

    async def test_gleiches_modell_und_gleicher_anbieter_werden_nicht_vermischt(self):
        def drehbuch(a):
            if a.aufgabe in ("eroeffnung", "beitrag"):
                return beitrag(f"Beitrag von Platz {a.platz}.", notiz(f"GEHEIM-{a.platz}-ENDE", 50))

        for diskutanten in (
            [{"modell": "sim/gleich", "rolle": "Betrieb"}, {"modell": "sim/gleich", "rolle": "Recht"}],
            [{"modell": "sim/a", "rolle": "Betrieb"}, {"modell": "sim/b", "rolle": "Recht"}],
        ):
            ablauf = self.starte(drehbuch, diskutanten, rollen_modus="selbst", min_beitraege=2,
                                 beitraege_pro_kopf=2)
            await self.bis_ende(ablauf)
            for e in ablauf.ereignisse("eroeffnung", "beitrag"):
                self.assertEqual(e["inhalt"]["text"], f"Beitrag von Platz {e['platz']}.")
                self.assertEqual(e["notiz"]["position"], f"GEHEIM-{e['platz']}-ENDE")
            for a in self.sim.anfragen:
                if a.platz == "d1" and a.aufgabe == "beitrag":
                    self.assertIn("Dein Name in der Runde: Ada", a.system)
                    self.assertIn("Deine Rolle: Betrieb", a.system)

    async def test_keine_notiz_bei_anderen_oder_bei_der_leitung(self):
        def drehbuch(a):
            if a.aufgabe in ("eroeffnung", "beitrag"):
                return beitrag("Öffentlich.", notiz(f"GEHEIM-{a.platz}-ENDE", 50))

        ablauf = self.starte(drehbuch)
        await self.bis_ende(ablauf)
        self.assertIn("bericht", {a.aufgabe for a in self.sim.anfragen})
        for a in self.sim.anfragen:
            text = a.system + a.nachricht
            for p in ("d1", "d2", "d3"):
                if p != a.platz:
                    self.assertNotIn(f"GEHEIM-{p}-ENDE", text, f"{p} sichtbar für {a.platz}/{a.aufgabe}")
        self.assertTrue(any(f"GEHEIM-{a.platz}-ENDE" in a.nachricht for a in self.sim.anfragen))

    async def test_eroeffnung_und_abstimmung_sind_verdeckt(self):
        ablauf = self.starte()
        await self.bis_ende(ablauf)
        for a in self.sim.anfragen:
            if a.aufgabe == "eroeffnung":
                self.assertNotIn("(Eröffnung):", a.nachricht)
        erste = [a for a in self.sim.anfragen if a.aufgabe == "abstimmung"][:3]
        for a in erste:
            self.assertNotIn(" stimmt: ", a.nachricht)

    async def test_beitragsgrenze_greift_wenn_leitung_nie_abschliesst(self):
        drehbuch = lambda a: leitung("Ada") if a.aufgabe == "leitung" else None
        ablauf = self.starte(drehbuch)
        await self.bis_ende(ablauf)
        self.assertEqual(ablauf.gespraech["endgrund"], "limit")
        zahl = regeln.anzahl_beitraege(ablauf.ereignisse(), ablauf.ids)
        self.assertEqual(sum(zahl.values()), 24)
        self.assertGreaterEqual(min(zahl.values()), 3)  # Programm erzwingt die Mindestzahl
        self.assertTrue(ablauf.ereignisse("bericht"))

    async def test_kostengrenze_greift_und_reicht_noch_fuer_den_bericht(self):
        drehbuch = lambda a: leitung() if a.aufgabe == "leitung" else None
        ablauf = self.starte(drehbuch, kostengrenze=0.08, beitraege_pro_kopf=100)
        await self.bis_ende(ablauf)
        g = ablauf.gespraech
        self.assertEqual(g["endgrund"], "limit")
        self.assertLessEqual(g["kosten"], 0.08)
        self.assertTrue(ablauf.ereignisse("bericht"))
        self.assertLess(len(ablauf.ereignisse("beitrag")), 300)
        summe = sum(e["kosten"] for e in ablauf.ereignisse())
        self.assertAlmostEqual(summe, g["kosten"], places=9)

    async def test_winzige_kostengrenze_ruft_nichts_auf(self):
        ablauf = self.starte(kostengrenze=0.000001)
        await self.bis_ende(ablauf)
        self.assertEqual(ablauf.gespraech["endgrund"], "limit")
        self.assertEqual(self.sim.anfragen, [])

    async def test_uebersprungene_fragen_werden_annahmen_bei_allen(self):
        ablauf = self.starte()
        await self.bis_ende(ablauf, antworten_=[None, "Kein Budget."])
        punkte = ablauf.ereignisse("klaerung")[0]["inhalt"]["punkte"]
        self.assertTrue(punkte[0]["annahme"])
        spaeter = [a for a in self.sim.anfragen if a.aufgabe in ("eroeffnung", "beitrag", "leitung")]
        for a in spaeter:
            self.assertIn(f"Annahme: {punkte[0]['annahme']}", a.nachricht)
            self.assertIn("Antwort: Kein Budget.", a.nachricht)

    async def test_ohne_fragen_entfaellt_der_schritt(self):
        drehbuch = lambda a: '{"fragen": []}' if a.aufgabe == "rueckfragen" else None
        ablauf = self.starte(drehbuch)
        self.assertEqual(await ablauf.lauf(), "beendet")
        self.assertFalse(ablauf.ereignisse("fragen"))


class Eingriffe(Basis):
    async def laufend(self, **einstellungen):
        """Gespräch, das beim zweiten Diskussionsbeitrag im Modellaufruf hängt."""
        self.haengt, self.weiter = asyncio.Event(), asyncio.Event()
        ablauf = self.starte(**einstellungen)
        original, zahl = self.sim.frage, {"n": 0}

        async def frage(a):
            if a.aufgabe == "beitrag":
                zahl["n"] += 1
                if zahl["n"] == 2:
                    self.haengt.set()
                    await self.weiter.wait()
            return await original(a)

        self.sim.frage = frage
        task = asyncio.create_task(self.bis_ende(ablauf))
        await asyncio.wait_for(self.haengt.wait(), 5)
        return ablauf, task

    async def test_pause_und_fortsetzen(self):
        ablauf, task = await self.laufend()
        ablauf.pausieren()
        self.weiter.set()
        self.assertEqual(await task, "pausiert")
        self.assertEqual(len(ablauf.ereignisse("beitrag")), 2)
        ablauf.fortsetzen()
        self.assertEqual(await self.bis_ende(ablauf), "beendet")

    async def test_einwurf_gilt_ab_dem_naechsten_beitrag(self):
        ablauf, task = await self.laufend()
        ablauf.einwurf("Bedenkt die Ferienzeit.")
        self.weiter.set()
        await task
        einwurf = ablauf.ereignisse("einwurf")[0]["nr"]
        beitraege = ablauf.ereignisse("beitrag")
        self.assertLess(beitraege[1]["nr"], einwurf)
        self.assertGreater(beitraege[2]["nr"], einwurf)
        spaeter = [a for a in self.sim.anfragen if a.aufgabe == "beitrag"][2]
        self.assertIn("Auftraggeber: Bedenkt die Ferienzeit.", spaeter.nachricht)

    async def test_abbruch_waehrend_eines_aufrufs(self):
        ablauf, task = await self.laufend()
        ablauf.abbrechen()
        self.assertEqual(await task, "beendet")
        self.assertEqual(ablauf.gespraech["endgrund"], "abbruch")
        self.assertFalse(ablauf.ereignisse("bericht"))
        self.assertEqual(len(ablauf.ereignisse("beitrag")), 1)

    async def test_beenden_mit_schlussbericht(self):
        ablauf, task = await self.laufend()
        ablauf.beenden()
        self.weiter.set()
        await task
        self.assertEqual(ablauf.gespraech["endgrund"], "abbruch")
        self.assertTrue(ablauf.ereignisse("bericht"))

    async def test_einwurf_waehrend_abstimmung_macht_sie_ungueltig(self):
        ablauf = self.starte()

        def melde(e):
            if e["typ"] == "stimme" and not ablauf.ereignisse("einwurf") \
                    and not self.speicher.offene_einwuerfe(ablauf.gid):
                ablauf.einwurf("Halt, noch eine Bedingung.")

        ablauf.bei_ereignis = melde
        await self.bis_ende(ablauf)
        self.assertTrue(ablauf.ereignisse("abstimmung")[0]["inhalt"]["wegen_einwurf"])


class Fehler(Basis):
    async def test_fortsetzen_nach_absturz(self):
        with tempfile.TemporaryDirectory() as ordner:
            pfad = str(Path(ordner) / "test.sqlite")
            self.speicher.schliessen()
            self.speicher = Speicher(pfad)
            zahl = {"n": 0}

            def drehbuch(a):
                if a.aufgabe == "beitrag":
                    zahl["n"] += 1
                    if zahl["n"] == 4:
                        return RuntimeError("Absturz")

            ablauf = self.starte(drehbuch)
            with self.assertRaises(RuntimeError):
                await self.bis_ende(ablauf)
            vorher = ablauf.gespraech["kosten"]
            self.speicher.schliessen()
            self.speicher = Speicher(pfad)
            neu = Ablauf(self.speicher, ablauf.gid, Simuliert())
            self.assertEqual(await self.bis_ende(neu), "beendet")
            self.assertEqual(neu.gespraech["endgrund"], "konsens")
            self.assertGreater(neu.gespraech["kosten"], vorher)
            self.assertEqual(len(neu.ereignisse("eroeffnung")), 3)

    async def test_dreimal_ausgefallen_pausiert(self):
        def drehbuch(a):
            if a.platz == "d2" and a.aufgabe in ("eroeffnung", "beitrag"):
                return Modellfehler("Server weg", wiederholbar=True, kosten=0.0)

        ablauf = self.starte(drehbuch)
        self.assertEqual(await self.bis_ende(ablauf), "pausiert")
        self.assertEqual(len(ablauf.ereignisse("auslassung")), 3)
        # je Auslassung ein Versuch und zwei Wiederholungen
        self.assertEqual(sum(a.platz == "d2" and a.aufgabe != "rueckfragen" for a in self.sim.anfragen), 9)

    async def test_ausfall_der_leitung_pausiert_ebenfalls(self):
        def drehbuch(a):
            if a.aufgabe == "leitung":
                return Modellfehler("Server weg", kosten=0.0)

        ablauf = self.starte(drehbuch)
        self.assertEqual(await self.bis_ende(ablauf), "pausiert")
        self.assertEqual(len(ablauf.ereignisse("auslassung")), 3)
        self.assertEqual(len(ablauf.ereignisse("beitrag")), 2)  # pausiert nach dem dritten Ausfall

    async def test_zeitueberschreitung_bucht_den_schlimmsten_fall(self):
        ablauf = self.starte(zeitlimit=0.02)
        original = self.sim.frage

        async def frage(a):
            if a.platz == "d1" and a.aufgabe == "eroeffnung":
                await asyncio.sleep(1)
            return await original(a)

        self.sim.frage = frage
        await self.bis_ende(ablauf)
        ausfall = ablauf.ereignisse("auslassung")[0]
        self.assertEqual(ausfall["inhalt"]["grund"], "Zeitüberschreitung")
        self.assertGreater(ausfall["kosten"], 0)

    async def test_fataler_fehler_beendet(self):
        ablauf = self.starte(lambda a: Modellfehler("Schlüssel ungültig", fatal=True, kosten=0.0))
        await self.bis_ende(ablauf)
        self.assertEqual(ablauf.gespraech["endgrund"], "fehler")

    async def test_ohne_guthaben_pausiert_und_laesst_sich_fortsetzen(self):
        for aufgabe in ("rueckfragen", "beitrag", "abstimmung", "bericht"):
            leer = {"ja": True}

            def drehbuch(a, aufgabe=aufgabe, leer=leer):
                if leer["ja"] and a.aufgabe == aufgabe and a.platz in ("d2", "leitung"):
                    return Modellfehler("HTTP 402", kosten=0.0, guthaben="konto")

            ablauf = self.starte(drehbuch)
            self.assertEqual(await self.bis_ende(ablauf), "pausiert", aufgabe)
            self.assertFalse(ablauf.ereignisse("auslassung", "ende"), aufgabe)
            hinweis = ablauf.ereignisse("hinweis")[-1]["inhalt"]["text"]
            self.assertIn("settings/credits", hinweis)
            leer["ja"] = False  # aufgeladen
            ablauf.fortsetzen()
            self.assertEqual(await self.bis_ende(ablauf), "beendet", aufgabe)
            self.assertEqual(ablauf.gespraech["endgrund"], "konsens", aufgabe)
            self.assertEqual(len(ablauf.ereignisse("bericht")), 1)
            self.assertAlmostEqual(sum(e["kosten"] for e in ablauf.ereignisse()),
                                   ablauf.gespraech["kosten"], places=9)

    async def test_sprachhinweis_steht_am_ende_jeder_eingabe(self):
        await self.bis_ende(self.starte())
        self.assertGreater(len({a.aufgabe for a in self.sim.anfragen}), 3)
        for a in self.sim.anfragen:
            self.assertTrue(a.nachricht.endswith("Keep JSON keys and fixed values unchanged."), a.aufgabe)

    async def test_schlussbericht_ist_nie_json(self):
        steuer = "```json\n" + leitung(grund="dissens", formulierung="Strittig bleibt X.") + "\n```"
        versuche = []

        def einmal(a):
            if a.aufgabe == "bericht":
                versuche.append(a)
                return steuer if len(versuche) == 1 else "Bericht in Sätzen."

        ablauf = self.starte(einmal)
        await self.bis_ende(ablauf)
        self.assertEqual(ablauf.ereignisse("bericht")[0]["inhalt"]["text"], "Bericht in Sätzen.")
        self.assertNotIn('"aktion"', versuche[0].system)
        self.assertTrue(all('"aktion"' in a.system for a in self.sim.anfragen if a.aufgabe == "leitung"))

        ablauf = self.starte(lambda a: steuer if a.aufgabe == "bericht" else None)
        await self.bis_ende(ablauf)
        text = ablauf.ereignisse("bericht")[0]["inhalt"]["text"]
        self.assertIn("Strittig bleibt X.", text)
        self.assertNotIn("aktion", text)

    async def test_ungueltiges_json_wird_einmal_wiederholt(self):
        def drehbuch(a):
            if a.aufgabe == "beitrag" and a.platz == "d1" and "unbrauchbar" not in a.nachricht:
                return "kaputt {"

        ablauf = self.starte(drehbuch)
        await self.bis_ende(ablauf)
        self.assertFalse(ablauf.ereignisse("auslassung"))
        self.assertTrue(all(e["notiz"] for e in ablauf.ereignisse("beitrag")))

    async def test_kaputte_antwort_verraet_keine_notiz(self):
        def drehbuch(a):
            if a.platz == "d1" and a.aufgabe == "beitrag":
                return '{"notiz": {"position": "GEHEIM", "sicherheit": 9'

        ablauf = self.starte(drehbuch)
        await self.bis_ende(ablauf)
        self.assertTrue(ablauf.ereignisse("auslassung"))
        for a in self.sim.anfragen:
            self.assertNotIn("GEHEIM", a.nachricht)

    async def test_ungueltiger_name_und_frueher_abschluss(self):
        def drehbuch(a):
            if a.aufgabe == "leitung":
                if "Ada: 0" in a.nachricht:
                    return leitung(grund="dissens")
                return leitung("Niemand")

        ablauf = self.starte(drehbuch)
        await self.bis_ende(ablauf)
        texte = [e["inhalt"]["text"] for e in ablauf.ereignisse("hinweis")]
        self.assertTrue(any("zurückgewiesen" in t for t in texte))
        self.assertEqual(self.sprecher(ablauf)[:6], ["d1", "d2", "d3"] * 2)

    async def test_unlesbare_stimme_ist_keine_zustimmung(self):
        def drehbuch(a):
            if a.aufgabe == "abstimmung":
                return "ja klar" if a.platz == "d2" else '{"stimme": "zustimmung", "begruendung": ""}'

        ablauf = self.starte(drehbuch)
        await self.bis_ende(ablauf)
        self.assertNotEqual(ablauf.gespraech["endgrund"], "konsens")
        self.assertFalse(any(e["inhalt"]["konsens"] for e in ablauf.ereignisse("abstimmung")))

    async def test_nach_ablehnung_zuerst_ein_beitrag(self):
        def drehbuch(a):
            if a.aufgabe == "abstimmung":
                return '{"stimme": "ablehnung", "begruendung": "Nein."}'
            if a.aufgabe == "leitung" and "Ada: 0" not in a.nachricht and "Clara: 3" in a.nachricht:
                return leitung(grund="konsens", formulierung="X")

        ablauf = self.starte(drehbuch, beitraege_pro_kopf=5)
        await self.bis_ende(ablauf)
        folge = [e["typ"] for e in ablauf.ereignisse("beitrag", "abstimmung")]
        self.assertNotIn(("abstimmung", "abstimmung"), list(zip(folge, folge[1:])))
        self.assertEqual(ablauf.gespraech["endgrund"], "limit")

    async def test_rollen_vorschlagen_wartet_auf_bestaetigung(self):
        ablauf = self.starte(rollen_modus="vorschlagen")
        self.assertEqual(await ablauf.lauf(), "rollen")
        await self.bis_ende(ablauf)
        self.assertEqual([t["rolle"] for t in ablauf.diskutanten], ["Betrieb", "Nutzerin", "Finanzen"])


class Kleinteile(unittest.TestCase):
    def test_retten(self):
        sauber = json.dumps({"beitrag": "Nur das."})
        self.assertEqual(antworten.rette_beitrag(sauber), "Nur das.")
        self.assertEqual(antworten.rette_beitrag("Ein Satz ohne Format."), "Ein Satz ohne Format.")
        self.assertEqual(antworten.rette_beitrag('{"notiz": x, "beitrag": "Gut."}'), "Gut.")
        for heikel in ("Notiz: unsicher.\nBeitrag: ja", "Sicherheit: 40\nIch bin dafür.",
                       '{"notiz": {"position": "a"}', '{"beitrag": "abgeschn',
                       '"position": "a"', '{"notiz": {"beitrag": "x"'):
            self.assertIsNone(antworten.rette_beitrag(heikel), heikel)

    def test_noetige_plaetze(self):
        self.assertEqual(regeln.noetige_plaetze({"a": 3, "b": 0}, None), 5)
        self.assertEqual(regeln.noetige_plaetze({"a": 3, "b": 0}, "a"), 6)
        self.assertEqual(regeln.noetige_plaetze({"a": 2, "b": 2}, "a"), 4)

    def test_hinweise(self):
        platz = lambda modell, funktion: {"modell": modell, "funktion": funktion}
        sechs = [platz("x/a", "diskutant")] * 6
        self.assertEqual(len(hinweise(sechs + [platz("x/b", "leitung")])), 2)
        self.assertEqual(hinweise(sechs[:2] + [platz("y/b", "leitung")]), [])


if __name__ == "__main__":
    unittest.main()
