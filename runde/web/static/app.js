// Modellausgaben werden ausschliesslich als Text eingesetzt (textContent), nie als HTML.
"use strict";

const $ = (auswahl) => document.querySelector(auswahl);
const GRUENDE = {
  konsens: "Konsens", dissens: "Dissens", erschoepft: "keine neuen Argumente",
  limit: "Grenze erreicht", abbruch: "abgebrochen", fehler: "Fehler",
};
const PHASEN = {
  einrichten: "Einrichten", rollen: "Rollen", rueckfragen: "Rückfragen", eroeffnung: "Eröffnung",
  diskussion: "Diskussion", abstimmung: "Abstimmung", beendet: "Beendet", pausiert: "Pausiert",
};
let start = null;
let modelle = [];
let gespraech = null;
let strom = null;
let zustand = null;
let daten = {};
let notizen = new Map();   // Ereignisnummer -> Notiz
let offeneNotizen = new Set();
let quelle = null;         // Gespräch, dessen Einstellungen im Formular stehen
let gefuellt = false;      // Entwurf bleibt beim Wechsel zwischen den Reitern erhalten
const REITER = ["neu", "einstellungen", "verlauf", "hilfe"];

function el(art, klasse, text) {
  const knoten = document.createElement(art);
  if (klasse) knoten.className = klasse;
  if (text !== undefined) knoten.textContent = text;
  return knoten;
}

async function api(pfad, koerper, methode = "POST") {
  const optionen = koerper === undefined ? {} : {
    method: methode, headers: { "Content-Type": "application/json" }, body: JSON.stringify(koerper),
  };
  const antwort = await fetch(pfad, optionen);
  const inhalt = await antwort.json().catch(() => ({}));
  if (!antwort.ok) {
    throw new Error(meldung(inhalt.fehler) || t("Eingabe ungültig. Bitte die Felder prüfen."));
  }
  return inhalt;
}

function bestaetige(text) {
  const dialog = $("#bestaetigung");
  dialog.querySelector("p").textContent = text;
  dialog.returnValue = "nein";
  dialog.showModal();
  return new Promise((fertig) => dialog.addEventListener(
    "close", () => fertig(dialog.returnValue === "ja"), { once: true }));
}

// ---------- Einrichten ----------

function platz() {
  const nummer = $("#plaetze").children.length;
  const zeile = el("div", "platz");
  const name = el("input", "name");
  name.placeholder = start.namen[nummer] || `Gast ${nummer + 1}`;
  name.ariaLabel = t("Name");
  const modell = el("input", "modell");
  modell.setAttribute("list", "modelle");
  modell.placeholder = t("Modell");
  modell.ariaLabel = t("Modell");
  modell.autocomplete = "off";
  const rolle = el("input", "rolle");
  rolle.placeholder = t("Rolle");
  rolle.ariaLabel = t("Rolle");
  const weg = el("button", "weg", t("Entfernen"));
  weg.type = "button";
  weg.addEventListener("click", () => {
    if ($("#plaetze").children.length > 2) zeile.remove();
    plaetzeAnpassen();
  });
  zeile.append(name, modell, rolle, weg);
  $("#plaetze").append(zeile);
  plaetzeAnpassen();
}

function plaetzeAnpassen() {
  const selbst = $("[name=rollen_modus]").value === "selbst";
  const simulation = $("#simulation").checked;
  document.querySelectorAll(".rolle").forEach((r) => { r.hidden = !selbst; });
  document.querySelectorAll(".modell, [name=leitung]").forEach((m) => { m.disabled = simulation; });
  $("#preisinfo").hidden = simulation;
  $("#merken").hidden = simulation;
  $("#tauschen").hidden = !selbst;
  $("#vielehinweis").hidden = $("#plaetze").children.length < start.hinweis_ab;
}

function rollenWeitergeben() {
  const felder = [...document.querySelectorAll(".rolle")];
  const rollen = felder.map((f) => f.value);
  felder.forEach((f, i) => { f.value = rollen[(i + rollen.length - 1) % rollen.length]; });
}

// Auf dem Reiter «Einstellungen» Geändertes bleibt im Browser gespeichert.
function eigeneVorgaben() {
  try { return JSON.parse(localStorage.getItem("einstellungen")) || {}; } catch { return {}; }
}

