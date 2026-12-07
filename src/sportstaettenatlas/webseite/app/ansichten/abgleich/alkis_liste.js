// ALKIS-Abgleich als Liste (Umschalter in alkis.js): je Gruppe die Einträge des gewählten
// Gebiets – bestätigt (ALKIS-Sportstätte mit Eintrag im Atlas), Lage prüfen (Atlas-Eintrag,
// nächste ALKIS-Sportstätte 100–200 m entfernt), nicht in ALKIS, nur in ALKIS, Fehler in ALKIS
// (Befund aus daten/abgleich/alkis.csv: keine Sportstätte, gibt es nicht mehr). Suche,
// Sortierung, CSV-Download; „Karte“ springt zum Eintrag, dazu die Vorschläge.
import { gebietName, gemeindeName, imGebiet } from "../../karte/gebiete.js";
import { esc, leer, suchtext, zahl } from "../../lib/text.js";
import { ANSICHTEN, merkeZustand } from "../umschalten.js";

const SCHRITT = 200;  // so viele Zeilen auf einmal, „weitere zeigen“ lädt nach
export const GRUPPEN = [
  ["bestaetigt", "Bestätigt", "ALKIS-Sportstätte mit Eintrag im Atlas"],
  ["lage", "Lage prüfen", "Eintrag im Atlas, nächste ALKIS-Sportstätte 100–200 m entfernt"],
  ["nicht", "Nicht in ALKIS", "Eintrag im Atlas ohne ALKIS-Sportstätte im Umkreis von 200 m"],
  ["nur", "Nur in ALKIS", "ALKIS-Sportstätte ohne Eintrag im Atlas – vielleicht neu"],
  ["fehler", "Fehler in ALKIS", "ALKIS-Sportstätte, die laut Befund keine (mehr) ist"],
];
const ZUORDNUNG = "gehört zu Sportstätte";  // wie modell.BEFUNDE
const SPALTEN = [["name", "Name"], ["typ", "Typ"], ["gemeinde", "Gemeinde"], ["hinweis", "Hinweis"]];
// Lage einer ALKIS-Sportstätte: lat/lon der Datei, sonst die Mitte ihrer Geometrie
export function mitte(f) {
  const p = f.properties;
  if (p.lat != null && p.lon != null) return [p.lat, p.lon];
  const xs = [], ys = [];
  const sammle = c => (typeof c[0] === "number" ? (xs.push(c[0]), ys.push(c[1])) : c.forEach(sammle));
  if (f.geometry) sammle(f.geometry.coordinates);
  if (!xs.length) return [null, null];
  const spanne = w => w.reduce(([lo, hi], v) => [Math.min(lo, v), Math.max(hi, v)], [Infinity, -Infinity]);
  const [s, n] = spanne(ys), [w, o] = spanne(xs);
  return [(s + n) / 2, (w + o) / 2];
}
const einID = v => (leer(v) ? "" : String(Array.isArray(v) ? (v.length === 1 ? v[0] : "") : v).toLowerCase());

