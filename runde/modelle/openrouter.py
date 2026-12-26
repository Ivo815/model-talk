"""Anbindung an OpenRouter.

Preise und Fähigkeiten stammen ausschliesslich aus der Modellliste von OpenRouter.
Der Schlüssel steht nur im Kopf der Anfrage; er wird nie gespeichert oder ausgegeben.
"""
import os

import httpx

from .. import config
from .basis import Anfrage, Antwort, Modellfehler

BASIS = "https://openrouter.ai/api/v1"
STUFEN = ["none", "minimal", "low", "medium", "high", "xhigh", "max"]


def schluessel(pfad=config.WURZEL / ".env"):
    wert = os.environ.get("OPENROUTER_API_KEY", "")
    if not wert and pfad.exists():
        for zeile in pfad.read_text(encoding="utf-8-sig").splitlines():
            name, trenner, inhalt = zeile.partition("=")
            if trenner and name.strip().removeprefix("export ").strip() == "OPENROUTER_API_KEY":
                wert = inhalt.strip().strip("\"'")
    return wert.strip()


# ---------- Antwortschemas ----------

def _objekt(**felder):
    return {"type": "object", "properties": felder, "required": list(felder), "additionalProperties": False}


_TEXT = {"type": "string"}
_LISTE = {"type": "array", "items": _TEXT}
_BEITRAG = _objekt(
    notiz=_objekt(position=_TEXT, sicherheit={"type": "integer"}, geaendert={"type": "boolean"},
                  ausloeser=_TEXT, staerkstes_gegenargument=_TEXT),
    beitrag=_TEXT)
SCHEMAS = {
    "beitrag": _BEITRAG,
    "eroeffnung": _BEITRAG,
    "rueckfragen": _objekt(fragen=_LISTE),
    "buendeln": _objekt(fragen=_LISTE),
    "annahmen": _objekt(annahmen=_LISTE),
    "abstimmung": _objekt(stimme={"type": "string", "enum": ["zustimmung", "vorbehalt", "ablehnung"]},
                          begruendung=_TEXT),
    "leitung": _objekt(
        aktion={"type": "string", "enum": ["wort_erteilen", "abschluss_vorschlagen"]},
        naechster=_TEXT, zwischenfrage=_TEXT,
        grund={"type": "string", "enum": ["konsens", "dissens", "erschoepft", ""]},
        formulierung=_TEXT, begruendung=_TEXT),
}
OHNE_FESTES_SCHEMA = {"rollen"}  # Schlüssel sind die Namen am Tisch


# ---------- Modellliste ----------

async def lade_modelle(transport=None):
    """Öffentliche Liste, ohne Schlüssel und kostenlos."""
    async with httpx.AsyncClient(transport=transport, timeout=60) as client:
        antwort = await client.get(f"{BASIS}/models")
        antwort.raise_for_status()
        return {m["id"]: m for m in antwort.json()["data"]}


def preise(modell, tokens_ein=0):
    """(USD je Eingabe-Token, je Ausgabe-Token, je Aufruf), jeweils der teuerste zutreffende."""
    roh = modell["pricing"]
    stufen = [roh] + [s for s in roh.get("overrides") or []
                      if s.get("min_prompt_tokens", 0) <= tokens_ein]

    def hoechster(*felder):
        return max((float(s[f]) for s in stufen for f in felder if s.get(f) not in (None, "")), default=0.0)

    ein = hoechster("prompt", "input_cache_write")
    aus = hoechster("completion", "internal_reasoning")
    return ein, aus, hoechster("request")