function setzeEinstellungen(werte) {
  const felder = $("#formular").elements;
  for (const feld of Object.keys(start.vorgaben)) {
    if (typeof start.vorgaben[feld] === "boolean") felder[feld].checked = werte[feld];
    else felder[feld].value = werte[feld];
  }
  zeigeGrenzen();
}

function zeigeGrenzen() {
  const felder = $("#formular").elements;
  $("#grenzenkurz").textContent = t("Kostengrenze {betrag} USD, höchstens {zahl} Beiträge je Person.",
    { betrag: Number(felder.kostengrenze.value).toFixed(2), zahl: felder.beitraege_pro_kopf.value });
}

function merkeEinstellungen(ereignis) {
  const feld = ereignis.target.name;
  if (!(feld in start.vorgaben) || !ereignis.target.closest("[data-seite=einstellungen]")) return;
  zeigeGrenzen();
  if (quelle) return;  // Werte eines Neustarts überschreiben die eigenen nicht
  const { einstellungen } = einrichtung();
  const gemerkt = eigeneVorgaben();
  gemerkt[feld] = einstellungen[feld];
  if (ereignis.target.checkValidity()) localStorage.setItem("einstellungen", JSON.stringify(gemerkt));
}

// Formular mit den Vorgaben oder mit den Einstellungen eines früheren Gesprächs füllen.
function fuelle(vorlage) {
  const form = $("#formular");
  form.reset();
  $("#meldung").textContent = "";
  $("#plaetze").replaceChildren();
  // Rollenart gehört zum Gespräch, nicht zu den gemerkten Einstellungen.
  setzeEinstellungen({ ...start.vorgaben, ...(vorlage ? vorlage.einstellungen : eigeneVorgaben()) });
  // Ohne Vorlage gilt die gemerkte Besetzung.
  const gemerkt = vorlage ? null : start.besetzung;
  const sitze = vorlage ? vorlage.diskutanten : gemerkt ? gemerkt.diskutanten : [{}, {}, {}];
  sitze.forEach(() => platz());
  $("#simulation").checked = Boolean(vorlage && vorlage.simulation);
  if (vorlage) {
    form.elements.auftrag.value = vorlage.auftrag;
    form.elements.kontext.value = vorlage.kontext;
    document.querySelectorAll(".platz").forEach((zeile, i) => {
      zeile.querySelector(".name").value = sitze[i].name;
      zeile.querySelector(".rolle").value = sitze[i].rolle;
      zeile.querySelector(".modell").value = vorlage.simulation ? "" : sitze[i].modell;
    });
    form.elements.leitung.value = vorlage.simulation ? "" : vorlage.leitung.modell;
  } else if (gemerkt) {
    document.querySelectorAll(".platz").forEach((zeile, i) => {
      zeile.querySelector(".name").value = sitze[i].name;
      zeile.querySelector(".modell").value = sitze[i].modell;
    });
    form.elements.leitung.value = gemerkt.leitung.modell;
  }
  zeigeKontextgroesse();
  $("#dateifehler").textContent = "";
  $("#vergessen").hidden = !start.besetzung;
  $("#merkinfo").textContent = gemerkt ? t("Gemerkte Besetzung eingesetzt.") : "";
  plaetzeAnpassen();
}

function einrichtung() {
  const form = $("#formular");
  const simulation = $("#simulation").checked;
  const einstellungen = {};
  for (const [feld, vorgabe] of Object.entries(start.vorgaben)) {
    const eingabe = form.elements[feld];
    if (typeof vorgabe === "boolean") einstellungen[feld] = eingabe.checked;
    else if (typeof vorgabe === "number") einstellungen[feld] = Number(eingabe.value);
    else einstellungen[feld] = eingabe.value;
  }
  return {
    auftrag: form.elements.auftrag.value,
    kontext: form.elements.kontext.value,
    diskutanten: [...document.querySelectorAll(".platz")].map((z, i) => ({
      name: z.querySelector(".name").value,
      modell: simulation ? `sim/modell-${i + 1}` : z.querySelector(".modell").value.trim(),
      rolle: z.querySelector(".rolle").value,
    })),
    leitung: { modell: simulation ? "sim-leitung/modell" : form.elements.leitung.value.trim() },
    einstellungen,
    uebernehme_von: quelle && !$("#uebernahme").hidden && $("#uebernehmen").checked ? quelle : null,
  };
}

