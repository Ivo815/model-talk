"""Anbindung prüfen, ohne Netz: alle Anfragen beantwortet eine Attrappe."""
import json
import unittest

try:
    import httpx

    from runde.modelle import openrouter
except ImportError:
    httpx = openrouter = None

from runde.ablauf import Ablauf, neues_gespraech
from runde.config import NACHDENK_RESERVE, Einstellungen
from runde.modelle.basis import Anfrage, Modellfehler
from runde.speicher import Speicher

GEHEIM = "sk-or-test-geheim"


def modell(mid, params=("max_tokens", "response_format", "structured_outputs"), reasoning=None, **preis):
    return {"id": mid, "pricing": {"prompt": "0.000001", "completion": "0.000004", **preis},
            "supported_parameters": list(params), "reasoning": reasoning, "top_provider": {}}


MODELLE = {m["id"]: m for m in (
    modell("test/a"), modell("test/b"), modell("test/leitung"),
    modell("test/denker", ("max_completion_tokens", "reasoning", "response_format"),
           {"mandatory": True, "supported_efforts": ["high", "low"]}),
    modell("test/abschaltbar", ("max_tokens", "reasoning"),
           {"mandatory": False, "supported_efforts": ["high", "none"]}),
)}


def anfrage(mid="test/a", aufgabe="beitrag"):
    return Anfrage(mid, "System", "Nachricht", 1000, aufgabe, "d1")


def erfolg(text, kosten=0.001):
    nutzung = {"prompt_tokens": 100, "completion_tokens": 50}
    if kosten is not None:
        nutzung["cost"] = kosten
    return httpx.Response(200, json={"choices": [{"message": {"content": text}, "finish_reason": "stop"}],
                                     "usage": nutzung})