// Zeilen aus den Dateien des Abgleichs: { gruppe, name, typ, gemeinde, hinweis, ars, lat, lon,
// alkis (ID der ALKIS-Sportstätte), atlas (ID im Bestand), text (für die Suche) }
export function alkisZeilen(STAETTEN, ATLAS) {
  const nachId = Object.fromEntries(STAETTEN.features.map(f => [f.properties.sportstaette_id, f.properties]));
  const out = [];
  for (const f of STAETTEN.features) {
    const p = f.properties, bestaetigt = p.verifikation_stufe === "bestätigt", [lat, lon] = mitte(f);
    const fehler = !leer(p.befund) && p.befund !== ZUORDNUNG, datum = p.befund_datum ? ` (${p.befund_datum})` : "";
    out.push({
      gruppe: fehler ? "fehler" : bestaetigt ? "bestaetigt" : "nur",
      name: (bestaetigt && p.alt_name) || p.name || p.typ || p.sportstaette_id,
      typ: p.kategorie || p.typ || p.typgruppe || "",
      hinweis: fehler ? `Befund: ${p.befund}${datum}`
        : p.befund === ZUORDNUNG ? `von Hand zugeordnet${datum}; ALKIS: ${p.typ || p.typgruppe || "Sportstätte"}`
        : bestaetigt ? `ALKIS: ${p.typ || p.typgruppe || "Sportstätte"}`
        : p.verifikation_stufe === "nur ALKIS – unbestimmt" ? "ALKIS: nur „Sportanlage“ (Art unbestimmt)" : (p.anlagentypen || ""),
      ars: p.ars, lat, lon, alkis: p.sportstaette_id, atlas: bestaetigt ? einID(p.alt_atlas_id) : "",
      text: suchtext([p.name, p.typ, p.adresse, p.sportstaette_id, p.alt_name, p.alt_adresse, p.alt_atlas_id]),
    });
  }
  for (const f of ATLAS.features) {
    const p = f.properties, [lon, lat] = f.geometry.coordinates, nah = p.status === "nah";
    const ziel = nachId[p.naechste_sportstaette_id];
    out.push({
      gruppe: nah ? "lage" : "nicht",
      name: p.alt_name || "Atlas-Eintrag", typ: p.alt_typ || "",
      hinweis: nah ? `${p.abstand_m != null ? zahl(Math.round(p.abstand_m)) + " m bis " : ""}`
        + `ALKIS-Sportstätte ${ziel ? ziel.name || ziel.typ || "" : ""}`.trim()
        : (p.alkis_nutzung_vor_ort ? `ALKIS hier: ${p.alkis_nutzung_vor_ort}` : ""),
      ars: p.ars, lat, lon, alkis: nah ? p.naechste_sportstaette_id || "" : "", atlas: einID(p.alt_atlas_id),
      text: suchtext([p.alt_name, p.alt_typ, p.alt_adresse, p.alt_atlas_id, p.alt_id]),
    });
  }
  for (const z of out) z.gemeinde = gemeindeName(z.ars);
  return out;
}