async function merkeBesetzung() {
  const { diskutanten, leitung } = einrichtung();
  try {
    if (!leitung.modell || diskutanten.some((d) => !d.modell)) {
      throw new Error(t("Bitte zuerst jedem Platz und der Leitung ein Modell geben."));
    }
    start.besetzung = await api("/api/besetzung", { diskutanten, leitung }, "PUT");
    $("#vergessen").hidden = false;
    $("#merkinfo").textContent = t("Gemerkt. Neue Gespräche beginnen mit dieser Besetzung.");
  } catch (fehler) {
    $("#merkinfo").textContent = fehler.message;
  }
}

async function vergissBesetzung() {
  try {
    await api("/api/besetzung", {}, "DELETE");
    start.besetzung = null;
    $("#vergessen").hidden = true;
    $("#merkinfo").textContent = t("Gelöscht. Neue Gespräche beginnen mit leeren Plätzen.");
  } catch (fehler) {
    $("#merkinfo").textContent = fehler.message;
  }
}

// Grobe Schätzung: rund vier Zeichen je Token.
function zeigeKontextgroesse() {
  const tokens = Math.ceil($("#formular").elements.kontext.value.length / 4);
  $("#kontextgroesse").textContent = tokens < 500 ? ""
    : t("Kontext: rund {zahl} Tokens. Er geht bei jedem Aufruf mit und erhöht die Kosten.",
      { zahl: (Math.round(tokens / 100) * 100).toLocaleString(DATUMSFORMAT) });
}

async function fuegeDateiEin(ereignis) {
  const datei = ereignis.target.files[0];
  ereignis.target.value = "";  // dieselbe Datei soll sich nochmals wählen lassen
  if (!datei) return;
  const knopf = $("#anhaengen");
  $("#dateifehler").textContent = "";
  knopf.disabled = true;
  try {
    if (datei.size > 10 * 1024 * 1024) throw new Error(meldung("Die Datei ist grösser als 10 MB."));
    const url = await new Promise((fertig, fehler) => {
      const leser = new FileReader();
      leser.onload = () => fertig(leser.result);
      leser.onerror = () => fehler(leser.error);
      leser.readAsDataURL(datei);
    });
    const { text } = await api("/api/datei", { name: datei.name, daten: url.slice(url.indexOf(",") + 1) });
    const feld = $("#formular").elements.kontext;
    feld.value = [feld.value.trim(), `--- ${t("Datei")}: ${datei.name} ---\n${text}`].filter(Boolean).join("\n\n");
    feld.rows = 12;
    zeigeKontextgroesse();
  } catch (fehler) {
    $("#dateifehler").textContent = fehler.message;
  } finally {
    knopf.disabled = false;
  }
}

async function starten(ereignis) {
  ereignis.preventDefault();
  const knopf = $("#formular button[type=submit]");
  $("#meldung").textContent = "";
  knopf.disabled = true;
  try {
    const eingaben = einrichtung();
    const pruefung = await api("/api/pruefung", eingaben);
    if (pruefung.echt) {
      const text = [
        ...pruefung.hinweise.map(meldung),
        t("Geschätzte Kosten: rund {betrag} USD.", { betrag: pruefung.schaetzung.toFixed(3) }),
        t("Obergrenze: {betrag} USD.", { betrag: eingaben.einstellungen.kostengrenze.toFixed(2) }),
      ].join("\n");
      if (!await bestaetige(text)) return;
      eingaben.bestaetigt = true;
    }
    const { id } = await api("/api/gespraeche", eingaben);
    gefuellt = false;
    location.hash = String(id);
  } catch (fehler) {
    $("#meldung").textContent = fehler.message;
  } finally {
    knopf.disabled = false;
  }
}

