"""Zustände und Gesprächsschleife.

Der Stand ergibt sich allein aus den gespeicherten Ereignissen. Fortsetzen
nach Pause oder Absturz ist deshalb dasselbe wie Weiterlaufen.
"""
import asyncio

from . import antworten, config, eingaben, regeln, regelwerk
from .kosten import Grenze, Kasse
from .modelle.basis import Anfrage, Modellfehler

ZEITWIEDERHOLUNGEN = 2
AUSFAELLE_BIS_PAUSE = 3


class Fatal(Exception):
    pass


class OhneGuthaben(Exception):
    """Der Anbieter verweigert den Aufruf mangels Geld. Nach dem Aufladen geht es weiter."""


GUTHABEN_MELDUNG = {
    "konto": "Das Guthaben bei OpenRouter reicht für den nächsten Aufruf nicht ({modell}). "
             "Lade es unter https://openrouter.ai/settings/credits auf und setze das Gespräch dann fort.",
    "schluessel": "Das Limit deines OpenRouter-Schlüssels reicht für den nächsten Aufruf nicht ({modell}). "
                  "Erhöhe es unter https://openrouter.ai/settings/keys und setze das Gespräch dann fort.",
}


def neues_gespraech(speicher, auftrag, kontext, diskutanten, leitung, einstellungen=None,
                    regelwerk_pfad=config.REGELWERK, formate_pfad=config.FORMATE):
    """diskutanten: Liste aus {modell, name?, rolle?}; leitung: {modell}."""
    einstellungen = einstellungen or config.Einstellungen()
    if not auftrag.strip():
        raise ValueError("Der Auftrag fehlt.")
    if len(diskutanten) < 2:
        raise ValueError("Es braucht mindestens zwei Diskutierende.")
    if einstellungen.min_beitraege > einstellungen.beitraege_pro_kopf:
        raise ValueError("Die Mindestzahl an Beiträgen übersteigt die Höchstzahl.")
    if einstellungen.min_beitraege < 1 or einstellungen.kostengrenze <= 0:
        raise ValueError("Mindestzahl und Kostengrenze müssen grösser als null sein.")

    vergeben = {d["name"].strip().lower() for d in diskutanten if d.get("name")}
    frei = (n for n in config.NAMEN + [f"Gast {i}" for i in range(1, 100)] if n.lower() not in vergeben)
    teilnehmer = []
    for i, d in enumerate(diskutanten, 1):
        teilnehmer.append({
            "id": f"d{i}", "name": (d.get("name") or "").strip() or next(frei),
            "modell": d["modell"], "funktion": "diskutant",
            "rolle": d.get("rolle", "") if einstellungen.rollen_modus == "selbst" else "",
        })
    namen = [t["name"].lower() for t in teilnehmer]
    if len(set(namen)) != len(namen) or set(namen) & config.RESERVIERTE_NAMEN:
        raise ValueError("Namen müssen eindeutig sein; «Auftraggeber» und «Leitung» sind reserviert.")
    teilnehmer.append({"id": "leitung", "name": "Leitung", "modell": leitung["modell"],
                       "rolle": "", "funktion": "leitung"})

    regeln_text = regelwerk_pfad.read_text(encoding="utf-8")
    formate_text = formate_pfad.read_text(encoding="utf-8")
    regelwerk.teile(regeln_text)  # früh prüfen
    return speicher.neu(auftrag, kontext, einstellungen.als_dict(), regeln_text, formate_text, teilnehmer)


def hinweise(teilnehmer):
    """Hinweise beim Einrichten. Sie verhindern den Start nicht."""
    ergebnis = []
    diskutanten = [t for t in teilnehmer if t["funktion"] == "diskutant"]
    leitung = next(t for t in teilnehmer if t["funktion"] == "leitung")
    anbieter = leitung["modell"].split("/")[0]
    if any(d["modell"].split("/")[0] == anbieter for d in diskutanten):
        ergebnis.append("Die Leitung kommt vom selben Anbieter wie ein Teil der Diskutierenden. "
                        "Eine Bevorzugung ist möglich.")
    if len(diskutanten) >= config.HINWEIS_AB_DISKUTIERENDEN:
        ergebnis.append("Ab sechs Diskutierenden steigen die Kosten und die Gespräche werden länger.")
    return ergebnis


