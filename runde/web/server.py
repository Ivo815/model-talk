"""Weboberfläche. Bindet nur an 127.0.0.1.

Start: .venv/bin/python -m runde.web.server
"""
import argparse
import asyncio
import json
import threading
import webbrowser
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .. import config
from . import dateien
from .dienst import Dienst, Eingabefehler

STATISCH = Path(__file__).parent / "static"
LOKAL = ("127.0.0.1", "localhost")


class Platz(BaseModel):
    modell: str = Field(min_length=1)
    name: str = ""
    rolle: str = ""


class Vorgaben(BaseModel):
    beitraege_pro_kopf: int = Field(8, ge=1, le=50)
    min_beitraege: int = Field(3, ge=1, le=50)
    max_woerter: int = Field(150, ge=20, le=1000)
    kostengrenze: float = Field(3.0, gt=0, le=100)
    modelle_sichtbar: bool = False
    zeitlimit: float = Field(120.0, ge=5, le=600)
    rollen_modus: str = Field("keine", pattern="^(keine|selbst|vorschlagen)$")
    ohne_datenspeicherung: bool = True
    nachdenken: str = Field("niedrig", pattern="^(niedrig|standard)$")


class Sitz(BaseModel):
    modell: str = Field(min_length=1)
    name: str = ""


class Besetzung(BaseModel):
    diskutanten: list[Sitz] = Field(min_length=2, max_length=20)
    leitung: Sitz