async function zeigeEinrichten(reiter, vorlageId) {
  start = await api("/api/start");
  const neuFuellen = !gefuellt || (vorlageId && vorlageId !== quelle);
  const vorlage = neuFuellen && vorlageId ? await api(`/api/gespraeche/${vorlageId}/vorlage`) : null;
  const liste = $("#archiv ul");
  liste.replaceChildren(...start.gespraeche.map((g) => {
    const verweis = el("a", "", g.auftrag);
    verweis.href = `#${g.id}`;
    const stand = g.zustand === "beendet" ? t(GRUENDE[g.endgrund]) : `${t("offen")}: ${t(PHASEN[g.zustand] || g.zustand)}`;
    const datum = new Date(g.erstellt * 1000).toLocaleString(DATUMSFORMAT, { dateStyle: "short", timeStyle: "short" });
    const eintrag = el("li");
    eintrag.append(verweis, el("span", "leise", ` ${datum} · ${stand} · ${g.kosten.toFixed(4)} USD`));
    return eintrag;
  }));
  $("#keine").hidden = Boolean(start.gespraeche.length);
  if (neuFuellen) {
    $("#vorlageinfo").hidden = !vorlage;
    $("#vorlageinfo span").textContent = vorlage
      ? t("Einstellungen aus Gespräch {nr}. Es gilt das aktuelle Regelwerk.", { nr: vorlageId })
      : "";
    quelle = vorlage ? vorlageId : null;
    const anzahl = vorlage ? vorlage.rueckfragen : null;
    $("#uebernahme").hidden = anzahl === null;
    $("#uebernehmen").checked = anzahl !== null;
    $("#uebernahme span").textContent = anzahl
      ? t("Rückfragen samt Antworten übernehmen ({zahl}). Sonst werden sie neu gestellt.", { zahl: anzahl })
      : t("Ohne Rückfragen starten wie damals. Sonst werden sie neu gestellt.");
    fuelle(vorlage);
    gefuellt = true;
  }
  $("#einstellungshinweis").textContent = quelle
    ? t("Diese Werte gelten nur für den Neustart von Gespräch {nr}. Deine gemerkten Einstellungen bleiben.", { nr: quelle })
    : t("Diese Werte merkt sich der Browser für neue Gespräche.");
  document.querySelectorAll("[data-seite]").forEach((seite) => { seite.hidden = seite.dataset.seite !== reiter; });
  $("#einrichten").hidden = false;
  window.scrollTo(0, 0);
}

// ---------- Gespräch ----------

function teilnehmer(id) {
  return gespraech.teilnehmer.find((t) => t.id === id);
}

function farbklasse(id) {
  const nummer = gespraech.teilnehmer.findIndex((t) => t.id === id);
  return `farbe${nummer % 8}`;
}

function wortmeldung(klasse, kopf, text, neben) {
  const block = el("article", klasse);
  const zeile = el("h3", "", kopf);
  if (neben) zeile.append(el("span", "leise", neben));
  block.append(zeile, el("p", "", text));
  return block;
}

function anzeigename(person) {
  return person.funktion === "leitung" ? t("Leitung") : person.name;
}

// Name mit Rolle, damit sich jede Antwort zuordnen lässt.
function mitRolle(person) {
  return [anzeigename(person), person.rolle].filter(Boolean).join(" · ");
}

