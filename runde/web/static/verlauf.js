// Sicherheitsverlauf: eine Linie je Platz. Alles wird als Knoten gebaut, nie als HTML.
"use strict";

function zeichneVerlauf(ziel, teilnehmer, eintraege) {
  const knoten = (art, attribute = {}, text) => {
    const k = document.createElementNS("http://www.w3.org/2000/svg", art);
    for (const [name, wert] of Object.entries(attribute)) k.setAttribute(name, wert);
    if (text !== undefined) k.textContent = text;
    return k;
  };
  const html = (art, text, klasse) => {
    const k = document.createElement(art);
    if (text !== undefined) k.textContent = text;
    if (klasse) k.className = klasse;
    return k;
  };

  // x: 0 ist die Eröffnung, danach zählen die Diskussionsbeiträge der ganzen Runde.
  let nummer = 0;
  const punkte = [...eintraege].sort((a, b) => a.nr - b.nr).map((e) => ({
    ...e, x: e.typ === "beitrag" ? ++nummer : 0,
  })).filter((e) => e.notiz);
  const runde = teilnehmer.filter((t) => t.funktion === "diskutant")
    .map((s, i) => ({ ...s, klasse: `farbe${i % 8}`, punkte: punkte.filter((p) => p.platz === s.id) }));
  const ort = (p) => (p.x === 0 ? t("Eröffnung") : t("Beitrag {zahl}", { zahl: p.x }));

  const offen = ziel.querySelector("details")?.open;
  ziel.replaceChildren(html("h2", t("Sicherheitsverlauf")),
    html("p", t("Selbstauskunft der Modelle, 0 bis 100. Zwischen Modellen kaum vergleichbar."), "leise"));

  const legende = html("ul", undefined, "legende");
  runde.forEach((s) => legende.append(html("li", [s.name, s.rolle].filter(Boolean).join(" · "), s.klasse)));
  ziel.append(legende);

  const B = 440, H = 240, links = 30, rechts = 56, oben = 10, unten = 30;
  const ende = Math.max(nummer, 4);
  const x = (v) => links + (v / ende) * (B - links - rechts);
  const y = (v) => oben + (1 - v / 100) * (H - oben - unten);
  const bild = knoten("svg", { viewBox: `0 0 ${B} ${H}`, role: "img",
    "aria-label": t("Sicherheit je Teilnehmer über die Beiträge; Werte auch in der Tabelle darunter") });
  for (const v of [0, 25, 50, 75, 100]) {
    bild.append(knoten("line", { x1: links, x2: B - rechts, y1: y(v), y2: y(v), class: "gitter" }),
      knoten("text", { x: links - 6, y: y(v) + 4, "text-anchor": "end" }, v));
  }
  const schritt = Math.max(1, Math.ceil(ende / 8));
  for (let v = 0; v <= ende; v += schritt) {
    bild.append(knoten("text", { x: x(v), y: H - unten + 16, "text-anchor": "middle" }, v === 0 ? t("Start") : v));
  }
  bild.append(knoten("text", { x: (links + B - rechts) / 2, y: H - 2, "text-anchor": "middle" }, t("Beitrag der Runde")));

  for (const s of runde) {
    if (!s.punkte.length) continue;
    const gruppe = knoten("g", { class: s.klasse });
    gruppe.append(knoten("polyline", { class: "linie",
      points: s.punkte.map((p) => `${x(p.x)},${y(p.notiz.sicherheit)}`).join(" ") }));
    for (const p of s.punkte) {
      const cx = x(p.x), cy = y(p.notiz.sicherheit);
      const marke = knoten("g");
      let tipp = `${s.name}, ${ort(p)}: ${t("Sicherheit {wert}", { wert: p.notiz.sicherheit })}. ${p.notiz.position}`;
      if (p.notiz.geaendert) {
        tipp += ` ${t("Geändert, Auslöser: {text}", { text: p.notiz.ausloeser || t("nicht genannt") })}`;
        marke.append(knoten("path", { class: "wechsel",
          d: `M${cx} ${cy - 7}L${cx + 7} ${cy}L${cx} ${cy + 7}L${cx - 7} ${cy}Z` }));
      } else {
        marke.append(knoten("circle", { class: "punkt", cx, cy, r: 4.5 }));
      }
      marke.append(knoten("circle", { class: "treffer", cx, cy, r: 11 }), knoten("title", {}, tipp));
      gruppe.append(marke);
    }
    bild.append(gruppe);
  }

  // Namen rechts neben der Zeichenfläche, auf Höhe des letzten Werts, ohne Überlappung.
  const enden = runde.filter((s) => s.punkte.length).map((s) => {
    const p = s.punkte[s.punkte.length - 1];
    return { name: s.name, x: B - rechts + 12, y: y(p.notiz.sicherheit) + 4 };
  }).sort((a, b) => a.y - b.y);
  enden.forEach((e, i) => { if (i && e.y - enden[i - 1].y < 12) e.y = enden[i - 1].y + 12; });
  enden.forEach((e) => bild.append(knoten("text", { x: e.x, y: e.y }, e.name)));
  ziel.append(bild);

  ziel.append(html("h3", t("Positionswechsel (Raute)")));
  const wechsel = runde.flatMap((s) => s.punkte.filter((p) => p.notiz.geaendert).map((p) => ({ s, p })))
    .sort((a, b) => a.p.nr - b.p.nr);
  if (wechsel.length) {
    const liste = html("ul");
    wechsel.forEach(({ s, p }) => liste.append(html("li", `${s.name}, ${ort(p)}. ${t("Auslöser: {text}. Jetzt: {position}",
      { text: p.notiz.ausloeser || t("nicht genannt"), position: p.notiz.position })}`)));
    ziel.append(liste);
  } else {
    ziel.append(html("p", t("Bisher keine."), "leise"));
  }

  const klappe = html("details");
  klappe.open = Boolean(offen);
  const tabelle = html("table");
  const kopf = html("tr");
  ["Wo", "Wer", "Sicherheit"].forEach((s) => kopf.append(html("th", t(s))));
  tabelle.append(kopf);
  for (const p of punkte) {
    const zeile = html("tr");
    const wer = runde.find((s) => s.id === p.platz);
    [ort(p), wer.name, p.notiz.sicherheit].forEach((s) => zeile.append(html("td", s)));
    tabelle.append(zeile);
  }
  klappe.append(html("summary", t("Werte als Tabelle")), tabelle);
  ziel.append(klappe);
}
