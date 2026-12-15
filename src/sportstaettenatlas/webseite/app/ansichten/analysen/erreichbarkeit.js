// Analyse „Erreichbarkeit“: wie weit es für die Einwohner bis zur nächsten Sportstätte einer Art
// ist – Luftlinie, mit den Einwohnern im 100-m-Gitter des Zensus 2022 gewichtet (Code:
// src/sportstaettenatlas/analysen/erreichbarkeit.py, Datei docs/daten/analysen/erreichbarkeit/
// erreichbarkeit.json). Auf der Karte die Gebiete der gewählten Ebene in fünf Stufen nach dem
// mittleren Abstand (dunkel: kürzer – wie überall dunkel = besser), als Tabelle Mittel, Median
// und Anteile innerhalb der Schwellen, sortierbar,
// mit CSV. Liefert ein Objekt wie eine Ansicht (siehe bereich.js).
import { EBENE_TEXT, GEBIET, NACH_S, gebietTitel, ladeUmrisse } from "../../karte/gebiete.js";
import { karte, panelDiv } from "../../karte/karte.js";
import { ladeCsv } from "../../lib/csv.js";
import { OHNE, farbe, grenzen as quintile, stufe } from "../../lib/stufen.js";
import { esc, zahl } from "../../lib/text.js";
import { fertig, holeJson, zeigeLaden } from "../../seite.js";
import { umschalter, unterseite } from "../karte_liste.js";
import { merkeZustand } from "../umschalten.js";

const EBENEN = [["kreis", "Kreise"], ["vg", "Verbandsgemeinden"], ["gemeinde", "Gemeinden"]];
const km = m => (m == null ? "–" : (m / 1000).toLocaleString("de-DE", { minimumFractionDigits: 1, maximumFractionDigits: 1 }));
const prozent = p => (p == null ? "–" : `${p.toLocaleString("de-DE", { maximumFractionDigits: 1 })} %`);
const kmText = s => s.toLocaleString("de-DE");