function zeichne(e) {
  const i = e.inhalt;
  const person = e.platz ? teilnehmer(e.platz) : null;
  const programm = (text) => el("p", "programm", text);
  switch (e.typ) {
    case "eroeffnung":
    case "beitrag": {
      const neben = [e.typ === "eroeffnung" ? t("Eröffnung") : "", person.modell,
        i.zu_lang ? t("über dem Wortlimit") : ""].filter(Boolean).join(" · ");
      return wortmeldung(`beitrag ${farbklasse(e.platz)}`, mitRolle(person), i.text, neben);
    }
    case "leitung":
      if (i.zwischenfrage) return wortmeldung("zwischenfrage", t("Zwischenfrage der Leitung"), i.zwischenfrage);
      if (i.grund && i.grund !== "konsens") {
        return wortmeldung("leitung", t("Die Leitung beendet: {grund}", { grund: t(GRUENDE[i.grund]) }),
          i.formulierung || i.begruendung);
      }
      return null;
    case "einwurf": return wortmeldung("auftraggeber", t("Auftraggeber"), i.text);
    case "klaerung":
      return wortmeldung("leitung", i.uebernommen_von
        ? t("Geklärt vor dem Start (übernommen aus Gespräch {nr})", { nr: i.uebernommen_von })
        : t("Geklärt vor dem Start"), i.punkte.map((p) => `${p.frage}\n${p.antwort
        ? `${t("Antwort")}: ${p.antwort}` : `${t("Annahme")}: ${meldung(p.annahme)}`}`).join("\n\n"));
    case "vorschlag": return wortmeldung("leitung", t("Vorschlag für den Schluss"), i.formulierung);
    case "stimme":
      return wortmeldung(`stimme ${farbklasse(e.platz)}`, `${mitRolle(person)}: ${t(i.stimme)}`, i.begruendung);
    case "abstimmung":
      return programm(i.konsens ? t("Ergebnis: Konsens.")
        : i.wegen_einwurf ? t("Abstimmung ungültig wegen eines Einwurfs. Es geht weiter.")
          : t("Kein Konsens. Es geht weiter."));
    case "auslassung":
      return programm(t("Ausfall: {name} ({aufgabe}), {grund}",
        { name: anzeigename(person), aufgabe: i.aufgabe, grund: meldung(i.grund) }));
    case "hinweis": return programm(meldung(i.text));
    case "pause": return programm(t("Gespräch pausiert."));
    case "fortgesetzt": return programm(t("Gespräch fortgesetzt."));
    case "bericht": return wortmeldung("bericht", t("Schlussbericht"), i.text);
    case "ende":
      return el("p", "programm ende", t("Beendet: {grund}.", { grund: t(GRUENDE[i.endgrund] || i.endgrund) }));
    default: return null;
  }
}

function neuesEreignis(e) {
  daten[e.typ] = e.inhalt;
  if (e.typ === "rollen") {
    for (const [id, rolle] of Object.entries(e.inhalt.rollen)) teilnehmer(id).rolle = rolle;
    zeichneTisch();
    // Schon angezeigte Wortmeldungen bekommen die Rolle nachträglich.
    document.querySelectorAll("#verlauf article[data-platz] h3").forEach((h3) => {
      h3.firstChild.textContent = mitRolle(teilnehmer(h3.parentElement.dataset.platz));
    });
  }
  const knoten = zeichne(e);
  if (!knoten) return;
  if (e.typ === "eroeffnung" || e.typ === "beitrag") {
    knoten.dataset.nr = e.nr;
    knoten.dataset.platz = e.platz;
    const knopf = el("button", "notizknopf", t("Notiz"));
    knopf.type = "button";
    knopf.addEventListener("click", () => notizUmschalten(e.nr));
    knoten.querySelector("h3").append(knopf);
    if ($("#mitnotizen").checked) ladeNotizenBald();
  }
  // Nur mitscrollen, wenn man schon am Ende liest.
  const unten = window.innerHeight + window.scrollY >= document.body.scrollHeight - 80;
  $("#verlauf").append(knoten);
  if (unten) window.scrollTo(0, document.body.scrollHeight);
}

function zeichneTisch() {
  $("#tisch").replaceChildren(...gespraech.teilnehmer.map((person) => {
    const eintrag = el("li", person.funktion === "leitung" ? "leitung" : farbklasse(person.id));
    eintrag.append(el("strong", "", anzeigename(person)));
    if (person.rolle) eintrag.append(el("span", "", person.rolle));
    eintrag.append(el("span", "leise", person.modell));
    return eintrag;
  }));
}