def nachdenken(modell, wunsch):
    """(Parameter «reasoning» oder None, ob trotzdem nachgedacht werden kann)."""
    angaben = modell.get("reasoning")
    if not angaben or "reasoning" not in modell.get("supported_parameters", []):
        return None, bool(angaben)
    aktiv = angaben.get("mandatory") or angaben.get("default_enabled", True)
    if wunsch != "niedrig":
        return None, bool(aktiv)
    stufen = [s for s in angaben.get("supported_efforts") or [] if s in STUFEN]
    if stufen:
        stufe = min(stufen, key=STUFEN.index)
        if stufe == "none" and angaben.get("mandatory"):
            stufe = min((s for s in stufen if s != "none"), key=STUFEN.index, default=None)
        if stufe:
            return {"effort": stufe}, stufe != "none"
    if not angaben.get("mandatory") and aktiv:
        return {"enabled": False}, False
    return None, bool(aktiv)


def pruefe_modelle(modelle, ids):
    """Fehlermeldungen für unbekannte oder nicht berechenbare Modelle."""
    meldungen = []
    for mid in dict.fromkeys(ids):
        if mid not in modelle:
            meldungen.append(f"Unbekanntes Modell: {mid}")
        elif min(preise(modelle[mid])) < 0:
            meldungen.append(f"{mid} hat keinen festen Preis und lässt sich nicht begrenzen.")
    return meldungen


def schaetze_gespraech(modelle, diskutanten, leitung, beitraege_pro_kopf, zeichen=0):
    """Grobe Schätzung eines Gesprächs in USD, mit einer Abstimmung."""
    n = len(diskutanten)
    # Mittlere Länge der Eingabe in Tokens; Auftrag und Kontext gehen bei jedem Aufruf mit.
    verlauf = 2500 + 250 * n * beitraege_pro_kopf // 2 + zeichen // 4

    def aufruf(mid, ausgabe):
        ein, aus, fest = preise(modelle[mid])
        _, denkt = nachdenken(modelle[mid], "niedrig")
        return verlauf * ein + (ausgabe + (800 if denkt else 0)) * aus + fest

    diskutieren = sum(aufruf(m, 400) * (beitraege_pro_kopf + 3) for m in diskutanten)
    leiten = aufruf(leitung, 200) * (n * beitraege_pro_kopf + 4) + aufruf(leitung, 900)
    return diskutieren + leiten


