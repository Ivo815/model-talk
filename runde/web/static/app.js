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
    throw new Error(inhalt.fehler || "Eingabe ungültig. Bitte die Felder prüfen.");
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
  name.ariaLabel = "Name";
  const modell = el("input", "modell");
  modell.setAttribute("list", "modelle");
  modell.placeholder = "Modell";
  modell.ariaLabel = "Modell";
  modell.autocomplete = "off";
  const rolle = el("input", "rolle");
  rolle.placeholder = "Rolle";
  rolle.ariaLabel = "Rolle";
  const weg = el("button", "weg", "Entfernen");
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

// Formular mit den Vorgaben oder mit den Einstellungen eines früheren Gesprächs füllen.
function fuelle(vorlage) {
  const form = $("#formular");
  form.reset();
  $("#meldung").textContent = "";
  $("#plaetze").replaceChildren();
  const einstellungen = { ...start.vorgaben, ...(vorlage ? vorlage.einstellungen : {}) };
  for (const feld of Object.keys(start.vorgaben)) {
    if (typeof start.vorgaben[feld] === "boolean") form.elements[feld].checked = einstellungen[feld];
    else form.elements[feld].value = einstellungen[feld];
  }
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
  $("#vergessen").hidden = !start.besetzung;
  $("#merkinfo").textContent = gemerkt ? "Gemerkte Besetzung eingesetzt." : "";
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
      throw new Error("Bitte zuerst jedem Platz und der Leitung ein Modell geben.");
    }
    start.besetzung = await api("/api/besetzung", { diskutanten, leitung }, "PUT");
    $("#vergessen").hidden = false;
    $("#merkinfo").textContent = "Gemerkt. Neue Gespräche beginnen mit dieser Besetzung.";
  } catch (fehler) {
    $("#merkinfo").textContent = fehler.message;
  }
}

async function vergissBesetzung() {
  try {
    await api("/api/besetzung", {}, "DELETE");
    start.besetzung = null;
    $("#vergessen").hidden = true;
    $("#merkinfo").textContent = "Gelöscht. Neue Gespräche beginnen mit leeren Plätzen.";
  } catch (fehler) {
    $("#merkinfo").textContent = fehler.message;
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
        ...pruefung.hinweise,
        `Geschätzte Kosten: rund ${pruefung.schaetzung.toFixed(3)} USD.`,
        `Obergrenze: ${eingaben.einstellungen.kostengrenze.toFixed(2)} USD.`,
      ].join("\n");
      if (!await bestaetige(text)) return;
      eingaben.bestaetigt = true;
    }
    const { id } = await api("/api/gespraeche", eingaben);
    location.hash = String(id);
  } catch (fehler) {
    $("#meldung").textContent = fehler.message;
  } finally {
    knopf.disabled = false;
  }
}