function zeichneEingabe() {
  const form = $("#eingabe");
  const art = zustand.wartet_auf;
  if (form.dataset.art === (art || "")) return;  // Eingaben nicht überschreiben
  form.dataset.art = art || "";
  form.replaceChildren();
  form.hidden = !art;
  if (!art) return;
  if (art === "antworten") {
    form.append(el("h2", "", t("Rückfragen")), el("p", "leise", t("Leere Felder werden zu sichtbaren Annahmen.")));
    for (const frage of daten.fragen.fragen) {
      const feld = el("label", "", frage);
      feld.append(el("textarea"));
      form.append(feld);
    }
    form.append(el("h2", "", t("Rollen (freiwillig)")),
      el("p", "leise", t("Eine eingetragene Rolle gilt für diese Person und steht neben ihrem Namen.")));
    for (const person of gespraech.teilnehmer.filter((p) => p.funktion === "diskutant")) {
      const feld = el("label", "", person.name);
      const eingabe = el("input");
      eingabe.value = person.rolle;
      eingabe.dataset.id = person.id;
      feld.append(eingabe);
      form.append(feld);
    }
  } else {
    form.append(el("h2", "", t("Vorgeschlagene Rollen")), el("p", "leise", t("Ändern oder bestätigen.")));
    for (const [id, rolle] of Object.entries(daten.rollen_vorschlag.rollen)) {
      const feld = el("label", "", teilnehmer(id).name);
      const eingabe = el("input");
      eingabe.value = rolle;
      eingabe.dataset.id = id;
      feld.append(eingabe);
      form.append(feld);
    }
  }
  form.append(el("button", "haupt", t(art === "antworten" ? "Antworten senden" : "Rollen bestätigen")));
  form.scrollIntoView({ block: "nearest" });
}

function zeichneStatus() {
  const s = zustand;
  let phase = t(PHASEN[s.zustand] || s.zustand);
  if (s.zustand === "beendet") phase = t("Beendet: {grund}", { grund: t(GRUENDE[s.endgrund] || s.endgrund) });
  else if (s.wartet_auf) phase += `: ${t("deine Eingabe ist gefragt")}`;
  else if (s.unterbrochen) phase += ` (${t("unterbrochen")})`;
  else if (s.wunsch === "pause" && s.zustand !== "pausiert") phase += ` (${t("Pause folgt")})`;
  else if (s.wunsch === "beenden") phase += ` (${t("Schlussbericht folgt")})`;
  // Die Kosten stehen in einem eigenen Element, damit der Ausdruck sie weglassen kann.
  $("#statuszeile").replaceChildren(
    [phase, t("Beitrag {zahl} von {von}", { zahl: s.beitraege, von: s.hoechstzahl })].join(" · "),
    el("span", "kosten", ` · ${t("{kosten} von {grenze} USD",
      { kosten: s.kosten.toFixed(4), grenze: s.kostengrenze.toFixed(2) })}`),
    gespraech.echt ? "" : ` (${t("simuliert")})`);

  const am = s.am_wort ? t("{name} schreibt …", { name: mitRolle(teilnehmer(s.am_wort)) })
    : s.laeuft ? t("Die Runde arbeitet …") : "";
  const wartend = s.einwuerfe_wartend.map((text) =>
    ` ${t("Dein Einwurf folgt nach diesem Schritt: {text}", { text })}`).join("");
  $("#amwort").textContent = (meldung(s.fehler) || "") + am + wartend;

  const beendet = s.zustand === "beendet";
  $("#steuerung").hidden = beendet;
  const sichtbar = {
    pause: s.laeuft && s.wunsch !== "pause",
    fortsetzen: s.zustand === "pausiert" || s.unterbrochen || s.wunsch === "pause",
    beenden: s.wunsch !== "beenden",
    abbrechen: true,
  };
  document.querySelectorAll("[data-art]").forEach((k) => {
    if (k.tagName === "BUTTON") k.hidden = !sichtbar[k.dataset.art];
  });
  zeichneEingabe();
}

// ---------- Notizen und Sicherheitsverlauf ----------

let ladeauftrag = null;

function ladeNotizenBald() {
  clearTimeout(ladeauftrag);
  ladeauftrag = setTimeout(ladeNotizen, 100);  // mehrere neue Beiträge zusammenfassen
}

async function ladeNotizen() {
  const id = gespraech.id;
  const liste = await api(`/api/gespraeche/${id}/notizen`);
  if (!gespraech || gespraech.id !== id) return;
  notizen = new Map(liste.map((n) => [n.nr, n]));
  zeichneNotizen();
}

