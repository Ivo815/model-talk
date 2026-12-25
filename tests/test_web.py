"""Weboberfläche, nur mit simulierten Modellen und ohne Netz."""
import json
import tempfile
import time
import unittest
from pathlib import Path

try:
    import httpx
    from fastapi.testclient import TestClient

    from runde.web.server import erstelle_app
except ImportError:
    erstelle_app = None

from runde.ablauf import Ablauf
from runde.speicher import Speicher


def einrichtung(**einstellungen):
    return {"auftrag": "Sollen wir beginnen?", "kontext": "",
            "diskutanten": [{"modell": f"sim/modell-{i}"} for i in (1, 2, 3)],
            "leitung": {"modell": "sim-leitung/modell"}, "einstellungen": einstellungen}


def kein_netz(request):
    raise AssertionError(f"Netzzugriff im Test: {request.url}")


@unittest.skipUnless(erstelle_app, "Webpakete fehlen: mit .venv/bin/python testen")
class Oberflaeche(unittest.TestCase):
    pause = 0.0

    def setUp(self):
        ordner = tempfile.TemporaryDirectory()
        self.addCleanup(ordner.cleanup)
        self.db = str(Path(ordner.name) / "t.sqlite")
        self.klient()

    def klient(self, pause=None, handler=kein_netz):
        app = erstelle_app(self.db, httpx.MockTransport(handler),
                           self.pause if pause is None else pause, hosts=("testserver",))
        self.client = TestClient(app)
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

    def status(self, gid):
        return self.client.portal.call(self.client.app.state.dienst.status, gid)

    def warte(self, gid, bedingung):
        for _ in range(500):
            s = self.status(gid)
            if bedingung(s):
                return s
            time.sleep(0.01)
        self.fail(f"Zustand nicht erreicht: {s}")

    def post(self, gid, art, koerper=None):
        return self.client.post(f"/api/gespraeche/{gid}/{art}", json=koerper or {})

    def strom(self, gid, kopf=None):
        text = self.client.get(f"/api/gespraeche/{gid}/strom", headers=kopf or {}).text
        ereignisse = []
        for block in text.split("\n\n"):
            zeilen = dict(z.split(": ", 1) for z in block.splitlines())
            if zeilen.get("event") == "ereignis":
                ereignisse.append(json.loads(zeilen["data"]))
        return text, ereignisse

    def starte(self, **einstellungen):
        antwort = self.client.post("/api/gespraeche", json=einrichtung(**einstellungen))
        self.assertEqual(antwort.status_code, 200, antwort.text)
        return antwort.json()["id"]

    def test_ganzer_weg_mit_rollen_und_rueckfragen(self):
        gid = self.starte(rollen_modus="vorschlagen")
        self.warte(gid, lambda s: s["wartet_auf"] == "rollen")
        self.assertEqual(self.post(gid, "antworten", {"antworten": []}).status_code, 400)
        self.post(gid, "rollen", {"rollen": {"d1": "Betrieb", "d2": "Recht", "d3": ""}})
        self.warte(gid, lambda s: s["wartet_auf"] == "antworten")
        self.assertEqual(self.post(gid, "antworten", {"antworten": [None, "Nein."]}).status_code, 200)
        s = self.warte(gid, lambda s: s["zustand"] == "beendet" and not s["laeuft"])
        self.assertEqual(s["endgrund"], "konsens")

        text, ereignisse = self.strom(gid)
        typen = [e["typ"] for e in ereignisse]
        self.assertIn("bericht", typen)
        self.assertEqual(typen[-1], "ende")
        self.assertNotIn("notiz", text)
        self.assertNotIn("staerkstes_gegenargument", text)
        # Nach einem Verbindungsabbruch kommt nur, was noch fehlt.
        _, rest = self.strom(gid, {"Last-Event-ID": str(ereignisse[-3]["nr"])})
        self.assertEqual([e["nr"] for e in rest], [e["nr"] for e in ereignisse[-2:]])

    def bis_diskussion(self, **einstellungen):
        self.klient(pause=0.05)
        gid = self.starte(**einstellungen)
        self.warte(gid, lambda s: s["wartet_auf"] == "antworten")
        self.post(gid, "antworten", {"antworten": ["", ""]})
        self.warte(gid, lambda s: s["beitraege"] >= 1)
        return gid

    def test_pause_einwurf_fortsetzen_abbruch(self):
        gid = self.bis_diskussion()
        self.post(gid, "pause")
        s = self.warte(gid, lambda s: s["zustand"] == "pausiert" and not s["laeuft"])
        self.assertEqual(self.post(gid, "einwurf", {"text": "  "}).status_code, 400)
        self.post(gid, "einwurf", {"text": "Bitte die Kosten beachten."})
        self.assertEqual(self.status(gid)["einwuerfe_wartend"], ["Bitte die Kosten beachten."])
        self.post(gid, "fortsetzen")
        self.warte(gid, lambda n: n["beitraege"] > s["beitraege"])
        self.post(gid, "abbrechen")
        s = self.warte(gid, lambda s: s["zustand"] == "beendet" and not s["laeuft"])
        self.assertEqual(s["endgrund"], "abbruch")
        _, ereignisse = self.strom(gid)
        self.assertIn("einwurf", [e["typ"] for e in ereignisse])
        self.assertNotIn("bericht", [e["typ"] for e in ereignisse])
        self.assertEqual(self.post(gid, "einwurf", {"text": "spät"}).status_code, 400)

    def test_beenden_aus_der_pause_mit_bericht(self):
        gid = self.bis_diskussion()
        self.post(gid, "pause")
        self.warte(gid, lambda s: s["zustand"] == "pausiert" and not s["laeuft"])
        self.post(gid, "beenden")
        self.warte(gid, lambda s: s["zustand"] == "beendet" and not s["laeuft"])
        self.assertIn("bericht", [e["typ"] for e in self.strom(gid)[1]])

    def test_nach_neustart_fortsetzen(self):
        gid = self.bis_diskussion()
        self.client.__exit__(None, None, None)
        self.klient()
        s = self.status(gid)
        self.assertTrue(s["unterbrochen"])
        self.assertEqual(self.client.get("/api/start").json()["offene"][0]["id"], gid)
        self.post(gid, "fortsetzen")
        self.warte(gid, lambda s: s["zustand"] == "beendet" and not s["laeuft"])

    def test_fremde_seiten_loesen_nichts_aus(self):
        daten = json.dumps(einrichtung())
        fremd = self.client.post("/api/gespraeche", content=daten, headers={
            "Content-Type": "application/json", "Origin": "http://boese.example"})
        self.assertEqual(fremd.status_code, 403)
        formular = self.client.post("/api/gespraeche", content=daten, headers={"Content-Type": "text/plain"})
        self.assertEqual(formular.status_code, 415)
        self.assertEqual(self.client.get("/api/start", headers={"Host": "boese.example"}).status_code, 403)
        self.assertEqual(self.client.get("/api/start").json()["offene"], [])

    def test_echter_start_braucht_bestaetigung(self):
        aufrufe = []

        def handler(request):
            aufrufe.append(request.url.path)
            preis = {"prompt": "0.000001", "completion": "0.000002"}
            return httpx.Response(200, json={"data": [
                {"id": m, "pricing": preis, "supported_parameters": []} for m in ("x/a", "x/b", "y/l")]})

        self.klient(handler=handler)
        daten = einrichtung()
        daten["diskutanten"] = [{"modell": "x/a"}, {"modell": "x/b"}]
        daten["leitung"] = {"modell": "y/l"}
        pruefung = self.client.post("/api/pruefung", json=daten).json()
        self.assertTrue(pruefung["echt"])
        self.assertGreater(pruefung["schaetzung"], 0)
        antwort = self.client.post("/api/gespraeche", json=daten)
        self.assertEqual(antwort.status_code, 400)
        self.assertIn("Bestätigung", antwort.json()["fehler"])
        self.assertTrue(all(p.endswith("/models") for p in aufrufe))
        daten["leitung"] = {"modell": "y/gibtsnicht"}
        self.assertEqual(self.client.post("/api/pruefung", json=daten).status_code, 400)

    def test_oberflaeche_fuehrt_nie_html_aus(self):
        skript = (Path(__file__).parent.parent / "runde/web/static/app.js").read_text(encoding="utf-8")
        for verboten in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("):
            self.assertNotIn(verboten, skript)


if __name__ == "__main__":
    unittest.main()