export function analyseErreichbarkeit(start = new URLSearchParams()) {
  const unter = unterseite("analysen", "erreichbarkeit"), seite = unter.el;
  let D = null, ebeneKarte = null, legende = null;
  let art = start.get("art") || "sporthalle", ebene = start.get("ebene") || "kreis";
  const sort = { k: start.get("sort") || "", ab: start.get("ab") === "1" };

  const artInfo = () => D.arten.find(([k]) => k === art);
  const werte = z => (z.w || {})[art] || null;  // [Mittel, Median, Anteil je Schwelle]
  const name = z => { const e = NACH_S[z.s]; return e ? gebietTitel(e) : z.s; };
  const imGebiet = z => !GEBIET || z.s.startsWith(GEBIET.s) || GEBIET.s.startsWith(z.s);
  const zeilen = () => D[ebene].filter(imGebiet);

  async function starte() {
    zeigeLaden("Erreichbarkeit wird geladen …");
    D = await holeJson("analysen/erreichbarkeit/erreichbarkeit.json");
    fertig();
    if (!D) throw new Error("Erreichbarkeit fehlt (analysen/erreichbarkeit/erreichbarkeit.json)");
    if (!D.arten.some(([k]) => k === art)) art = D.arten[0][0];
    if (!EBENEN.some(([k]) => k === ebene)) ebene = "kreis";
    seite.addEventListener("click", ev => {
      const th = ev.target.closest("th[data-sort]");
      if (th) { sort.ab = sort.k === th.dataset.sort ? !sort.ab : false; sort.k = th.dataset.sort; zeichneTabelle(); return; }
      if (ev.target.closest("[data-erreichbarkeit-modus]")) modus.wechsle("karte");
      if (ev.target.closest("[data-csv]")) csv();
    });
    seite.addEventListener("change", aenderung);
  }
  function aenderung(ev) {
    if (ev.target.dataset.art !== undefined) art = ev.target.value;
    else if (ev.target.dataset.ebene !== undefined) ebene = ev.target.value;
    else return;
    if (modus.modus() === "karte") zeichneKarte(); else zeichneTabelle();
    merkeZustand();
  }
  function auswahlHtml() {
    return `<label class="kennzahl-wahl"><span>Abstand zu</span><select data-art>`
      + D.arten.map(([k, t]) => `<option value="${esc(k)}"${k === art ? " selected" : ""}>${esc(t)}</option>`).join("")
      + `</select></label><label class="kennzahl-wahl"><span>Gebiete</span><select data-ebene>`
      + EBENEN.map(([k, t]) => `<option value="${k}"${k === ebene ? " selected" : ""}>${t}</option>`).join("")
      + `</select></label>`;
  }
  function landText() {
    const w = werte(D.land), [, , s] = artInfo();
    if (!w) return "Keine Sportstätte dieser Art im Atlas.";
    return `Land gesamt: im Mittel ${km(w[0])} km Luftlinie, ${prozent(w[3])} der Einwohner bis ${kmText(s[1])} km`;
  }
  function tooltip(z) {
    const w = werte(z), [, , s] = artInfo();
    return `<div class="tip"><h3>${esc(name(z))}</h3><table class="meta">`
      + `<tr><td>Einwohner (Zensus)</td><td>${zahl(z.ew)}</td></tr>`
      + `<tr><td>Abstand im Mittel</td><td><b>${km(w && w[0])} km</b></td></tr>`
      + `<tr><td>Median</td><td>${km(w && w[1])} km</td></tr>`
      + s.map((x, i) => `<tr><td>bis ${kmText(x)} km</td><td>${prozent(w && w[2 + i])}</td></tr>`).join("")
      + `</table></div>`;
  }
  async function zeichneKarte() {
    const umrisse = await ladeUmrisse(ebene);
    if (ebeneKarte) karte.removeLayer(ebeneKarte);
    const nach = new Map(D[ebene].map(z => [z.s, z]));
    const mittel = z => { const w = z && werte(z); return w ? w[0] : null; };
    const g = quintile(D[ebene].map(mittel));
    ebeneKarte = L.geoJSON(umrisse || { type: "FeatureCollection", features: [] }, {
      filter: f => nach.has(f.properties.s),
      style: f => {
        const i = stufe(mittel(nach.get(f.properties.s)), g);
        const gewaehlt = GEBIET && (GEBIET.s.startsWith(f.properties.s) || f.properties.s.startsWith(GEBIET.s));
        return { color: gewaehlt ? "#871D33" : "#fff", weight: gewaehlt ? 2 : 0.6, fillColor: farbe(i, g.length + 1, true), fillOpacity: 0.85 };
      },
      onEachFeature: (f, l) => l.bindTooltip(() => tooltip(nach.get(f.properties.s)), { sticky: true }),
    }).addTo(karte);
    zeichneLegende(g);
  }
  function zeichneLegende(g) {
    const div = legende && legende.getContainer && legende.getContainer();
    if (!div) return;
    const n = g.length + 1;
    const bis = i => (n === 1 ? "alle Gebiete" : i === 0 ? `unter ${km(g[0])} km` : i === g.length ? `ab ${km(g[i - 1])} km`
      : `${km(g[i - 1])} bis unter ${km(g[i])} km`);
    div.querySelector(".auswahl").innerHTML = auswahlHtml();
    div.querySelector(".stufen").innerHTML = `<div class="hinweis">Abstand im Mittel</div>`
      + Array.from({ length: n }, (_, i) => `<div class="stufe"><span class="swatch" style="background:${farbe(i, n, true)}"></span>${bis(i)}</div>`).join("")
      + (D[ebene].some(z => !werte(z)) ? `<div class="stufe"><span class="swatch" style="background:${OHNE}"></span>ohne Wert</div>` : "");
    div.querySelector(".landwert").textContent = landText();
  }
  function baueLegende() {
    legende = L.control({ position: "topright" });
    legende.onAdd = () => {
      const div = panelDiv("filter");
      div.innerHTML = `<h1>Erreichbarkeit</h1>`
        + `<button type="button" class="knopf2" data-tabelle>Als Tabelle zeigen</button><div class="auswahl"></div>`
        + `<div class="stufen"></div><div class="landwert hinweis"></div>`
        + `<hr><span style="color:#666">Luftlinie vom Wohnort (100-m-Gitter, Zensus 2022) zur nächsten Sportstätte `
        + `dieser Art im Atlas, gewichtet mit den Einwohnern; so vollständig wie der Bestand. Fünf Stufen mit je etwa `
        + `gleich vielen Gebieten; dunkel: kürzerer Weg.</span>`;
      div.querySelector("[data-tabelle]").addEventListener("click", () => modus.wechsle("tabelle"));
      div.addEventListener("change", aenderung);
      return div;
    };
  }
  const SPALTEN = () => [["name", EBENE_TEXT[ebene]], ["ew", "Einwohner"], ["mittel", "Ø Abstand (km)"],
    ["median", "Median (km)"], ...artInfo()[2].map((s, i) => [`a${i}`, `bis ${kmText(s)} km`])];
  function feld(z, k) {
    const w = werte(z);
    if (k === "name") return name(z);
    if (k === "ew") return z.ew;
    if (!w) return null;
    return k === "mittel" ? w[0] : k === "median" ? w[1] : w[2 + Number(k.slice(1))];
  }
  function zelle(z, k) {
    const w = feld(z, k);
    if (k === "name") return `<td>${esc(w)}</td>`;
    if (k === "ew") return `<td class="zahl">${zahl(w ?? 0)}</td>`;
    return `<td class="zahl">${k.startsWith("a") ? prozent(w) : km(w)}</td>`;
  }
  function zeichneTabelle() {
    const sp = SPALTEN(), pfeil = k => (sort.k === k ? (sort.ab ? " ▼" : " ▲") : "");
    const l = zeilen();
    if (sort.k) {
      l.sort((a, b) => {
        const x = feld(a, sort.k), y = feld(b, sort.k);
        const v = sort.k === "name" ? String(x).localeCompare(String(y), "de") : (x ?? -1) - (y ?? -1);
        return v * (sort.ab ? -1 : 1);
      });
    }
    const [, titel] = artInfo();
    seite.innerHTML = `<div class="inhalt liste-inhalt"><h2>Erreichbarkeit – ${esc(titel)}</h2>`
      + `<p class="unter">Luftlinie vom Wohnort zur nächsten Sportstätte dieser Art im Atlas (${zahl(D.anzahl[art] || 0)} `
      + `gezählt), gewichtet mit den Einwohnern im 100-m-Gitter des Zensus 2022 – so vollständig wie der Bestand.</p>`
      + `<div class="reiter"><button type="button" data-erreichbarkeit-modus>Auf der Karte zeigen</button></div>`
      + `<div class="reiter filter-zeile">${auswahlHtml()}<button type="button" data-csv>CSV herunterladen</button></div>`
      + `<table class="tabelle liste erreichbarkeit"><thead><tr>` + sp.map(([k, t]) => `<th data-sort="${k}">${esc(t)}${pfeil(k)}</th>`).join("")
      + `</tr></thead><tbody>` + l.map(z => `<tr>${sp.map(([k]) => zelle(z, k)).join("")}</tr>`).join("")
      + `</tbody><tfoot><tr>${sp.map(([k]) => (k === "name" ? "<td>Land gesamt</td>" : zelle(D.land, k))).join("")}</tr></tfoot></table></div>`;
    merkeZustand();
  }
  function csv() {
    const s = artInfo()[2];
    ladeCsv(`erreichbarkeit_${art}_${ebene}.csv`, [["schluessel", "gebiet", "einwohner", "mittel_m", "median_m", ...s.map(x => `anteil_bis_${x}km`)],
      ...zeilen().map(z => { const w = werte(z) || []; return [z.s, name(z), z.ew, ...[0, 1, ...s.map((_, i) => 2 + i)].map(i => w[i] ?? "")]; })]);
  }
  function zeigeKarte() {
    if (!legende) baueLegende();
    legende.addTo(karte);
    zeichneKarte();
  }
  function verbergeKarte() { if (ebeneKarte) karte.removeLayer(ebeneKarte); if (legende) legende.remove(); }
  const modus = umschalter({ start, seite: "tabelle", karte: { zeigen: zeigeKarte, verbergen: verbergeKarte },
    liste: { zeigen: () => { unter.zeigen(); zeichneTabelle(); }, verbergen: unter.verbergen } });
  return {
    starte,
    zeigen: modus.zeigen,
    verbergen: modus.verbergen,
    aktualisiere: () => {},
    gebietGeaendert: () => { if (!modus.sichtbar()) return; if (modus.modus() === "karte") zeichneKarte(); else zeichneTabelle(); },
    suchindex: () => [],
    zustand: () => [art !== "sporthalle" ? `art=${encodeURIComponent(art)}` : "", ebene !== "kreis" ? `ebene=${ebene}` : "",
      modus.zustand([sort.k ? `sort=${sort.k}` : "", sort.k && sort.ab ? "ab=1" : ""].filter(Boolean).join("&"))]
      .filter(Boolean).join("&"),
  };
}
