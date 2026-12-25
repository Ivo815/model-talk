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

function el(art, klasse, text) {
  const knoten = document.createElement(art);
  if (klasse) knoten.className = klasse;
  if (text !== undefined) knoten.textContent = text;
  return knoten;
}

async function api(pfad, koerper) {
  const optionen = koerper === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(koerper),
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
  };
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

async function zeigeEinrichten() {
  start = await api("/api/start");
  const liste = $("#offene ul");
  liste.replaceChildren(...start.offene.map((g) => {
    const verweis = el("a", "", `${g.auftrag} (${PHASEN[g.zustand] || g.zustand})`);
    verweis.href = `#${g.id}`;
    const eintrag = el("li");
    eintrag.append(verweis);
    return eintrag;
  }));
  $("#offene").hidden = !start.offene.length;
  $("#einrichten").hidden = false;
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
      return wortmeldung("leitung", "Geklärt vor dem Start", i.punkte.map((p) =>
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
  const id = Number(location.hash.slice(1));
  try {
    if (id) await zeigeGespraech(id);
    else await zeigeEinrichten();
  } catch (fehler) {
    $("#statuszeile").textContent = fehler.message;
  }
}

async function beginne() {
  start = await api("/api/start");
  document.title = start.name;
  $("#titel").textContent = start.name;
  const form = $("#formular");
  for (const [feld, wert] of Object.entries(start.vorgaben)) {
    if (typeof wert === "boolean") form.elements[feld].checked = wert;
    else form.elements[feld].value = wert;
  }
  for (let i = 0; i < 3; i++) platz();

  $("#mehr").addEventListener("click", platz);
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