@unittest.skipUnless(httpx, "httpx fehlt: mit .venv/bin/python testen")
class Anbindung(unittest.IsolatedAsyncioTestCase):
    def zugriff(self, handler, **einstellungen):
        z = openrouter.OpenRouter(GEHEIM, MODELLE, Einstellungen(**einstellungen).als_dict(),
                                  transport=httpx.MockTransport(handler))
        self.addAsyncCleanup(z.schliessen)
        return z

    async def test_anfrage_enthaelt_grenzen_und_datenschutz(self):
        gesehen = []
        z = self.zugriff(lambda r: (gesehen.append(r), erfolg("{}"))[1])
        antwort = await z.frage(anfrage())
        koerper = json.loads(gesehen[0].content)
        self.assertEqual(gesehen[0].headers["authorization"], f"Bearer {GEHEIM}")
        self.assertNotIn(GEHEIM, gesehen[0].content.decode())
        self.assertEqual(koerper["provider"], {"require_parameters": True, "data_collection": "deny",
                                               "max_price": {"prompt": 1.0, "completion": 4.0}})
        self.assertEqual(koerper["max_tokens"], 1000)
        self.assertEqual(koerper["response_format"]["type"], "json_schema")
        self.assertEqual((antwort.kosten, antwort.tokens_ein), (0.001, 100))

    async def test_nachdenken(self):
        z = self.zugriff(lambda r: erfolg("{}"), ohne_datenspeicherung=False)
        pflicht = z.koerper(anfrage("test/denker"))
        self.assertEqual(pflicht["reasoning"], {"effort": "low"})
        self.assertEqual(pflicht["max_completion_tokens"], 1000 + NACHDENK_RESERVE)
        self.assertEqual(pflicht["response_format"], {"type": "json_object"})
        self.assertNotIn("data_collection", pflicht["provider"])
        aus = z.koerper(anfrage("test/abschaltbar"))
        self.assertEqual((aus["reasoning"], aus["max_tokens"]), ({"effort": "none"}, 1000))
        self.assertNotIn("response_format", aus)

    def test_preisstufen_und_pruefung(self):
        teuer = modell("x/y", overrides=[{"min_prompt_tokens": 1000, "prompt": "0.000002"}])
        self.assertEqual(openrouter.preise(teuer, 10)[0], 0.000001)
        self.assertEqual(openrouter.preise(teuer, 5000)[0], 0.000002)
        fehler = openrouter.pruefe_modelle({"x/r": modell("x/r", prompt="-1")}, ["x/r", "x/neu"])
        self.assertEqual(len(fehler), 2)

    async def test_fehlerarten(self):
        faelle = [
            # Antwort, wiederholbar, fatal, Kosten
            (httpx.Response(401, json={"error": {"code": 401, "message": "nein"}}), False, True, 0.0),
            (httpx.Response(402, json={"error": {"code": 402, "message": "leer"}}), False, False, 0.0),
            (httpx.Response(429, json={"error": {"code": 429, "message": "warte"}}), True, False, 0.0),
            (httpx.Response(404, json={"error": {"code": 404, "message": "kein Anbieter"}}), False, False, 0.0),
            (httpx.Response(502, text="<html>"), True, False, None),
            (httpx.Response(200, json={"error": {"code": 502, "message": "mittendrin"}}), True, False, None),
        ]
        for antwort, wiederholbar, fatal, kosten in faelle:
            z = self.zugriff(lambda r, a=antwort: a)
            with self.assertRaises(Modellfehler) as f:
                await z.frage(anfrage())
            e = f.exception
            self.assertEqual((e.wiederholbar, e.fatal, e.kosten), (wiederholbar, fatal, kosten), str(e))

    async def test_fehlendes_guthaben_wird_unterschieden(self):
        for angaben, erwartet in (({}, "konto"), ({"limit_source": "openrouter_key_limit"}, "schluessel")):
            koerper = {"error": {"code": 402, "message": "leer", "metadata": angaben}}
            z = self.zugriff(lambda r, k=koerper: httpx.Response(402, json=k))
            with self.assertRaises(Modellfehler) as f:
                await z.frage(anfrage())
            self.assertEqual(f.exception.guthaben, erwartet)

    async def test_schluessel_erscheint_nie_in_meldungen(self):
        z = self.zugriff(lambda r: httpx.Response(400, json={"error": {"message": f"Key {GEHEIM} falsch"}}))
        with self.assertRaises(Modellfehler) as f:
            await z.frage(anfrage())
        self.assertNotIn(GEHEIM, str(f.exception))

    async def test_ganzes_gespraech_ueber_die_anbindung(self):
        def handler(request):
            koerper = json.loads(request.content)
            form = koerper.get("response_format", {}).get("json_schema", {}).get("name")
            text = {
                "rueckfragen": '{"fragen": []}',
                "eroeffnung": json.dumps({"notiz": {"position": "p", "sicherheit": 50, "geaendert": False,
                                                    "ausloeser": "", "staerkstes_gegenargument": "g"},
                                          "beitrag": "Los."}),
                "abstimmung": '{"stimme": "zustimmung", "begruendung": ""}',
            }.get(form)
            if form == "beitrag":
                text = text or json.dumps({"notiz": {"position": "p", "sicherheit": 60, "geaendert": False,
                                                     "ausloeser": "", "staerkstes_gegenargument": "g"},
                                           "beitrag": "Weiter."})
            if form == "leitung":
                fertig = koerper["messages"][1]["content"].count(": Weiter.") >= 2
                text = json.dumps({"aktion": "abschluss_vorschlagen" if fertig else "wort_erteilen",
                                   "naechster": "Ada", "zwischenfrage": "", "begruendung": "",
                                   "grund": "konsens" if fertig else "", "formulierung": "Ja."})
            return erfolg(text or "Bericht.", kosten=None if form is None else 0.001)

        speicher = Speicher(":memory:")
        self.addCleanup(speicher.schliessen)
        e = Einstellungen(min_beitraege=1, beitraege_pro_kopf=2)
        gid = neues_gespraech(speicher, "Auftrag", "", [{"modell": "test/a"}, {"modell": "test/b"}],
                              {"modell": "test/leitung"}, e)
        ablauf = Ablauf(speicher, gid, self.zugriff(handler))
        self.assertEqual(await ablauf.lauf(), "beendet")
        self.assertEqual(ablauf.gespraech["endgrund"], "konsens")
        # Der Bericht kam ohne Kostenangabe: dafür bleibt die Reservation gebucht.
        self.assertGreater(ablauf.ereignisse("bericht")[0]["kosten"], 0.001)
        self.assertNotIn(GEHEIM, "".join(speicher.db.iterdump()))


if __name__ == "__main__":
    unittest.main()