class OpenRouter:
    def __init__(self, key, modelle, einstellungen, transport=None):
        if not key:
            raise ValueError("Kein Schlüssel: OPENROUTER_API_KEY fehlt in .env.")
        self._key = key
        self.modelle = modelle
        self.einstellungen = einstellungen
        self.client = httpx.AsyncClient(
            base_url=BASIS, transport=transport, timeout=httpx.Timeout(None, connect=20),
            headers={"Authorization": f"Bearer {key}"})

    async def schliessen(self):
        await self.client.aclose()

    async def schluessel_info(self):
        """Kostenlos: prüft den Schlüssel und liefert dessen Limit."""
        antwort = await self.client.get("/key")
        if antwort.status_code != 200:
            raise ValueError(f"Schlüssel wurde nicht angenommen (HTTP {antwort.status_code}).")
        return antwort.json()["data"]

    def _modell(self, mid):
        if mid not in self.modelle:
            raise Modellfehler(f"Unbekanntes Modell: {mid}", kosten=0.0)
        return self.modelle[mid]

    def _max_tokens(self, anfrage):
        modell = self._modell(anfrage.modell)
        _, denkt = nachdenken(modell, self.einstellungen["nachdenken"])
        gesamt = anfrage.max_tokens + (config.NACHDENK_RESERVE if denkt else 0)
        deckel = (modell.get("top_provider") or {}).get("max_completion_tokens")
        return min(gesamt, deckel) if deckel else gesamt

    def hoechstkosten(self, anfrage, zusatz_tokens=0):
        # Vorsichtig: zwei Zeichen je Token (Deutsch braucht meist eher drei bis vier).
        tokens = (len(anfrage.system) + len(anfrage.nachricht)) // 2 + 200 + zusatz_tokens
        ein, aus, fest = preise(self._modell(anfrage.modell), tokens)
        return tokens * ein + self._max_tokens(anfrage) * aus + fest

    def koerper(self, anfrage):
        modell = self._modell(anfrage.modell)
        kann = modell.get("supported_parameters", [])
        ein, aus, _ = preise({"pricing": {k: v for k, v in modell["pricing"].items() if k != "overrides"}})
        # Höchstpreis in USD je Million Tokens: kein teurerer Anbieter als in der Liste.
        anbieter = {"require_parameters": True,
                    "max_price": {"prompt": round(ein * 1e6, 6), "completion": round(aus * 1e6, 6)}}
        if self.einstellungen["ohne_datenspeicherung"]:
            anbieter["data_collection"] = "deny"
        feld = "max_completion_tokens" if "max_completion_tokens" in kann else "max_tokens"
        koerper = {
            "model": anfrage.modell,
            "messages": [{"role": "system", "content": anfrage.system},
                         {"role": "user", "content": anfrage.nachricht}],
            feld: self._max_tokens(anfrage),
            "provider": anbieter,
        }
        denken, _ = nachdenken(modell, self.einstellungen["nachdenken"])
        if denken:
            koerper["reasoning"] = denken
        schema = SCHEMAS.get(anfrage.aufgabe)
        if schema and "structured_outputs" in kann:
            koerper["response_format"] = {"type": "json_schema", "json_schema": {
                "name": anfrage.aufgabe, "strict": True, "schema": schema}}
        elif (schema or anfrage.aufgabe in OHNE_FESTES_SCHEMA) and "response_format" in kann:
            koerper["response_format"] = {"type": "json_object"}
        return koerper

    async def frage(self, anfrage: Anfrage):
        koerper = self.koerper(anfrage)
        try:
            antwort = await self.client.post("/chat/completions", json=koerper)
        except (httpx.ConnectError, httpx.ConnectTimeout):
            raise Modellfehler("Keine Verbindung zu OpenRouter", wiederholbar=True, kosten=0.0) from None
        except httpx.HTTPError as fehler:
            raise Modellfehler(f"Verbindungsfehler ({type(fehler).__name__})", wiederholbar=True) from None
        try:
            daten = antwort.json()
            assert isinstance(daten, dict)
        except (ValueError, AssertionError):
            daten = {}

        verbrauch = daten.get("usage") or {}
        kosten = verbrauch.get("cost")
        wahl = (daten.get("choices") or [{}])[0]
        fehler = daten.get("error") or wahl.get("error")
        if antwort.status_code != 200 or fehler or not daten.get("choices") \
                or wahl.get("finish_reason") == "error":
            raise self._fehler(antwort, fehler or {}, kosten)

        return Antwort(
            text=(wahl.get("message") or {}).get("content") or "",
            tokens_ein=verbrauch.get("prompt_tokens") or 0,
            tokens_aus=verbrauch.get("completion_tokens") or 0,
            kosten=None if kosten is None else float(kosten),
        )

    def _fehler(self, antwort, fehler, kosten):
        status = antwort.status_code
        code = status if status != 200 else fehler.get("code")
        code = code if isinstance(code, int) else 502
        meldung = str(fehler.get("message") or "Antwort ohne Inhalt").replace(self._key, "***")[:300]
        angaben = fehler.get("metadata") or {}
        wartet_auf_budget = code == 402 and angaben.get("limit_source") == "openrouter_in_flight_budget"
        wiederholbar = wartet_auf_budget or code in (408, 429) or code >= 500
        if kosten is None and status != 200 and code in (400, 401, 402, 403, 404, 413, 422, 429, 503, 529):
            kosten = 0.0  # vor der Erzeugung abgewiesen
        try:
            warten = min(float(antwort.headers.get("retry-after", "")), 30.0)
        except ValueError:
            warten = 2.0 if code in (429, 503, 529) else 0.0
        guthaben = None
        if code == 402 and not wartet_auf_budget:
            guthaben = "schluessel" if angaben.get("limit_source") == "openrouter_key_limit" else "konto"
        return Modellfehler(
            f"HTTP {code}: {meldung}", wiederholbar=wiederholbar, fatal=code == 401,
            kosten=None if kosten is None else float(kosten), warten=warten, guthaben=guthaben)