function zeichneNotizen() {
  const alle = $("#mitnotizen").checked;
  document.querySelectorAll("#verlauf article[data-nr]").forEach((block) => {
    block.querySelector(".notiz")?.remove();
    const nr = Number(block.dataset.nr);
    if (!(alle || offeneNotizen.has(nr)) || !notizen.has(nr)) return;
    const n = notizen.get(nr).notiz;
    const kasten = el("div", "notiz");
    if (!n) {
      kasten.append(el("p", "", t("Keine Notiz: Die Antwort war nicht lesbar.")));
    } else {
      kasten.append(el("p", "", t("Notiz (nur für dich): {text}", { text: n.position })));
      kasten.append(el("p", "leise", t("Sicherheit {wert} von 100", { wert: n.sicherheit })
        + (n.geaendert ? ` · ${t("geändert, Auslöser: {text}", { text: n.ausloeser || t("nicht genannt") })}` : "")));
      if (n.staerkstes_gegenargument) {
        kasten.append(el("p", "leise", t("Stärkstes Gegenargument: {text}", { text: n.staerkstes_gegenargument })));
      }
    }
    block.append(kasten);
  });
  const feld = $("#sicherheit");
  feld.hidden = !alle;
  $("#gespraech").classList.toggle("breit", alle);
  if (alle) zeichneVerlauf(feld, gespraech.teilnehmer, [...notizen.values()]);
  $("#export").href = `/api/gespraeche/${gespraech.id}/export?notizen=${alle}`;
}

async function notizUmschalten(nr) {
  if (offeneNotizen.has(nr)) offeneNotizen.delete(nr);
  else offeneNotizen.add(nr);
  if (notizen.has(nr)) zeichneNotizen();
  else await ladeNotizen();
}

async function eingriff(art, koerper = {}) {
  $("#steuerfehler").textContent = "";
  try {
    if (gespraech.echt && art === "fortsetzen") {
      if (!await bestaetige(t("Fortsetzen ruft wieder kostenpflichtige Modelle auf. Bisher {kosten} USD, Obergrenze {grenze} USD.",
        { kosten: zustand.kosten.toFixed(4), grenze: zustand.kostengrenze.toFixed(2) }))) return;
      koerper.bestaetigt = true;
    }
    await api(`/api/gespraeche/${gespraech.id}/${art}`, koerper);
    if (zustand.zustand !== "beendet") verbinde(false);
    return true;
  } catch (fehler) {
    $("#steuerfehler").textContent = fehler.message;
    return false;
  }
}

function verbinde(neu) {
  if (!neu && strom && strom.readyState !== EventSource.CLOSED) return;
  if (strom) strom.close();
  $("#verlauf").replaceChildren();
  daten = {};
  notizen = new Map();
  strom = new EventSource(`/api/gespraeche/${gespraech.id}/strom`);
  strom.addEventListener("ereignis", (n) => neuesEreignis(JSON.parse(n.data)));
  strom.addEventListener("status", (n) => {
    zustand = JSON.parse(n.data);
    zeichneStatus();
    if (zustand.zustand === "beendet" && !zustand.laeuft) strom.close();
  });
}

async function zeigeGespraech(id) {
  gespraech = await api(`/api/gespraeche/${id}`);
  $("#auftrag").textContent = gespraech.auftrag;
  $("#kontext").textContent = gespraech.kontext;
  $("#hinweise").replaceChildren(...gespraech.hinweise.map((h) => el("p", "programm", meldung(h))));
  document.title = `${start.name} ${id}`;  // Dateiname beim Speichern als PDF
  $("#eingabe").dataset.art = "";
  $("#eingabe").hidden = true;
  zeichneTisch();
  offeneNotizen = new Set();
  notizen = new Map();
  $("#mitnotizen").checked = false;  // zuerst unbeeinflusst lesen
  zeichneNotizen();
  $("#neustart").href = `#neu-${id}`;
  $("#gespraech").hidden = false;
  verbinde(true);
}

// ---------- Start ----------