// el: Element der Seite; zeilen aus alkisZeilen; zurKarte(zeile) wechselt zur Karte
export function alkisListe(el, zeilen, { zurKarte, start }) {
  const z = { gruppe: GRUPPEN.some(g => g[0] === start.get("gruppe")) ? start.get("gruppe") : "nur",
    q: start.get("q") || "", sort: start.get("sort") || "", ab: start.get("ab") === "1" };
  let zeigen = SCHRITT;
  const imGebietZ = () => zeilen.filter(x => imGebiet(x.ars));
  function auswahl() {
    const w = suchtext([z.q]);
    let l = imGebietZ().filter(x => x.gruppe === z.gruppe && (!w || x.text.includes(w) || suchtext([x.gemeinde]).includes(w)));
    if (z.sort) l = l.slice().sort((a, b) => String(a[z.sort]).localeCompare(String(b[z.sort]), "de") * (z.ab ? -1 : 1));
    return l;
  }
  function aktionen(x) {
    const teile = [`<a href="#" data-alkis-karte="${zeilen.indexOf(x)}" title="Auf der Karte zeigen">Karte</a>`];
    const v = ANSICHTEN.vorschlag;
    if (v && x.gruppe === "nur") teile.push(`<a href="#" data-vorschlag-alkis="${esc(x.alkis)}">als neue Sportstätte vorschlagen</a>`,
      `<a href="#" data-alkis-befund="${esc(x.alkis)}">als Fehler in ALKIS melden</a>`);
    else if (v && x.atlas && v.hat(x.atlas)) teile.push(`<a href="#" data-bearbeiten="${esc(x.atlas)}">Angaben ändern</a>`);
    return teile.join(" · ");
  }
  function zeichne() {
    const imG = imGebietZ(), n = Object.fromEntries(GRUPPEN.map(([g]) => [g, imG.filter(x => x.gruppe === g).length]));
    const l = auswahl(), gruppe = GRUPPEN.find(g => g[0] === z.gruppe);
    const pfeil = k => (z.sort === k ? (z.ab ? " ▼" : " ▲") : "");
    el.innerHTML = `<div class="inhalt liste-inhalt alkis-liste"><h2>ALKIS-Abgleich: ${esc(gebietName())}</h2>`
      + `<div class="reiter"><button type="button" data-alkis-modus="karte">Auf der Karte zeigen</button></div>`
      + `<div class="reiter teile">` + GRUPPEN.map(([g, t, erkl]) => `<button type="button" data-gruppe="${g}" `
        + `aria-pressed="${z.gruppe === g}" title="${esc(erkl)}">${esc(t)} <span class="klein">${zahl(n[g])}</span></button>`).join("")
      + `</div><div class="reiter filter-zeile"><input type="search" data-f="q" value="${esc(z.q)}" `
      + `placeholder="Name, Gemeinde, ID suchen" aria-label="Suchen"><button type="button" data-csv>CSV herunterladen</button></div>`
      + `<p class="unter">${esc(gruppe[2])} · ${zahl(l.length)} ${l.length === 1 ? "Eintrag" : "Einträge"}</p>`
      + `<table class="tabelle liste"><thead><tr>` + SPALTEN.map(([k, t]) => `<th data-sort="${k}">${t}${pfeil(k)}</th>`).join("")
      + `<th></th></tr></thead><tbody>`
      + (l.slice(0, zeigen).map(x => `<tr><td>${esc(x.name)}</td><td class="klein">${esc(x.typ)}</td>`
        + `<td class="klein">${esc(x.gemeinde)}</td><td class="klein">${esc(x.hinweis)}</td>`
        + `<td class="klein">${aktionen(x)}</td></tr>`).join("")
        || `<tr><td colspan="5" class="klein">Keine Einträge.</td></tr>`)
      + `</tbody></table>`
      + (l.length > zeigen ? `<button type="button" class="knopf2" data-mehr>weitere ${zahl(Math.min(SCHRITT, l.length - zeigen))} `
        + `von ${zahl(l.length - zeigen)} zeigen</button>` : "") + `</div>`;
    merkeZustand();
  }
  function csv() {
    const kopf = ["gruppe", "name", "typ", "gemeinde", "hinweis", "lat", "lon", "alkis_id", "atlas_id"];
    const feld = v => { const t = String(v ?? ""); return /[;"\n]/.test(t) ? `"${t.replace(/"/g, '""')}"` : t; };
    const titel = Object.fromEntries(GRUPPEN.map(([g, t]) => [g, t]));
    const text = [kopf.join(";"), ...auswahl().map(x => [titel[x.gruppe], x.name, x.typ, x.gemeinde, x.hinweis,
      x.lat, x.lon, x.alkis, x.atlas].map(feld).join(";"))].join("\r\n");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob(["﻿" + text], { type: "text/csv;charset=utf-8" }));
    a.download = `alkis_${z.gruppe}.csv`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  el.addEventListener("input", ev => {
    if (ev.target.dataset.f !== "q") return;
    z.q = ev.target.value; zeigen = SCHRITT;
    const pos = ev.target.selectionStart; zeichne();
    const neu = el.querySelector('[data-f="q"]'); neu.focus(); neu.setSelectionRange(pos, pos);
  });
  el.addEventListener("click", ev => {
    const t = ev.target;
    const g = t.closest("[data-gruppe]");
    if (g) { z.gruppe = g.dataset.gruppe; z.sort = ""; zeigen = SCHRITT; zeichne(); return; }
    const th = t.closest("th[data-sort]");
    if (th) { const k = th.dataset.sort; z.ab = z.sort === k ? !z.ab : false; z.sort = k; zeichne(); return; }
    if (t.closest("[data-mehr]")) { zeigen += SCHRITT; zeichne(); return; }
    if (t.closest("[data-csv]")) { csv(); return; }
    const k = t.closest("[data-alkis-karte]");
    if (k) { ev.preventDefault(); zurKarte(zeilen[Number(k.dataset.alkisKarte)]); }
  });
  return {
    zeigen() { el.hidden = false; zeichne(); },
    verbergen() { el.hidden = true; },
    gebietGeaendert() { if (!el.hidden) { zeigen = SCHRITT; zeichne(); } },
    zustand: () => [["gruppe", z.gruppe !== "nur" ? z.gruppe : ""], ["q", z.q], ["sort", z.sort], ["ab", z.sort && z.ab ? "1" : ""]]
      .filter(([, v]) => v).map(([k, v]) => `${k}=${encodeURIComponent(v)}`).join("&"),
  };
}