class Datei(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    daten: str = Field(max_length=14_000_000)  # Base64 von höchstens 10 MB


class Einrichtung(BaseModel):
    auftrag: str = ""
    kontext: str = ""
    diskutanten: list[Platz] = Field(min_length=2, max_length=20)
    leitung: Platz
    einstellungen: Vorgaben = Vorgaben()
    bestaetigt: bool = False
    uebernehme_von: int | None = None   # Neustart: Rückfragen und Antworten übernehmen


def erstelle_app(db_pfad=str(config.DATENBANK), transport=None, simulationspause=1.2, hosts=LOKAL):
    @asynccontextmanager
    async def lebenszeit(app):
        app.state.dienst = Dienst(db_pfad, transport, simulationspause)
        yield
        await app.state.dienst.schliessen()

    app = FastAPI(lifespan=lebenszeit, docs_url=None, redoc_url=None, openapi_url=None)

    def dienst():
        return app.state.dienst

    @app.middleware("http")
    async def nur_lokal(request: Request, weiter):
        """Fremde Webseiten im selben Browser dürfen nichts auslösen oder lesen."""
        host = request.headers.get("host", "")
        if host.rsplit(":", 1)[0] not in hosts:
            return JSONResponse({"fehler": "Unbekannter Host."}, status_code=403)
        if request.method not in ("GET", "HEAD"):
            herkunft = request.headers.get("origin")
            if herkunft is not None and herkunft != f"http://{host}":
                return JSONResponse({"fehler": "Fremde Herkunft."}, status_code=403)
            if not request.headers.get("content-type", "").startswith("application/json"):
                return JSONResponse({"fehler": "Erwartet JSON."}, status_code=415)
        antwort = await weiter(request)
        antwort.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'"
        antwort.headers["X-Content-Type-Options"] = "nosniff"
        antwort.headers["Cache-Control"] = "no-store"
        return antwort

    @app.exception_handler(ValueError)
    async def eingabe(request, fehler):
        return JSONResponse({"fehler": str(fehler)}, status_code=400)

    @app.exception_handler(KeyError)
    async def fehlt(request, fehler):
        return JSONResponse({"fehler": "Nicht gefunden."}, status_code=404)

    @app.exception_handler(httpx.HTTPError)
    async def netz(request, fehler):
        return JSONResponse({"fehler": "OpenRouter ist nicht erreichbar."}, status_code=502)

    @app.get("/")
    async def seite():
        return FileResponse(STATISCH / "index.html")

    app.mount("/static", StaticFiles(directory=STATISCH), name="static")

    @app.get("/api/start")
    async def start():
        return {"name": config.APP_NAME, "namen": config.NAMEN,
                "vorgaben": Vorgaben().model_dump(), "gespraeche": dienst().liste(),
                "besetzung": dienst().speicher.gemerkt("besetzung"),
                "hinweis_ab": config.HINWEIS_AB_DISKUTIERENDEN}

    @app.put("/api/besetzung")
    async def merke(daten: Besetzung):
        dienst().speicher.merke("besetzung", daten.model_dump())
        return daten

    @app.delete("/api/besetzung")
    async def vergiss():
        dienst().speicher.merke("besetzung", None)
        return {}

    @app.post("/api/datei")
    async def datei(anhang: Datei):
        return {"text": await asyncio.to_thread(dateien.text_aus, anhang.name, anhang.daten)}

    @app.get("/api/modelle")
    async def modelle():
        return await dienst().preise()

    @app.post("/api/pruefung")
    async def pruefung(daten: Einrichtung):
        return await dienst().pruefe(daten.model_dump())

    @app.post("/api/gespraeche")
    async def neu(daten: Einrichtung):
        return {"id": await dienst().neu(daten.model_dump())}

    @app.get("/api/gespraeche/{gid}")
    async def kopf(gid: int):
        return dienst().kopf(gid)

    @app.get("/api/gespraeche/{gid}/notizen")
    async def notizen(gid: int):
        return dienst().notizen(gid)

    @app.get("/api/gespraeche/{gid}/vorlage")
    async def vorlage(gid: int):
        return dienst().vorlage(gid)

    @app.get("/api/gespraeche/{gid}/export")
    async def exportiere(gid: int, notizen: bool = False):
        datei = f"{config.APP_NAME.lower()}-gespraech-{gid}.md"
        return Response(dienst().export(gid, notizen), media_type="text/markdown; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{datei}"'})

    @app.post("/api/gespraeche/{gid}/{art}")
    async def eingriff(gid: int, art: str, daten: dict):
        await dienst().eingriff(gid, art, daten)
        return dienst().status(gid)

    @app.get("/api/gespraeche/{gid}/strom")
    async def strom(gid: int, request: Request):
        dienst().speicher.gespraech(gid)  # 404, falls unbekannt
        letzte = request.headers.get("last-event-id", "")
        ab = int(letzte) + 1 if letzte.isdigit() else 1

        async def senden():
            nonlocal ab
            vorher = None
            while not await request.is_disconnected():
                status = dienst().status(gid)
                for e in dienst().ereignisse(gid, ab):
                    ab = e["nr"] + 1
                    yield f"id: {e['nr']}\nevent: ereignis\ndata: {json.dumps(e, ensure_ascii=False)}\n\n"
                if status != vorher:
                    vorher = status
                    yield f"event: status\ndata: {json.dumps(status, ensure_ascii=False)}\n\n"
                if status["zustand"] == "beendet" and not status["laeuft"]:
                    return  # der Browser schliesst die Verbindung
                await asyncio.sleep(0.25)

        return StreamingResponse(senden(), media_type="text/event-stream")

    return app


def main():
    p = argparse.ArgumentParser(description=config.APP_NAME)
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--db", default=str(config.DATENBANK))
    p.add_argument("--oeffnen", action="store_true", help="Browser beim Start öffnen")
    args = p.parse_args()
    if args.oeffnen:
        threading.Timer(1.5, webbrowser.open, [f"http://127.0.0.1:{args.port}"]).start()
    print(f"{config.APP_NAME}: http://127.0.0.1:{args.port}")
    uvicorn.run(erstelle_app(args.db), host="127.0.0.1", port=args.port,
                log_level="warning", timeout_graceful_shutdown=2)


if __name__ == "__main__":
    main()