async function seiteWechseln() {
  if (strom) strom.close();
  strom = null;
  $("#einrichten").hidden = true;
  $("#gespraech").hidden = true;
  if (start) document.title = start.name;
  $("#statuszeile").textContent = "";
  const anker = location.hash.slice(1);
  const id = Number(anker);
  const reiter = REITER.includes(anker) ? anker : "neu";
  document.querySelectorAll("#reiter a").forEach((a) => {
    if (!id && a.dataset.reiter === reiter) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
  try {
    if (id) await zeigeGespraech(id);
    else await zeigeEinrichten(reiter, Number(anker.replace("neu-", "")) || null);
  } catch (fehler) {
    $("#statuszeile").textContent = meldung(fehler.message);
  }
}

async function beginne() {
  uebersetzeSeite();
  $("#sprachwahl").textContent = SPRACHE === "en" ? "Deutsch" : "English";
  $("#sprachwahl").addEventListener("click", () => {
    localStorage.setItem("sprache", SPRACHE === "en" ? "de" : "en");
    location.reload();
  });
  $("#pdf").addEventListener("click", () => window.print());
  start = await api("/api/start");
  document.title = start.name;
  $("#titel img").alt = start.name;
  const form = $("#formular");
  $("#mehr").addEventListener("click", platz);
  $("#tauschen").addEventListener("click", rollenWeitergeben);
  $("#merken").addEventListener("click", merkeBesetzung);
  $("#vergessen").addEventListener("click", vergissBesetzung);
  $("#mitnotizen").addEventListener("change", (e) => {
    if (e.target.checked) ladeNotizen();
    else { offeneNotizen.clear(); zeichneNotizen(); }
  });
  $("#simulation").addEventListener("change", plaetzeAnpassen);
  form.elements.rollen_modus.addEventListener("change", plaetzeAnpassen);
  form.addEventListener("submit", starten);
  form.elements.kontext.addEventListener("input", zeigeKontextgroesse);
  $("#anhaengen").addEventListener("click", () => $("#datei").click());
  $("#datei").addEventListener("change", fuegeDateiEin);
  form.addEventListener("change", merkeEinstellungen);
  // Enter in einem Feld der Einstellungen soll kein Gespräch starten.
  $("[data-seite=einstellungen]").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && e.target.tagName === "INPUT") e.preventDefault();
  });
  // Ungültige Werte auf dem anderen Reiter sichtbar machen.
  form.addEventListener("invalid", (e) => {
    if (e.target.closest("[data-seite=einstellungen]") && location.hash !== "#einstellungen") {
      location.hash = "einstellungen";
    }
  }, true);
  $("#zuruecksetzen").addEventListener("click", () => {
    localStorage.removeItem("einstellungen");
    setzeEinstellungen({ ...start.vorgaben, rollen_modus: form.elements.rollen_modus.value });
  });
  $("#verwerfen").addEventListener("click", () => {
    gefuellt = false;
    if (location.hash) location.hash = "";
    else seiteWechseln();
  });
  document.querySelectorAll("[data-sprache]").forEach((b) => {
    b.hidden = b.dataset.sprache !== SPRACHE;
    b.lang = b.dataset.sprache;
  });
  $("#einwurfform").addEventListener("submit", async (e) => {
    e.preventDefault();
    const feld = $("#einwurf");
    if (feld.value.trim() && await eingriff("einwurf", { text: feld.value })) feld.value = "";
  });
  document.querySelectorAll("button[data-art]").forEach((k) =>
    k.addEventListener("click", () => eingriff(k.dataset.art)));
  $("#eingabe").addEventListener("submit", (e) => {
    e.preventDefault();
    const art = zustand.wartet_auf;
    const koerper = { rollen: Object.fromEntries(
      [...e.target.querySelectorAll("input")].map((i) => [i.dataset.id, i.value])) };
    if (art === "antworten") koerper.antworten = [...e.target.querySelectorAll("textarea")].map((t) => t.value);
    eingriff(art, koerper);
  });
  window.addEventListener("hashchange", seiteWechseln);
  await seiteWechseln();

  try {
    modelle = await api("/api/modelle");
    $("#modelle").replaceChildren(...modelle.map((m) => {
      const option = el("option");
      option.value = m.id;
      option.label = t("Eingabe {ein} / Ausgabe {aus}", { ein: m.ein, aus: m.aus });
      return option;
    }));
  } catch (fehler) {
    $("#preisinfo").textContent = t("Die Modellliste von OpenRouter ist gerade nicht abrufbar. Die Simulation geht trotzdem.");
  }
}

beginne();
