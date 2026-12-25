#!/usr/bin/env python3
"""Ein Gespräch im Terminal führen. Ohne --echt nur mit simulierten Modellen."""
import argparse
import asyncio
import textwrap

from runde import config
from runde.ablauf import Ablauf, hinweise, neues_gespraech
from runde.modelle.simuliert import Simuliert
from runde.speicher import Speicher


def argumente():
    p = argparse.ArgumentParser(description=f"{config.APP_NAME} in der Konsole")
    p.add_argument("--auftrag", help="Worüber diskutiert werden soll")
    p.add_argument("--diskutierende", type=int, default=3)
    p.add_argument("--rollen", choices=["keine", "selbst", "vorschlagen"], default="keine")
    p.add_argument("--kostengrenze", type=float, default=3.0, help="USD (simuliert)")
    p.add_argument("--notizen", action="store_true", help="verdeckte Notizen anzeigen")
    p.add_argument("--schritt", action="store_true", help="nach jedem Beitrag anhalten und eingreifen")
    p.add_argument("--fortsetzen", type=int, metavar="NR", help="gespeichertes Gespräch weiterführen")
    p.add_argument("--db", default=str(config.DATENBANK))
    p.add_argument("--echt", action="store_true", help="echte Modelle über OpenRouter (kostet Geld)")
    p.add_argument("--modelle", help="Diskutierende, durch Komma getrennt (mit --echt)")
    p.add_argument("--leitung", help="Modell der Leitung (mit --echt)")
    p.add_argument("--beitraege", type=int, default=8, help="höchstens so viele je Person")
    p.add_argument("--min-beitraege", type=int, default=3)
    p.add_argument("--mit-datenspeicherung", action="store_true",
                   help="auch Anbieter zulassen, die Eingaben speichern")
    p.add_argument("--modelle-liste", nargs="?", const="", metavar="SUCHWORT",
                   help="Modelle und Preise anzeigen (kostenlos)")
    return p.parse_args()


def frage(text):
    try:
        return input(text).strip()
    except EOFError:
        return ""


def umbrechen(kopf, text):
    absaetze = [a for a in f"{kopf}: {text}".split("\n") if a.strip()]
    print("\n" + "\n".join(
        textwrap.fill(a, 90, initial_indent="    " if i else "", subsequent_indent="    ")
        for i, a in enumerate(absaetze)))


async def zeige_modelle(suchwort):
    from runde.modelle import openrouter
    modelle = await openrouter.lade_modelle()
    print("USD je Million Tokens: Eingabe, Ausgabe")
    for mid, m in sorted(modelle.items()):
        if suchwort.lower() in mid.lower():
            ein, aus, _ = openrouter.preise(m)
            if ein >= 0:
                print(f"  {mid:55} {ein * 1e6:9.3f} {aus * 1e6:9.3f}")


async def verbinde(speicher, gid):
    """Echte Modelle: prüfen, Kosten nennen, Bestätigung einholen. Sonst None."""
    from runde.modelle import openrouter
    g = speicher.gespraech(gid)
    teilnehmer = speicher.teilnehmer(gid)
    try:
        modelle = await openrouter.lade_modelle()
        fehler = openrouter.pruefe_modelle(modelle, [t["modell"] for t in teilnehmer])
        if fehler:
            print("\n".join(fehler))
            return None
        zugriff = openrouter.OpenRouter(openrouter.schluessel(), modelle, g["einstellungen"])
        info = await zugriff.schluessel_info()
    except (ValueError, openrouter.httpx.HTTPError) as fehler:
        print(f"OpenRouter nicht nutzbar: {fehler}")
        return None
    diskutanten = [t["modell"] for t in teilnehmer if t["funktion"] == "diskutant"]
    leitung = next(t["modell"] for t in teilnehmer if t["funktion"] == "leitung")
    schaetzung = openrouter.schaetze_gespraech(
        modelle, diskutanten, leitung, g["einstellungen"]["beitraege_pro_kopf"])
    rest = info.get("limit_remaining")
    print(f"\nGeschätzte Kosten: rund {schaetzung:.3f} USD. Obergrenze: "
          f"{g['einstellungen']['kostengrenze']:.2f} USD, bisher gebucht {g['kosten']:.4f} USD.")
    print("Restlimit des Schlüssels: " + ("kein Limit gesetzt" if rest is None else f"{rest:.2f} USD"))
    if frage("Echte, kostenpflichtige Aufrufe starten? [j/N] ").lower() != "j":
        await zugriff.schliessen()
        return None
    return zugriff


class Anzeige:
    def __init__(self, args):
        self.args = args
        self.ablauf = None
        self.echt = False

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
            art = "Kosten" if self.echt else "Kosten (simuliert)"
            print(f"\nBeendet: {inhalt['endgrund']}. {art}: {g['kosten']:.4f} USD")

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
    if args.modelle_liste is not None:
        await zeige_modelle(args.modelle_liste)
        return
    if args.echt and not args.fortsetzen and not (args.modelle and args.leitung):
        print("Mit --echt braucht es --modelle und --leitung. Kennungen: --modelle-liste")
        return
    speicher = Speicher(args.db)
    anzeige = Anzeige(args)
    if args.fortsetzen:
        gid = args.fortsetzen
    else:
        auftrag = args.auftrag or frage("Auftrag: ") or "Sollen wir das Vorhaben jetzt beginnen?"
        if args.echt:
            diskutanten = [{"modell": m.strip()} for m in args.modelle.split(",") if m.strip()]
            leitung = {"modell": args.leitung}
        else:
            diskutanten = [{"modell": f"sim/modell-{i}"} for i in range(1, args.diskutierende + 1)]
            leitung = {"modell": "sim-leitung/modell"}
        if args.rollen == "selbst":
            for i, d in enumerate(diskutanten):
                d["rolle"] = frage(f"Rolle für {config.NAMEN[i % len(config.NAMEN)]}: ")
        gid = neues_gespraech(
            speicher, auftrag, "", diskutanten, leitung,
            config.Einstellungen(
                rollen_modus=args.rollen, kostengrenze=args.kostengrenze,
                beitraege_pro_kopf=args.beitraege, min_beitraege=args.min_beitraege,
                ohne_datenspeicherung=not args.mit_datenspeicherung))
    ablauf = Ablauf(speicher, gid, Simuliert(), bei_ereignis=anzeige)
    anzeige.ablauf = ablauf
    print(f"{config.APP_NAME}, Gespräch {gid}: {ablauf.gespraech['auftrag']}")
    for h in hinweise(ablauf.alle):
        print(f"Hinweis: {h}")
    if ablauf.gespraech["zustand"] == "beendet":
        print("Dieses Gespräch ist bereits beendet.")
        return
    if any(not t["modell"].startswith("sim") for t in ablauf.alle):
        ablauf.modelle = await verbinde(speicher, gid)
        if ablauf.modelle is None:
            print("Nicht gestartet, keine kostenpflichtigen Aufrufe.")
            return
        anzeige.echt = True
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
            try:
                wahl = input("\nPausiert. [Enter] fortsetzen, b beenden mit Bericht, q verlassen > ").strip().lower()
            except EOFError:  # ohne Eingabe nie selbsttätig weiterlaufen
                wahl = "q"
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
