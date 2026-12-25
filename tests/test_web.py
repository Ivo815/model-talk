"""Weboberfläche, nur mit simulierten Modellen und ohne Netz."""
import base64
import json
import tempfile
import time
import unittest
from pathlib import Path

try:
    import httpx
    from fastapi.testclient import TestClient

    from runde.modelle import openrouter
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
def kleine_pdf(text):
    strom = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
    objekte = [b"<< /Type /Catalog /Pages 2 0 R >>",
               b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
               b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
               b"/Resources << /Font << /F1 5 0 R >> >> >>",
               b"<< /Length %d >>\nstream\n%s\nendstream" % (len(strom), strom),
               b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    pdf, stellen = b"%PDF-1.4\n", []
    for nr, inhalt in enumerate(objekte, 1):
        stellen.append(len(pdf))
        pdf += b"%d 0 obj\n%s\nendobj\n" % (nr, inhalt)
    tabelle = b"".join(b"%010d 00000 n \n" % s for s in stellen)
    return pdf + (b"xref\n0 6\n0000000000 65535 f \n%strailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF"
                  % (tabelle, len(pdf)))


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
        self.assertEqual(self.client.get("/api/start").json()["gespraeche"][0]["id"], gid)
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
        self.assertEqual(self.client.get("/api/start").json()["gespraeche"], [])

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

    def fertiges_gespraech(self, **einstellungen):
        gid = self.starte(**einstellungen)
        self.warte(gid, lambda s: s["wartet_auf"] == "antworten")
        self.post(gid, "antworten", {"antworten": ["Ja.", "Nein."]})
        self.warte(gid, lambda s: s["zustand"] == "beendet" and not s["laeuft"])
        return gid

    def test_notizen_nur_auf_eigene_abfrage(self):
        gid = self.fertiges_gespraech()
        liste = self.client.get(f"/api/gespraeche/{gid}/notizen").json()
        self.assertEqual({n["typ"] for n in liste}, {"eroeffnung", "beitrag"})
        self.assertTrue(all(n["notiz"]["position"] for n in liste))
        self.assertTrue(any(n["notiz"]["geaendert"] and n["notiz"]["ausloeser"] for n in liste))
        self.assertNotIn("notiz", self.strom(gid)[0])
        self.assertEqual(self.client.get("/api/gespraeche/99/notizen").status_code, 404)

    def test_export_mit_und_ohne_notizen(self):
        gid = self.fertiges_gespraech()
        ohne = self.client.get(f"/api/gespraeche/{gid}/export")
        self.assertIn("attachment", ohne.headers["content-disposition"])
        for teil in ("## Auftrag", "### Ada (Eröffnung)", "(Beitrag 1)", "## Schlussbericht", "Konsens"):
            self.assertIn(teil, ohne.text)
        self.assertNotIn("Notiz:", ohne.text)
        mit = self.client.get(f"/api/gespraeche/{gid}/export?notizen=true").text
        self.assertIn("Notiz:", mit)
        self.assertIn("Position geändert", mit)

    def test_export_entschaerft_modelltext(self):
        from runde.web.export import sicher
        roh = '<img src=x> ![a](http://boese.example/x) [b](javascript:1)'
        heraus = sicher(roh)
        self.assertNotIn("<img", heraus)
        self.assertNotIn("](", heraus.replace("]\\(", ""))

    def test_neustart_mit_denselben_einstellungen_und_getauschten_rollen(self):
        gid = self.fertiges_gespraech(rollen_modus="keine", max_woerter=90, kostengrenze=1.5)
        # Rolle nachträglich setzen, wie sie bei «selbst vergeben» gespeichert wäre.
        self.client.portal.call(self.client.app.state.dienst.speicher.setze_rolle, gid, "d1", "Betrieb")
        vorlage = self.client.get(f"/api/gespraeche/{gid}/vorlage").json()
        self.assertTrue(vorlage.pop("simulation"))
        self.assertEqual(vorlage["einstellungen"]["rollen_modus"], "selbst")
        self.assertEqual((vorlage["einstellungen"]["max_woerter"], vorlage["auftrag"]),
                         (90, "Sollen wir beginnen?"))
        rollen = [d["rolle"] for d in vorlage["diskutanten"]]
        for platz, rolle in zip(vorlage["diskutanten"], rollen[-1:] + rollen[:-1]):
            platz["rolle"] = rolle
        neu = self.client.post("/api/gespraeche", json=vorlage).json()["id"]
        tisch = self.client.get(f"/api/gespraeche/{neu}").json()["teilnehmer"]
        self.assertEqual([t["rolle"] for t in tisch[:3]], ["", "Betrieb", ""])
        self.assertEqual([t["name"] for t in tisch[:3]], ["Ada", "Bruno", "Clara"])

    def test_neustart_uebernimmt_rueckfragen_und_antworten(self):
        gid = self.fertiges_gespraech()
        vorlage = self.client.get(f"/api/gespraeche/{gid}/vorlage").json()
        self.assertEqual(vorlage["rueckfragen"], 2)
        neu = self.client.post("/api/gespraeche", json={**vorlage, "uebernehme_von": gid}).json()["id"]
        self.warte(neu, lambda s: s["zustand"] == "beendet" and not s["laeuft"])  # ohne neue Eingabe
        punkte = lambda g: next(e["inhalt"]["punkte"] for e in self.strom(g)[1] if e["typ"] == "klaerung")
        self.assertEqual(punkte(neu), punkte(gid))
        self.assertNotIn("fragen", [e["typ"] for e in self.strom(neu)[1]])
        # Ohne Übernahme wird wieder gefragt.
        frisch = self.client.post("/api/gespraeche", json=vorlage).json()["id"]
        self.warte(frisch, lambda s: s["wartet_auf"] == "antworten")
        unbekannt = self.client.post("/api/gespraeche", json={**vorlage, "uebernehme_von": 999})
        self.assertEqual(unbekannt.status_code, 404)

    def test_rollen_bei_den_rueckfragen_eintragen(self):
        gid = self.starte(rollen_modus="keine")
        self.warte(gid, lambda s: s["wartet_auf"] == "antworten")
        ids = [t["id"] for t in self.client.get(f"/api/gespraeche/{gid}").json()["teilnehmer"]
               if t["funktion"] == "diskutant"]
        antwort = self.client.post(f"/api/gespraeche/{gid}/antworten",
                                   json={"antworten": ["", ""], "rollen": {ids[0]: "Gewerkschaft", "leitung": "x", ids[1]: " "}})
        self.assertEqual(antwort.status_code, 200)
        self.warte(gid, lambda s: s["zustand"] == "beendet" and not s["laeuft"])
        rollen = {t["id"]: t["rolle"] for t in self.client.get(f"/api/gespraeche/{gid}").json()["teilnehmer"]}
        self.assertEqual(rollen[ids[0]], "Gewerkschaft")
        self.assertFalse(rollen[ids[1]])
        self.assertFalse(rollen["leitung"])
        self.assertIn("Gewerkschaft", self.client.get(f"/api/gespraeche/{gid}/export").text)

    def test_text_aus_dateien(self):
        def lade(name, inhalt):
            return self.client.post("/api/datei", json={"name": name, "daten": base64.b64encode(inhalt).decode()})

        self.assertEqual(lade("a.md", "# Grüße\r\nZeile".encode()).json()["text"], "# Grüße\nZeile")
        self.assertEqual(lade("a.TXT", "Zürich".encode("cp1252")).json()["text"], "Zürich")
        self.assertEqual(lade("a.pdf", kleine_pdf("Hallo aus der PDF")).json()["text"], "Hallo aus der PDF")
        for name, inhalt in (("a.docx", b"x"), ("a.txt", b"\x00\x01"), ("a.txt", b"  "), ("a.pdf", b"kein pdf"),
                             ("a.pdf", kleine_pdf("")), ("a.txt", b"x" * 200_001)):
            antwort = lade(name, inhalt)
            self.assertEqual(antwort.status_code, 400, name)
            self.assertTrue(antwort.json()["fehler"])

    def test_schaetzung_beruecksichtigt_den_kontext(self):
        modelle = {m: {"id": m, "pricing": {"prompt": "0.000003", "completion": "0.000015"}} for m in ("a/x", "b/y")}
        ohne, mit = (openrouter.schaetze_gespraech(modelle, ["a/x", "b/y"], "a/x", 8, z) for z in (0, 40_000))
        self.assertGreater(mit, ohne + 0.5)

    def test_besetzung_bleibt_bis_zum_loeschen(self):
        besetzung = {"diskutanten": [{"modell": "a/modell-5.5", "name": "Ada"}, {"modell": "b/modell-2", "name": ""}],
                     "leitung": {"modell": "c/leitung-1", "name": ""}}
        self.assertIsNone(self.client.get("/api/start").json()["besetzung"])
        self.assertEqual(self.client.put("/api/besetzung", json=besetzung).status_code, 200)
        self.client.__exit__(None, None, None)
        self.klient()  # übersteht den Neustart des Servers
        self.assertEqual(self.client.get("/api/start").json()["besetzung"], besetzung)
        fremd = self.client.put("/api/besetzung", json=besetzung, headers={"Origin": "http://boese.example"})
        self.assertEqual(fremd.status_code, 403)
        self.assertEqual(self.client.request("DELETE", "/api/besetzung", json={}).status_code, 200)
        self.assertIsNone(self.client.get("/api/start").json()["besetzung"])

    def test_oberflaeche_fuehrt_nie_html_aus(self):
        ordner = Path(__file__).parent.parent / "runde/web/static"
        skript = "".join(p.read_text(encoding="utf-8") for p in ordner.glob("*.js"))
        for verboten in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("):
            self.assertNotIn(verboten, skript)


if __name__ == "__main__":
    unittest.main()