class Ablauf:
    def __init__(self, speicher, gid, modelle, bei_ereignis=None):
        self.speicher = speicher
        self.gid = gid
        self.modelle = modelle
        self.bei_ereignis = bei_ereignis
        self.kasse = Kasse(speicher, gid)
        self._aufgabe = None
        self._abbruch = False

    # ---------- Zugriff ----------

    @property
    def gespraech(self):
        return self.speicher.gespraech(self.gid)

    @property
    def alle(self):
        return self.speicher.teilnehmer(self.gid)

    @property
    def diskutanten(self):
        return [t for t in self.alle if t["funktion"] == "diskutant"]

    @property
    def ids(self):
        return [t["id"] for t in self.diskutanten]

    def platz(self, pid):
        return next(t for t in self.alle if t["id"] == pid)

    def ereignisse(self, *typen):
        return [e for e in self.speicher.ereignisse(self.gid) if not typen or e["typ"] in typen]

    def _melde(self, ereignis):
        if self.bei_ereignis:
            self.bei_ereignis(ereignis)

    def _neu(self, typ, platz=None, **werte):
        ereignis = self.speicher.ereignis(self.gid, typ, platz, **werte)
        self._melde(ereignis)
        return ereignis

    # ---------- Eingriffe ----------

    def _beendet(self):
        return self.gespraech["zustand"] == "beendet"

    def pausieren(self):
        if not self._beendet():
            self.speicher.setze(self.gid, wunsch="pause")

    def fortsetzen(self):
        """Danach lauf() erneut aufrufen."""
        if self.gespraech["zustand"] == "pausiert":
            self._neu("fortgesetzt")
            self.speicher.setze(self.gid, zustand="diskussion")
        if self.gespraech["wunsch"] == "pause":
            self.speicher.setze(self.gid, wunsch=None)

    def einwurf(self, text):
        if self._beendet() or self.gespraech["endgrund"]:
            raise ValueError("Das Gespräch ist abgeschlossen.")
        self.speicher.merke_einwurf(self.gid, text.strip())

    def beenden(self):
        """Beenden mit Schlussbericht. Danach lauf() aufrufen, falls pausiert."""
        if not self._beendet():
            self.speicher.setze(self.gid, wunsch="beenden")

    def abbrechen(self):
        """Sofort abbrechen, ohne Schlussbericht."""
        if self._beendet():
            return
        self._abbruch = True
        if self._aufgabe and not self._aufgabe.done():
            self._aufgabe.cancel()
        else:
            self._schliesse_ab("abbruch")

    def rollen_bestaetigen(self, rollen):
        """rollen: {platz_id: Rolle}"""
        for pid, rolle in rollen.items():
            self.speicher.setze_rolle(self.gid, pid, rolle.strip())
        self._neu("rollen", inhalt={"rollen": rollen})

    def beantworte(self, antworten_):
        """Eine Antwort je gebündelter Frage; None oder leer heisst übersprungen."""
        fragen = self.ereignisse("fragen")[-1]["inhalt"]["fragen"]
        if len(antworten_) != len(fragen):
            raise ValueError("Zahl der Antworten passt nicht zu den Fragen.")
        self._neu("antworten", inhalt={"antworten": [(a or "").strip() or None for a in antworten_]})

    # ---------- Modellaufrufe ----------

    def _anfrage(self, teilnehmer, aufgabe, zusatz="", notiz=None, ereignisse=None):
        g = self.gespraech
        if aufgabe in ("beitrag", "eroeffnung", "rueckfragen", "abstimmung"):
            max_tokens = g["einstellungen"]["max_woerter"] * 4 + config.MAX_TOKENS_ZUSATZ
        elif aufgabe == "bericht":
            max_tokens = config.MAX_TOKENS_BERICHT
        else:
            max_tokens = config.MAX_TOKENS_LEITUNG
        if ereignisse is None:
            ereignisse = self.ereignisse()
        return Anfrage(
            modell=teilnehmer["modell"],
            system=eingaben.system(g, teilnehmer, aufgabe),
            nachricht=eingaben.nachricht(g, self.alle, ereignisse, teilnehmer, aufgabe, notiz, zusatz),
            max_tokens=max_tokens, aufgabe=aufgabe, platz=teilnehmer["id"],
        )

    def _ruecklage(self, anfrage):
        """Geld für den Schlussbericht, inklusive eines Wiederholungsversuchs."""
        if anfrage.aufgabe == "bericht":
            return 0.0
        bericht = self._anfrage(self.platz("leitung"), "bericht")
        return 2 * self.modelle.hoechstkosten(bericht, zusatz_tokens=anfrage.max_tokens)

    async def _rufe(self, anfrage, summe):
        """Ein Aufruf mit bis zu zwei Wiederholungen bei Zeitüberschreitung."""
        zeitlimit = self.gespraech["einstellungen"]["zeitlimit"]
        for versuch in range(ZEITWIEDERHOLUNGEN + 1):
            reserviert = self.kasse.reserviere(
                self.modelle.hoechstkosten(anfrage), self._ruecklage(anfrage))
            try:
                antwort = await asyncio.wait_for(self.modelle.frage(anfrage), zeitlimit)
            except asyncio.TimeoutError:
                summe["kosten"] += reserviert  # unbekannt: schlimmsten Fall behalten
                fehler = Modellfehler("Zeitüberschreitung", wiederholbar=True)
            except Modellfehler as e:
                if e.kosten is not None:
                    self.kasse.abrechnen(reserviert, e.kosten)
                summe["kosten"] += reserviert if e.kosten is None else e.kosten
                fehler = e
            else:
                kosten = reserviert if antwort.kosten is None else antwort.kosten
                self.kasse.abrechnen(reserviert, kosten)
                summe["kosten"] += kosten
                summe["tokens_ein"] += antwort.tokens_ein
                summe["tokens_aus"] += antwort.tokens_aus
                return antwort
            if fehler.guthaben:
                raise OhneGuthaben(GUTHABEN_MELDUNG[fehler.guthaben].format(modell=anfrage.modell))
            if fehler.fatal:
                raise Fatal(str(fehler))
            if not fehler.wiederholbar or versuch == ZEITWIEDERHOLUNGEN:
                raise fehler
            await asyncio.sleep(fehler.warten)

    async def _hole(self, anfrage, lesen, retten=None):
        """(Ergebnis, Verbrauch). Ergebnis None heisst: nicht verwertbar oder ausgefallen.

        Ungültiges JSON wird einmal mit Korrekturhinweis wiederholt.
        """
        summe = {"kosten": 0.0, "tokens_ein": 0, "tokens_aus": 0}
        try:
            antwort = await self._rufe(anfrage, summe)
            try:
                return lesen(antwort.text), summe
            except antworten.Ungueltig as fehler:
                anfrage.nachricht += (f"\n\nDeine letzte Antwort war unbrauchbar: {fehler} "
                                      "Antworte nur im verlangten Format.")
            antwort = await self._rufe(anfrage, summe)
            try:
                return lesen(antwort.text), summe
            except antworten.Ungueltig:
                summe["grund"] = "Antwort nicht lesbar"
                return (retten(antwort.text) if retten else None), summe
        except Modellfehler as fehler:
            summe["grund"] = str(fehler)
            return None, summe

    def _ausfall(self, platz, aufgabe, verbrauch):
        grund = verbrauch.pop("grund", "Antwort nicht lesbar")
        self._neu("auslassung", platz, inhalt={"aufgabe": aufgabe, "grund": grund}, **verbrauch)
        if regeln.ausfaelle_in_folge(self.ereignisse(), platz) >= AUSFAELLE_BIS_PAUSE:
            name = self.platz(platz)["name"]
            self._neu("hinweis", inhalt={"text": f"{name} ist dreimal in Folge ausgefallen. Gespräch pausiert."})
            if self.gespraech["wunsch"] is None:
                self.speicher.setze(self.gid, wunsch="pause")

    def _leitung_ausgefallen(self, aufgabe, verbrauch):
        """Ausfall der Leitung vermerken. Das Programm macht mit einem Ersatz weiter."""
        if verbrauch.get("grund") in (None, "Antwort nicht lesbar"):
            return verbrauch
        self._ausfall("leitung", aufgabe, verbrauch)
        return {"kosten": 0.0, "tokens_ein": 0, "tokens_aus": 0}

    def _speichere(self, typ, platz, verbrauch, inhalt, notiz=None):
        verbrauch.pop("grund", None)
        return self._neu(typ, platz, inhalt=inhalt, notiz=notiz, **verbrauch)

    async def _parallel(self, aufgaben):
        """Alle zu Ende führen, damit bezahlte Antworten gespeichert werden."""
        for ergebnis in await asyncio.gather(*aufgaben, return_exceptions=True):
            if isinstance(ergebnis, BaseException):
                raise ergebnis

    # ---------- Schleife ----------

    async def lauf(self):
        """Läuft bis zum Ende, zur Pause oder bis eine Eingabe nötig ist.

        Rückgabe: "beendet", "pausiert", "rollen" oder "antworten".
        """
        self._abbruch = False
        self._aufgabe = asyncio.ensure_future(self._schleife())
        try:
            return await self._aufgabe
        except asyncio.CancelledError:
            if not self._abbruch:
                raise
            self._schliesse_ab("abbruch")
            return "beendet"

    def _schliesse_ab(self, endgrund):
        self.speicher.setze(self.gid, zustand="beendet", endgrund=endgrund, wunsch=None)
        self._neu("ende", inhalt={"endgrund": endgrund})

    async def _schleife(self):
        while True:
            g = self.gespraech
            if g["zustand"] == "beendet":
                return "beendet"
            if g["zustand"] == "pausiert":
                return "pausiert"
            for e in self.speicher.uebernimm_einwuerfe(self.gid):
                self._melde(e)
            try:
                if g["endgrund"]:
                    await self._bericht()
                    self._schliesse_ab(g["endgrund"])
                elif g["wunsch"] == "beenden":
                    self.speicher.setze(self.gid, endgrund="abbruch")
                elif g["wunsch"] == "pause":
                    self.speicher.setze(self.gid, zustand="pausiert")
                    self._neu("pause")
                else:
                    warten = await self._schritt()
                    if warten:
                        return warten
            except Grenze:
                if g["endgrund"]:
                    self._neu("hinweis", inhalt={"text": "Kostengrenze erreicht: kein Schlussbericht."})
                    self._schliesse_ab(g["endgrund"])
                else:
                    self._neu("hinweis", inhalt={"text": "Kostengrenze erreicht."})
                    self.speicher.setze(self.gid, endgrund="limit")
            except OhneGuthaben as fehler:
                self._neu("hinweis", inhalt={"text": str(fehler)})
                self.speicher.setze(self.gid, zustand="pausiert")
                self._neu("pause")
            except Fatal as fehler:
                self._neu("hinweis", inhalt={"text": f"Fehler: {fehler}"})
                self._schliesse_ab("fehler")
            await asyncio.sleep(0)  # Eingriffe zwischen zwei Schritten zulassen

    async def _schritt(self):
        g = self.gespraech
        einstellungen = g["einstellungen"]
        ereignisse = self.ereignisse()
        typen = {e["typ"] for e in ereignisse}

        if einstellungen["rollen_modus"] == "vorschlagen" and "rollen" not in typen:
            self.speicher.setze(self.gid, zustand="rollen")
            if "rollen_vorschlag" not in typen:
                await self._rollen_vorschlagen()
                return None
            return "rollen"
        if "klaerung" not in typen and "eroeffnung" not in typen and "ohne_fragen" not in typen:
            self.speicher.setze(self.gid, zustand="rueckfragen")
            return await self._rueckfragen()

        ohne_eroeffnung = [
            p for p in self.ids if not any(
                e["platz"] == p and (e["typ"] == "eroeffnung" or
                                     (e["typ"] == "auslassung" and e["inhalt"]["aufgabe"] == "eroeffnung"))
                for e in ereignisse)
        ]
        if ohne_eroeffnung:
            self.speicher.setze(self.gid, zustand="eroeffnung")
            stand = ereignisse
            await self._parallel([self._wortmeldung(p, "eroeffnung", ereignisse=stand) for p in ohne_eroeffnung])
            return None

        vorschlaege = [e for e in ereignisse if e["typ"] == "vorschlag"]
        if vorschlaege and not any(e["typ"] == "abstimmung" and e["nr"] > vorschlaege[-1]["nr"]
                                   for e in ereignisse):
            self.speicher.setze(self.gid, zustand="abstimmung")
            await self._abstimmung(vorschlaege[-1])
            return None

        self.speicher.setze(self.gid, zustand="diskussion")
        offen = self._offene_wortmeldung(ereignisse)
        if offen:
            await self._wortmeldung(offen, "beitrag")
        elif sum(regeln.anzahl_beitraege(ereignisse, self.ids).values()) >= \
                regeln.hoechstzahl(self.ids, einstellungen):
            self._neu("hinweis", inhalt={"text": "Höchstzahl an Beiträgen erreicht."})
            self.speicher.setze(self.gid, endgrund="limit")
        else:
            await self._leite()
        return None

    @staticmethod
    def _offene_wortmeldung(ereignisse):
        """Platz, dem das Wort erteilt wurde und der noch nicht gesprochen hat."""
        for e in reversed(ereignisse):
            if e["typ"] == "beitrag" or (e["typ"] == "auslassung" and e["inhalt"]["aufgabe"] == "beitrag"):
                return None
            if e["typ"] == "wort":
                return e["platz"]
        return None

    # ---------- Phasen ----------

    async def _rollen_vorschlagen(self):
        leitung = self.platz("leitung")
        namen = ", ".join(d["name"] for d in self.diskutanten)
        anfrage = self._anfrage(leitung, "rollen", zusatz=f"Teilnehmer: {namen}")
        rollen, verbrauch = await self._hole(anfrage, antworten.rollen)
        rollen = rollen or {}
        verbrauch = self._leitung_ausgefallen("rollen", verbrauch)
        zuordnung = {d["id"]: rollen.get(d["name"], "") for d in self.diskutanten}
        self._speichere("rollen_vorschlag", "leitung", verbrauch, {"rollen": zuordnung})

    async def _rueckfragen(self):
        ereignisse = self.ereignisse()
        erledigt = {e["platz"] for e in ereignisse if e["typ"] == "rueckfrage"}
        offen = [p for p in self.ids if p not in erledigt]
        if offen:
            await self._parallel([self._frage_nach(p) for p in offen])
            return None

        fragen = [e for e in ereignisse if e["typ"] == "fragen"]
        if not fragen:
            roh = [f for e in ereignisse if e["typ"] == "rueckfrage" for f in e["inhalt"]["fragen"]]
            if not roh:
                self._neu("ohne_fragen")
                return None
            zusatz = "Rückfragen der Teilnehmer:\n" + "\n".join(f"- {f}" for f in roh)
            anfrage = self._anfrage(self.platz("leitung"), "buendeln", zusatz=zusatz)
            gebuendelt, verbrauch = await self._hole(anfrage, lambda t: antworten.rueckfragen(t, 5))
            gebuendelt = gebuendelt or list(dict.fromkeys(roh))[:5]
            verbrauch = self._leitung_ausgefallen("buendeln", verbrauch)
            self._speichere("fragen", "leitung", verbrauch, {"fragen": gebuendelt})
            return None

        gegeben = [e for e in ereignisse if e["typ"] == "antworten"]
        if not gegeben:
            return "antworten"

        punkte = [{"frage": f, "antwort": a, "annahme": None} for f, a in
                  zip(fragen[-1]["inhalt"]["fragen"], gegeben[-1]["inhalt"]["antworten"])]
        uebersprungen = [p for p in punkte if not p["antwort"]]
        verbrauch = {"kosten": 0.0, "tokens_ein": 0, "tokens_aus": 0}
        if uebersprungen:
            zusatz = "Unbeantwortete Fragen:\n" + "\n".join(f"- {p['frage']}" for p in uebersprungen)
            anfrage = self._anfrage(self.platz("leitung"), "annahmen", zusatz=zusatz)
            annahmen, verbrauch = await self._hole(anfrage, antworten.annahmen)
            annahmen = annahmen or []
            verbrauch = self._leitung_ausgefallen("annahmen", verbrauch)
            for i, punkt in enumerate(uebersprungen):
                punkt["annahme"] = annahmen[i] if i < len(annahmen) else "Keine Angabe; die Frage bleibt offen."
        self._speichere("klaerung", "leitung", verbrauch, {"punkte": punkte})
        return None

    async def _frage_nach(self, pid):
        anfrage = self._anfrage(self.platz(pid), "rueckfragen", ereignisse=[])
        fragen, verbrauch = await self._hole(anfrage, lambda t: antworten.rueckfragen(t, 2))
        if fragen is None:
            self._ausfall(pid, "rueckfragen", verbrauch)
            self._neu("rueckfrage", pid, inhalt={"fragen": [], "ausgefallen": True})
        else:
            self._speichere("rueckfrage", pid, verbrauch, {"fragen": fragen})

    def _letzte_notiz(self, pid):
        for e in reversed(self.ereignisse("eroeffnung", "beitrag")):
            if e["platz"] == pid and e["notiz"]:
                return e["notiz"]
        return None

    async def _wortmeldung(self, pid, aufgabe, ereignisse=None):
        anfrage = self._anfrage(self.platz(pid), aufgabe, notiz=self._letzte_notiz(pid),
                                ereignisse=ereignisse)

        def retten(text):
            gerettet = antworten.rette_beitrag(text)
            return ({"text": gerettet}, None) if gerettet else None

        ergebnis, verbrauch = await self._hole(anfrage, antworten.beitrag, retten)
        if ergebnis is None:
            self._ausfall(pid, aufgabe, verbrauch)
            return
        inhalt, notiz = ergebnis
        if len(inhalt["text"].split()) > self.gespraech["einstellungen"]["max_woerter"]:
            inhalt["zu_lang"] = True  # nur markieren, nicht kürzen
        self._speichere(aufgabe, pid, verbrauch, inhalt, notiz)

    async def _abstimmung(self, vorschlag):
        seither = [e for e in self.ereignisse() if e["nr"] > vorschlag["nr"]]
        abgegeben = {e["platz"] for e in seither if e["typ"] in ("stimme", "auslassung")}
        offen = [p for p in self.ids if p not in abgegeben]

        async def stimme(pid):
            anfrage = self._anfrage(
                self.platz(pid), "abstimmung", notiz=self._letzte_notiz(pid),
                zusatz=f"Stimme ab über: {vorschlag['inhalt']['formulierung']}")
            ergebnis, verbrauch = await self._hole(anfrage, antworten.stimme)
            if ergebnis is None:
                self._ausfall(pid, "abstimmung", verbrauch)
            else:
                self._speichere("stimme", pid, verbrauch, ergebnis)

        await self._parallel([stimme(p) for p in offen])

        seither = [e for e in self.ereignisse() if e["nr"] > vorschlag["nr"]]
        stimmen = {e["platz"]: e["inhalt"]["stimme"] for e in seither if e["typ"] == "stimme"}
        # Ein Einwurf während der Abstimmung macht sie ungültig.
        eingeworfen = bool(self.speicher.offene_einwuerfe(self.gid)) or \
            any(e["typ"] == "einwurf" for e in seither)
        angenommen = not eingeworfen and regeln.konsens(stimmen, self.ids)
        self._neu("abstimmung", inhalt={"konsens": angenommen, "wegen_einwurf": eingeworfen})
        if angenommen:
            self.speicher.setze(self.gid, endgrund="konsens")

    async def _leite(self):
        einstellungen = self.gespraech["einstellungen"]
        ereignisse = self.ereignisse()
        erlaubt = regeln.erlaubte_sprecher(ereignisse, self.ids, einstellungen)
        namen = {t["id"]: t["name"] for t in self.diskutanten}
        zahl = regeln.anzahl_beitraege(ereignisse, self.ids)
        stand = ", ".join(f"{namen[p]}: {n}" for p, n in zahl.items())
        zusatz = (f"Beiträge bisher: {stand}.\n"
                  "Die Eröffnungen sind dabei nicht mitgezählt.\n"
                  f"Als Nächstes dürfen sprechen: {', '.join(namen[p] for p in erlaubt)}.")
        anfrage = self._anfrage(self.platz("leitung"), "leitung", zusatz=zusatz)
        wahl, verbrauch = await self._hole(anfrage, antworten.leitung)
        ausgefallen = wahl is None and verbrauch.get("grund") != "Antwort nicht lesbar"
        if wahl is None:
            verbrauch = self._leitung_ausgefallen("leitung", verbrauch)
            wahl = {"aktion": "wort_erteilen", "naechster": "", "zwischenfrage": "", "begruendung": ""}

        if wahl["aktion"] == "abschluss_vorschlagen":
            if self.speicher.offene_einwuerfe(self.gid):
                self._speichere("leitung", "leitung", verbrauch, {"begruendung": "Einwurf geht vor."})
                return
            darf, warum = regeln.abschluss_erlaubt(ereignisse, self.ids, einstellungen)
            if darf:
                self._speichere("leitung", "leitung", verbrauch, {
                    "grund": wahl["grund"], "formulierung": wahl["formulierung"],
                    "begruendung": wahl["begruendung"]})
                if wahl["grund"] == "konsens":
                    self._neu("vorschlag", "leitung", inhalt={"formulierung": wahl["formulierung"]})
                else:
                    self.speicher.setze(self.gid, endgrund=wahl["grund"])
                return
            self._neu("hinweis", inhalt={"text": f"Abschluss zurückgewiesen. {warum}"})
            wahl["zwischenfrage"] = ""

        gewaehlt = next((p for p in erlaubt if namen[p].lower() == wahl["naechster"].lower()), None)
        ersatz = gewaehlt is None
        if ersatz:
            gewaehlt = regeln.am_laengsten_still(ereignisse, erlaubt)
        inhalt = {"zwischenfrage": wahl["zwischenfrage"], "begruendung": wahl["begruendung"]}
        if ausgefallen:
            inhalt["ausgefallen"] = True  # setzt die Zählung der Ausfälle nicht zurück
        self._speichere("leitung", "leitung", verbrauch, inhalt)
        self._neu("wort", gewaehlt, inhalt={"durch_programm": ersatz})

    async def _bericht(self):
        if self.ereignisse("bericht"):
            return
        g = self.gespraech
        vorschlaege = self.ereignisse("vorschlag")
        zusatz = f"Endgrund: {g['endgrund']}."
        if g["endgrund"] == "konsens" and vorschlaege:
            zusatz += f" Angenommen: {vorschlaege[-1]['inhalt']['formulierung']}"
        anfrage = self._anfrage(self.platz("leitung"), "bericht", zusatz=zusatz)

        def lesen(text):
            if not text.strip():
                raise antworten.Ungueltig("Leere Antwort.")
            return text.strip()

        text, verbrauch = await self._hole(anfrage, lesen)
        if text is None:
            self._ausfall("leitung", "bericht", verbrauch)
        else:
            self._speichere("bericht", "leitung", verbrauch, {"text": text})