async function zeigeEinrichten(vorlageId) {
  start = await api("/api/start");
  const vorlage = vorlageId ? await api(`/api/gespraeche/${vorlageId}/vorlage`) : null;
  const liste = $("#archiv ul");
  liste.replaceChildren(...start.gespraeche.map((g) => {
    const verweis = el("a", "", g.auftrag);
    verweis.href = `#${g.id}`;
    const stand = g.zustand === "beendet" ? GRUENDE[g.endgrund] : `offen: ${PHASEN[g.zustand] || g.zustand}`;
    const datum = new Date(g.erstellt * 1000).toLocaleString("de-CH", { dateStyle: "short", timeStyle: "short" });
    const eintrag = el("li");
    eintrag.append(verweis, el("span", "leise", ` ${datum} · ${stand} · ${g.kosten.toFixed(4)} USD`));
    return eintrag;
  }));
  $("#archiv").hidden = Boolean(vorlage) || !start.gespraeche.length;
  $("#vorlageinfo").hidden = !vorlage;
  $("#vorlageinfo").textContent = vorlage
    ? `Einstellungen aus Gespräch ${vorlageId}. Es gilt das aktuelle Regelwerk.`
    : "";
  quelle = vorlage ? vorlageId : null;
  const anzahl = vorlage ? vorlage.rueckfragen : null;
  $("#uebernahme").hidden = anzahl === null;
  $("#uebernehmen").checked = anzahl !== null;
  $("#uebernahme span").textContent = anzahl
    ? `Rückfragen samt Antworten übernehmen (${anzahl}). Sonst werden sie neu gestellt.`
    : "Ohne Rückfragen starten wie damals. Sonst werden sie neu gestellt.";
  fuelle(vorlage);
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

function beschreibung(id) {
  const t = teilnehmer(id);
  return [t.rolle, t.modell].filter(Boolean).join(" · ");
}

function zeichne(e) {
  const i = e.inhalt;
  const t = e.platz ? teilnehmer(e.platz) : null;
  switch (e.typ) {
    case "eroeffnung":
    case "beitrag": {
      const neben = [e.typ === "eroeffnung" ? "Eröffnung" : "", beschreibung(e.platz),
        i.zu_lang ? "über dem Wortlimit" : ""].filter(Boolean).join(" · ");
      return wortmeldung(`beitrag ${farbklasse(e.platz)}`, t.name, i.text, neben);
    }
    case "leitung":
      if (i.zwischenfrage) return wortmeldung("zwischenfrage", "Zwischenfrage der Leitung", i.zwischenfrage);
      if (i.grund && i.grund !== "konsens") {
        return wortmeldung("leitung", `Die Leitung beendet: ${GRUENDE[i.grund]}`,
          i.formulierung || i.begruendung);
      }
      return null;
    case "einwurf": return wortmeldung("auftraggeber", "Auftraggeber", i.text);
    case "klaerung":
      return wortmeldung("leitung", i.uebernommen_von
        ? `Geklärt vor dem Start (übernommen aus Gespräch ${i.uebernommen_von})` : "Geklärt vor dem Start", i.punkte.map((p) =>
        `${p.frage}\n${p.antwort ? "Antwort: " + p.antwort : "Annahme: " + p.annahme}`).join("\n\n"));
    case "vorschlag": return wortmeldung("leitung", "Vorschlag für den Schluss", i.formulierung);
    case "stimme":
      return wortmeldung(`stimme ${farbklasse(e.platz)}`, `${t.name}: ${i.stimme}`, i.begruendung);
    case "abstimmung":
      return el("p", "programm", i.konsens ? "Ergebnis: Konsens."
        : i.wegen_einwurf ? "Abstimmung ungültig wegen eines Einwurfs. Es geht weiter."
          : "Kein Konsens. Es geht weiter.");
    case "auslassung":
      return el("p", "programm", `Ausfall: ${t.name} (${i.aufgabe}), ${i.grund}`);
    case "hinweis": return el("p", "programm", i.text);
    case "pause": return el("p", "programm", "Gespräch pausiert.");
    case "fortgesetzt": return el("p", "programm", "Gespräch fortgesetzt.");
    case "bericht": return wortmeldung("bericht", "Schlussbericht", i.text);
    case "ende": return el("p", "programm ende", `Beendet: ${GRUENDE[i.endgrund] || i.endgrund}.`);
    default: return null;
  }
}

function neuesEreignis(e) {
  daten[e.typ] = e.inhalt;
  if (e.typ === "rollen") {
    for (const [id, rolle] of Object.entries(e.inhalt.rollen)) teilnehmer(id).rolle = rolle;
    zeichneTisch();
  }
  const knoten = zeichne(e);
  if (!knoten) return;
  if (e.typ === "eroeffnung" || e.typ === "beitrag") {
    knoten.dataset.nr = e.nr;
    const knopf = el("button", "notizknopf", "Notiz");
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
  $("#tisch").replaceChildren(...gespraech.teilnehmer.map((t) => {
    const eintrag = el("li", t.funktion === "leitung" ? "leitung" : farbklasse(t.id));
    eintrag.append(el("strong", "", t.name), el("span", "leise", beschreibung(t.id)));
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
    form.append(el("h2", "", "Rückfragen"), el("p", "leise", "Leere Felder werden zu sichtbaren Annahmen."));
    for (const frage of daten.fragen.fragen) {
      const feld = el("label", "", frage);
      feld.append(el("textarea"));
      form.append(feld);
    }
  } else {
    form.append(el("h2", "", "Vorgeschlagene Rollen"), el("p", "leise", "Ändern oder bestätigen."));
    for (const [id, rolle] of Object.entries(daten.rollen_vorschlag.rollen)) {
      const feld = el("label", "", teilnehmer(id).name);
      const eingabe = el("input");
      eingabe.value = rolle;
      eingabe.dataset.id = id;
      feld.append(eingabe);
      form.append(feld);
    }
  }
  form.append(el("button", "haupt", art === "antworten" ? "Antworten senden" : "Rollen bestätigen"));
  form.scrollIntoView({ block: "nearest" });
}

function zeichneStatus() {
  const s = zustand;
  let phase = PHASEN[s.zustand] || s.zustand;
  if (s.zustand === "beendet") phase = `Beendet: ${GRUENDE[s.endgrund] || s.endgrund}`;
  else if (s.wartet_auf) phase += ": deine Eingabe ist gefragt";
  else if (s.unterbrochen) phase += " (unterbrochen)";
  else if (s.wunsch === "pause" && s.zustand !== "pausiert") phase += " (Pause folgt)";
  else if (s.wunsch === "beenden") phase += " (Schlussbericht folgt)";
  $("#statuszeile").textContent = [
    phase,
    `Beitrag ${s.beitraege} von ${s.hoechstzahl}`,
    `${s.kosten.toFixed(4)} von ${s.kostengrenze.toFixed(2)} USD${gespraech.echt ? "" : " (simuliert)"}`,
  ].join(" · ");

  const am = s.am_wort ? `${teilnehmer(s.am_wort).name} schreibt …` : s.laeuft ? "Die Runde arbeitet …" : "";
  const wartend = s.einwuerfe_wartend.map((t) => ` Dein Einwurf folgt nach diesem Schritt: ${t}`).join("");
  $("#amwort").textContent = (s.fehler || "") + am + wartend;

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
      kasten.append(el("p", "", "Keine Notiz: Die Antwort war nicht lesbar."));
    } else {
      kasten.append(el("p", "", `Notiz (nur für dich): ${n.position}`));
      kasten.append(el("p", "leise", `Sicherheit ${n.sicherheit} von 100`
        + (n.geaendert ? ` · geändert, Auslöser: ${n.ausloeser || "nicht genannt"}` : "")));
      if (n.staerkstes_gegenargument) {
        kasten.append(el("p", "leise", `Stärkstes Gegenargument: ${n.staerkstes_gegenargument}`));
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
      if (!await bestaetige(`Fortsetzen ruft wieder kostenpflichtige Modelle auf. Bisher ${
        zustand.kosten.toFixed(4)} USD, Obergrenze ${zustand.kostengrenze.toFixed(2)} USD.`)) return;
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
  $("#hinweise").replaceChildren(...gespraech.hinweise.map((h) => el("p", "programm", h)));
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
  $("#statuszeile").textContent = "";
  const anker = location.hash.slice(1);
  const id = Number(anker);
  try {
    if (id) await zeigeGespraech(id);
    else await zeigeEinrichten(Number(anker.replace("neu-", "")) || null);
  } catch (fehler) {
    $("#statuszeile").textContent = fehler.message;
  }
}

async function beginne() {
  start = await api("/api/start");
  document.title = start.name;
  $("#titel").textContent = start.name;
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
    const koerper = art === "antworten"
      ? { antworten: [...e.target.querySelectorAll("textarea")].map((t) => t.value) }
      : { rollen: Object.fromEntries([...e.target.querySelectorAll("input")].map((i) => [i.dataset.id, i.value])) };
    eingriff(art, koerper);
  });
  window.addEventListener("hashchange", seiteWechseln);
  await seiteWechseln();

  try {
    modelle = await api("/api/modelle");
    $("#modelle").replaceChildren(...modelle.map((m) => {
      const option = el("option");
      option.value = m.id;
      option.label = `Eingabe ${m.ein} / Ausgabe ${m.aus}`;
      return option;
    }));
  } catch (fehler) {
    $("#preisinfo").textContent = "Die Modellliste von OpenRouter ist gerade nicht abrufbar. Die Simulation geht trotzdem.";
  }
}

beginne();
