// Analyse „Versorgung je Kreis“: Sportstätten und Sportanlagen des Atlas je 10 000 Einwohner
// (Code: src/sportstaettenatlas/analysen/versorgung.py, Datei docs/daten/analysen/versorgung/
// kreise.json). Nur Ist-Werte. Auf der Karte die Kreise in fünf Stufen einer Farbe (Quintile der
// gewählten Kennzahl), als Tabelle alle Werte, sortierbar, mit CSV. Liefert ein Objekt wie eine
// Ansicht (siehe bereich.js).
import { GEBIET, ladeUmrisse } from "../../karte/gebiete.js";
import { karte, panelDiv } from "../../karte/karte.js";
import { esc, zahl } from "../../lib/text.js";
import { fertig, holeJson, zeigeLaden } from "../../seite.js";
import { merkeZustand } from "../umschalten.js";

// Sequentiell, eine Farbe, hell → dunkel (dataviz: blaue Rampe, Stufen 100/250/400/550/700)
const STUFEN = ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"];
const OHNE = "#d9d8d4";
const dezimal = (x, n = 1) => (x == null ? "–" : x.toLocaleString("de-DE", { minimumFractionDigits: n, maximumFractionDigits: n }));

export function analyseVersorgung() {
  const start = new URLSearchParams(location.hash.slice(1));
  const seite = document.getElementById("seite-analysen");
  let modus = start.get("modus") === "tabelle" ? "tabelle" : "karte", sichtbarJetzt = false;
  let D = null, UMRISSE = null, ebene = null, legende = null;
  let kennzahl = start.get("kennzahl") || "sportstaetten";
  const sort = { k: start.get("sort") || "", ab: start.get("ab") === "1" };

  const kennzahlen = () => [["sportstaetten", "Sportstätten"], ["sportanlagen", "Sportanlagen"],
    ...D.gruppen.filter(([g]) => D.kreise.some(k => k.gruppen[g])).map(([g, t]) => [g, `Anlagen: ${t}`])];
  const titelVon = k => (kennzahlen().find(x => x[0] === k) || [k, k])[1];
  const anzahl = (z, k) => (k === "sportstaetten" || k === "sportanlagen" ? z[k] : z.gruppen[k] || 0);
  const wert = (z, k) => (z.je[k] ?? (z.einwohner ? 0 : null));
  function grenzen() {  // Quintile über alle Kreise; gleiche Grenzen fallen zusammen
    const w = D.kreise.map(z => wert(z, kennzahl)).filter(x => x != null).sort((a, b) => a - b);
    if (!w.length) return [];
    const g = [1, 2, 3, 4].map(i => w[Math.min(w.length - 1, Math.floor(i * w.length / 5))]);
    return [...new Set(g)].filter(b => b > w[0]);
  }
  const stufe = (x, g) => (x == null ? -1 : g.filter(b => x >= b).length);
  // Farbe der Stufe i von n: über die ganze Rampe verteilt (bei einer Stufe die mittlere)
  const farbe = (i, n) => (i < 0 ? OHNE : STUFEN[n < 2 ? 2 : Math.round(i * (STUFEN.length - 1) / (n - 1))]);

  async function starte() {
    zeigeLaden("Versorgung je Kreis wird geladen …");
    [D, UMRISSE] = await Promise.all([holeJson("analysen/versorgung/kreise.json"), ladeUmrisse("kreis")]);
    fertig();
    if (!D) throw new Error("Versorgung je Kreis fehlt (analysen/versorgung/kreise.json)");
    if (!kennzahlen().some(x => x[0] === kennzahl)) kennzahl = "sportstaetten";
    for (const [g] of D.gruppen) {  // Landeswert je Gruppe
      const n = D.kreise.reduce((s, z) => s + (z.gruppen[g] || 0), 0);
      D.land.je[g] = D.land.einwohner ? n / D.land.einwohner * D.je_einwohner : null;
    }
    seite.addEventListener("click", ev => {
      const th = ev.target.closest("th[data-sort]");
      if (th) { sort.ab = sort.k === th.dataset.sort ? !sort.ab : false; sort.k = th.dataset.sort; zeichneTabelle(); return; }
      if (ev.target.closest("[data-versorgung-modus]")) wechsle("karte");
      if (ev.target.closest("[data-csv]")) csv();
    });
    seite.addEventListener("change", ev => { if (ev.target.dataset.kennzahl !== undefined) setzeKennzahl(ev.target.value); });
  }
  function tooltip(z) {
    return `<div class="tip"><h3>${esc(z.name)} <span class="q">${esc(z.bez || "")}</span></h3><table class="meta">`
      + `<tr><td>Einwohner</td><td>${zahl(z.einwohner)}</td></tr>`
      + `<tr><td>${esc(titelVon(kennzahl))}</td><td>${zahl(anzahl(z, kennzahl))}</td></tr>`
      + `<tr><td>je ${zahl(D.je_einwohner)} Einwohner</td><td><b>${dezimal(wert(z, kennzahl), 2)}</b></td></tr>`
      + `<tr><td>Land</td><td>${dezimal(D.land.je[kennzahl], 2)} je ${zahl(D.je_einwohner)}</td></tr></table></div>`;
  }
  function zeichneKarte() {
    if (ebene) karte.removeLayer(ebene);
    const g = grenzen(), nach = new Map(D.kreise.map(z => [z.s, z]));
    ebene = L.geoJSON(UMRISSE || { type: "FeatureCollection", features: [] }, {
      style: f => {
        const z = nach.get(f.properties.s), i = z ? stufe(wert(z, kennzahl), g) : -1;
        const gewaehlt = GEBIET && (GEBIET.s.startsWith(f.properties.s) || f.properties.s.startsWith(GEBIET.s));
        return { color: gewaehlt ? "#871D33" : "#fff", weight: gewaehlt ? 2.5 : 1, fillColor: farbe(i, g.length + 1),
          fillOpacity: 0.85 };
      },
      onEachFeature: (f, l) => { const z = nach.get(f.properties.s); if (z) l.bindTooltip(() => tooltip(z), { sticky: true }); },
    }).addTo(karte);
    zeichneLegende(g);
  }
  function zeichneLegende(g) {
    const div = legende && legende.getContainer && legende.getContainer();
    if (!div) return;
    const n = g.length + 1;
    const bis = i => (n === 1 ? "alle Kreise" : i === 0 ? `unter ${dezimal(g[0], 2)}` : i === g.length ? `ab ${dezimal(g[i - 1], 2)}`
      : `${dezimal(g[i - 1], 2)} bis unter ${dezimal(g[i], 2)}`);
    div.querySelector(".stufen").innerHTML = Array.from({ length: n }, (_, i) => `<div class="stufe"><span class="swatch" `
      + `style="background:${farbe(i, n)}"></span>${bis(i)}</div>`).join("")
      + (D.kreise.some(z => !z.einwohner) ? `<div class="stufe"><span class="swatch" style="background:${OHNE}"></span>ohne Einwohnerzahl</div>` : "");
    div.querySelector(".landwert").textContent = `Land gesamt: ${dezimal(D.land.je[kennzahl], 2)} je ${zahl(D.je_einwohner)} Einwohner`;
  }
  function auswahlHtml() {
    return `<label class="kennzahl-wahl"><span>Kennzahl je ${zahl(D.je_einwohner)} Einwohner</span><select data-kennzahl>`
      + kennzahlen().map(([k, t]) => `<option value="${esc(k)}"${k === kennzahl ? " selected" : ""}>${esc(t)}</option>`).join("")
      + `</select></label>`;
  }
  function baueLegende() {
    legende = L.control({ position: "topright" });
    legende.onAdd = () => {
      const div = panelDiv("filter");
      div.innerHTML = `<h1>Versorgung je Kreis</h1>`
        + `<button type="button" class="knopf2" data-tabelle>Als Tabelle zeigen</button>${auswahlHtml()}`
        + `<div class="stufen"></div><div class="landwert hinweis"></div>`
        + `<hr><span style="color:#666">Ist-Werte aus dem Atlas, so vollständig wie der Bestand; fünf Stufen mit je `
        + `etwa gleich vielen Kreisen. Einwohner: BKG VG250-EW (Stand 31.12.).</span>`;
      div.querySelector("[data-tabelle]").addEventListener("click", () => wechsle("tabelle"));
      div.querySelector("[data-kennzahl]").addEventListener("change", ev => setzeKennzahl(ev.target.value));
      return div;
    };
  }
  function setzeKennzahl(k) {
    kennzahl = k;
    if (modus === "karte") zeichneKarte(); else zeichneTabelle();
    merkeZustand();
  }
  const SPALTEN = () => [["name", "Kreis"], ["einwohner", "Einwohner"], ["sportstaetten", "Sportstätten"],
    ["je_sportstaetten", `je ${zahl(D.je_einwohner)}`], ["sportanlagen", "Sportanlagen"],
    ["je_sportanlagen", `je ${zahl(D.je_einwohner)}`],
    ...(kennzahl === "sportstaetten" || kennzahl === "sportanlagen" ? []
      : [["gruppe", titelVon(kennzahl)], ["je_gruppe", `je ${zahl(D.je_einwohner)}`]])];
  function feld(z, k) {
    if (k === "je_sportstaetten") return wert(z, "sportstaetten");
    if (k === "je_sportanlagen") return wert(z, "sportanlagen");
    if (k === "gruppe") return anzahl(z, kennzahl);
    if (k === "je_gruppe") return wert(z, kennzahl);
    return z[k];
  }
  function zeichneTabelle() {
    const sp = SPALTEN(), pfeil = k => (sort.k === k ? (sort.ab ? " ▼" : " ▲") : "");
    let l = D.kreise.slice();
    if (sort.k) {
      l.sort((a, b) => {
        const x = feld(a, sort.k), y = feld(b, sort.k);
        const v = typeof x === "number" || typeof y === "number" ? (x ?? -1) - (y ?? -1) : String(x).localeCompare(String(y), "de");
        return v * (sort.ab ? -1 : 1);
      });
    }
    const zelle = (z, k) => {
      const w = feld(z, k);
      return k === "name" ? `<td>${esc(w)} <span class="q">${esc(z.bez || "")}</span></td>`
        : `<td class="zahl">${k.startsWith("je_") ? dezimal(w, 2) : zahl(w ?? 0)}</td>`;
    };
    const landZeile = { name: "Land gesamt", bez: "", einwohner: D.land.einwohner, sportstaetten: D.land.sportstaetten,
      sportanlagen: D.land.sportanlagen, gruppen: { [kennzahl]: D.kreise.reduce((s, z) => s + (z.gruppen[kennzahl] || 0), 0) },
      je: D.land.je };
    seite.innerHTML = `<div class="inhalt liste-inhalt"><h2>Versorgung je Kreis</h2>`
      + `<p class="unter">Sportstätten und Sportanlagen des Atlas je ${zahl(D.je_einwohner)} Einwohner – Ist-Werte, so vollständig `
      + `wie der Bestand. Einwohner: BKG VG250-EW (Stand 31.12.)${D.ohne_kreis ? `; ${zahl(D.ohne_kreis)} Sportstätten ohne Kreis` : ""}.</p>`
      + `<div class="reiter"><button type="button" data-versorgung-modus>Auf der Karte zeigen</button></div>`
      + `<div class="reiter filter-zeile">${auswahlHtml()}<button type="button" data-csv>CSV herunterladen</button></div>`
      + `<table class="tabelle liste versorgung"><thead><tr>` + sp.map(([k, t]) => `<th data-sort="${k}">${esc(t)}${pfeil(k)}</th>`).join("")
      + `</tr></thead><tbody>` + l.map(z => `<tr>${sp.map(([k]) => zelle(z, k)).join("")}</tr>`).join("")
      + `</tbody><tfoot><tr>${sp.map(([k]) => zelle(landZeile, k)).join("")}</tr></tfoot></table></div>`;
    merkeZustand();
  }
  function csv() {
    const kopf = ["ars", "kreis", "einwohner", "sportstaetten", "sportanlagen", ...D.gruppen.map(([g]) => g)];
    const zeilen = D.kreise.map(z => [z.s, z.name, z.einwohner, z.sportstaetten, z.sportanlagen, ...D.gruppen.map(([g]) => z.gruppen[g] || 0)]);
    const text = [kopf, ...zeilen].map(r => r.map(v => (/[;"\n]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : v)).join(";")).join("\r\n");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob(["﻿" + text], { type: "text/csv;charset=utf-8" }));
    a.download = "versorgung_kreise.csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  function zeigeKarte() {
    if (!legende) baueLegende();
    legende.addTo(karte);
    zeichneKarte();
    if (ebene && !GEBIET && ebene.getLayers().length) karte.fitBounds(ebene.getBounds(), { padding: [20, 20] });
  }
  function verbergeKarte() { if (ebene) karte.removeLayer(ebene); if (legende) legende.remove(); }
  function wechsle(neu) {
    if (neu === modus) return;
    if (sichtbarJetzt) { if (modus === "tabelle") seite.hidden = true; else verbergeKarte(); }
    modus = neu;
    if (sichtbarJetzt) { if (modus === "tabelle") { seite.hidden = false; zeichneTabelle(); } else zeigeKarte(); }
    merkeZustand();
  }
  return {
    starte,
    zeigen() { sichtbarJetzt = true; if (modus === "tabelle") { seite.hidden = false; zeichneTabelle(); } else zeigeKarte(); },
    verbergen() { sichtbarJetzt = false; if (modus === "tabelle") seite.hidden = true; else verbergeKarte(); },
    aktualisiere: () => {},
    gebietGeaendert: () => { if (sichtbarJetzt && modus === "karte") zeichneKarte(); },
    suchindex: () => [],
    zustand: () => [kennzahl !== "sportstaetten" ? `kennzahl=${encodeURIComponent(kennzahl)}` : "",
      modus === "tabelle" ? "modus=tabelle" : "", modus === "tabelle" && sort.k ? `sort=${sort.k}` : "",
      modus === "tabelle" && sort.k && sort.ab ? "ab=1" : ""].filter(Boolean).join("&"),
  };
}
