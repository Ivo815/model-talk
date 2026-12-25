#!/usr/bin/env python3
"""Ein Gespräch im Terminal führen (Schritt 1: nur simulierte Modelle)."""
import argparse
import asyncio
import textwrap

from runde import config
from runde.ablauf import Ablauf, hinweise, neues_gespraech
from runde.modelle.simuliert import Simuliert
from runde.speicher import Speicher


def argumente():
    p = argparse.ArgumentParser(description=f"{config.APP_NAME} in der Konsole, mit simulierten Modellen")
    p.add_argument("--auftrag", help="Worüber diskutiert werden soll")
    p.add_argument("--diskutierende", type=int, default=3)
    p.add_argument("--rollen", choices=["keine", "selbst", "vorschlagen"], default="keine")
    p.add_argument("--kostengrenze", type=float, default=3.0, help="USD (simuliert)")
    p.add_argument("--notizen", action="store_true", help="verdeckte Notizen anzeigen")
    p.add_argument("--schritt", action="store_true", help="nach jedem Beitrag anhalten und eingreifen")
    p.add_argument("--fortsetzen", type=int, metavar="NR", help="gespeichertes Gespräch weiterführen")
    p.add_argument("--db", default=str(config.DATENBANK))
    return p.parse_args()


def frage(text):
    try:
        return input(text).strip()
    except EOFError:
        return ""


def umbrechen(kopf, text):
    print("\n" + textwrap.fill(f"{kopf}: {text}", 90, subsequent_indent="    "))


class Anzeige:
    def __init__(self, args):
        self.args = args
        self.ablauf = None

    def __call__(self, e):
        namen = {t["id"]: t for t in self.ablauf.alle}
        t = namen.get(e["platz"])
        wer = t["name"] + (f" ({t['rolle']})" if t and t["rolle"] else "") if t else ""
        inhalt, typ = e["inhalt"], e["typ"]
        if typ in ("eroeffnung", "beitrag"):
            if self.args.notizen and e["notiz"]:
                n = e["notiz"]
                wechsel = f", geändert durch {n['ausloeser']}" if n["geaendert"] else ""
                print(f"\n    [Notiz {t['name']}: {n['position']} Sicherheit {n['sicherheit']}{wechsel}]", end="")
            marke = " (Eröffnung)" if typ == "eroeffnung" else ""
            lang = " [über dem Wortlimit]" if inhalt.get("zu_lang") else ""
            umbrechen(wer + marke + lang, inhalt["text"])
        elif typ == "leitung" and inhalt.get("zwischenfrage"):
            umbrechen("  >> Leitung fragt", inhalt["zwischenfrage"])
        elif typ == "einwurf":
            umbrechen("Auftraggeber", inhalt["text"])
        elif typ == "klaerung":
            print("\nGeklärt vor dem Start:")
            for p in inhalt["punkte"]:
                print(f"  - {p['frage']} -> " + (p["antwort"] or f"Annahme: {p['annahme']}"))
        elif typ == "vorschlag":
            umbrechen("Leitung schlägt vor", inhalt["formulierung"])
        elif typ == "stimme":
            umbrechen(f"  Stimme {wer}", f"{inhalt['stimme']}. {inhalt['begruendung']}")
        elif typ == "abstimmung":
            print("  Ergebnis: " + ("Konsens" if inhalt["konsens"] else "kein Konsens, weiter"))
        elif typ == "auslassung":
            umbrechen("(Ausfall)", f"{wer}, {inhalt['aufgabe']}: {inhalt['grund']}")
        elif typ == "hinweis":
            umbrechen("Programm", inhalt["text"])
        elif typ == "bericht":
            print("\n--- Schlussbericht ---")
            umbrechen("Leitung", inhalt["text"])
        elif typ == "ende":
            g = self.ablauf.gespraech
            print(f"\nBeendet: {inhalt['endgrund']}. Kosten (simuliert): {g['kosten']:.4f} USD")

        if typ == "beitrag" and self.args.schritt:
            self.eingreifen()

    def eingreifen(self):
        wahl = frage("\n[Enter] weiter, e Einwurf, p Pause, b beenden mit Bericht, x abbrechen > ").lower()
        if wahl == "e":
            text = frage("Einwurf: ")
            if text:
                self.ablauf.einwurf(text)
        elif wahl == "p":
            self.ablauf.pausieren()
        elif wahl == "b":
            self.ablauf.beenden()
        elif wahl == "x":
            self.ablauf.abbrechen()


async def main():
    args = argumente()
    speicher = Speicher(args.db)
    anzeige = Anzeige(args)
    if args.fortsetzen:
        gid = args.fortsetzen
    else:
        auftrag = args.auftrag or frage("Auftrag: ") or "Sollen wir das Vorhaben jetzt beginnen?"
        diskutanten = [{"modell": f"sim/modell-{i}"} for i in range(1, args.diskutierende + 1)]
        if args.rollen == "selbst":
            for i, d in enumerate(diskutanten):
                d["rolle"] = frage(f"Rolle für {config.NAMEN[i % len(config.NAMEN)]}: ")
        gid = neues_gespraech(
            speicher, auftrag, "", diskutanten, {"modell": "sim-leitung/modell"},
            config.Einstellungen(rollen_modus=args.rollen, kostengrenze=args.kostengrenze))
    ablauf = Ablauf(speicher, gid, Simuliert(), bei_ereignis=anzeige)
    anzeige.ablauf = ablauf
    print(f"{config.APP_NAME}, Gespräch {gid}: {ablauf.gespraech['auftrag']}")
    for h in hinweise(ablauf.alle):
        print(f"Hinweis: {h}")
    if ablauf.gespraech["zustand"] == "beendet":
        print("Dieses Gespräch ist bereits beendet.")
        return
    ablauf.fortsetzen()

    while True:
        status = await ablauf.lauf()
        if status == "rollen":
            vorschlag = ablauf.ereignisse("rollen_vorschlag")[-1]["inhalt"]["rollen"]
            print("\nRollenvorschlag (Enter übernimmt):")
            ablauf.rollen_bestaetigen({
                p: frage(f"  {ablauf.platz(p)['name']} [{r}]: ") or r for p, r in vorschlag.items()})
        elif status == "antworten":
            fragen = ablauf.ereignisse("fragen")[-1]["inhalt"]["fragen"]
            print("\nRückfragen (Enter überspringt):")
            ablauf.beantworte([frage(f"  {f} ") for f in fragen])
        elif status == "pausiert":
            wahl = frage("\nPausiert. [Enter] fortsetzen, b beenden mit Bericht, q verlassen > ").lower()
            if wahl == "q":
                print(f"Später weiter mit: python3 konsole.py --fortsetzen {gid}")
                return
            ablauf.fortsetzen()
            if wahl == "b":
                ablauf.beenden()
        else:
            return


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nUnterbrochen. Der Stand ist gespeichert (--fortsetzen NR).")
