"""Anzeigename und Vorgabewerte."""
from dataclasses import asdict, dataclass
from pathlib import Path

APP_NAME = "Modell-Talk"  # einzige Stelle für den angezeigten Namen

WURZEL = Path(__file__).resolve().parent.parent
REGELWERK = WURZEL / "modellrunde-regelwerk-v1_20261225.md"
FORMATE = WURZEL / "formate.md"
DATENBANK = WURZEL / "daten" / "gespraeche.sqlite"

NAMEN = ["Ada", "Bruno", "Clara", "Dario", "Elin", "Fabio", "Greta", "Hugo", "Ines", "Jonas"]
RESERVIERTE_NAMEN = {"auftraggeber", "leitung"}
HINWEIS_AB_DISKUTIERENDEN = 6

# Obergrenzen für die Antwortlänge in Tokens
MAX_TOKENS_LEITUNG = 800
MAX_TOKENS_BERICHT = 1500
MAX_TOKENS_ZUSATZ = 600  # Notiz und JSON-Rahmen eines Beitrags
NACHDENK_RESERVE = 3000   # zusätzlich, wenn sich das interne Nachdenken nicht abschalten lässt


@dataclass
class Einstellungen:
    beitraege_pro_kopf: int = 8          # höchstens so viele mal Zahl der Diskutierenden
    min_beitraege: int = 3               # pro Person vor einem Abschluss
    max_woerter: int = 150
    kostengrenze: float = 3.0            # USD
    modelle_sichtbar: bool = False       # erfahren die Modelle, wer hinter einem Namen steckt?
    zeitlimit: float = 120.0             # Sekunden je Aufruf
    rollen_modus: str = "keine"          # keine | selbst | vorschlagen
    ohne_datenspeicherung: bool = True   # nur Anbieter, die nichts speichern
    nachdenken: str = "niedrig"          # niedrig | standard

    def als_dict(self):
        return asdict(self)
