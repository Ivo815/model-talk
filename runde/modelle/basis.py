"""Kleine Schnittstelle zum Modellzugriff."""
from dataclasses import dataclass
from typing import Protocol


@dataclass
class Anfrage:
    modell: str
    system: str
    nachricht: str
    max_tokens: int
    aufgabe: str     # z. B. "beitrag"; echte Anbindungen brauchen das nicht
    platz: str


@dataclass
class Antwort:
    text: str
    tokens_ein: int = 0
    tokens_aus: int = 0
    kosten: float | None = 0.0   # None: unbekannt, die Reservation bleibt gebucht


class Modellfehler(Exception):
    """kosten=None heisst unbekannt; dann bleibt die Reservation gebucht."""

    def __init__(self, meldung, wiederholbar=False, fatal=False, kosten=None, warten=0.0, guthaben=None):
        super().__init__(meldung)
        self.wiederholbar = wiederholbar   # Zeitüberschreitung, Überlastung, Serverfehler
        self.fatal = fatal                 # z. B. ungültiger Schlüssel: Gespräch endet
        self.guthaben = guthaben           # "konto" oder "schluessel": Gespräch pausiert
        self.kosten = kosten
        self.warten = warten               # Sekunden vor dem nächsten Versuch


class Modellzugriff(Protocol):
    def hoechstkosten(self, anfrage: Anfrage, zusatz_tokens: int = 0) -> float: ...

    async def frage(self, anfrage: Anfrage) -> Antwort: ...
