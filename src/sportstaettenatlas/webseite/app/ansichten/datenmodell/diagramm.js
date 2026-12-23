// Datenmodell → Diagramm: Klassendiagramm als SVG, gezeichnet aus denselben Daten. Durchgezogen:
// eine Klasse enthält die andere; gestrichelt: sie nennt sie über ID oder Namen. Lange Klassen
// zeigen erst die wichtigsten Felder (die ersten und alle mit einer Linie). Unter der Maus heben
// sich Linien mit ihren beiden Enden hervor. Darunter als Baum die
// Sportanlage nach Typ: allgemeine Merkmale, Oberbegriffe, Typen mit ihren eigenen Merkmalen.
import { esc } from "../../lib/text.js";
import { link, merkmale } from "./tabellen.js";

// Spalten von links nach rechts; Klassen, die hier fehlen, kommen in die dritte
const SPALTEN = [["Organisation", "Stuetzpunkt"], ["Sportkomplex", "Sportstaette"],
  ["Adresse", "Lage", "Energietraeger", "Verbrauch", "Sanierung", "Foerderung"], ["Sportanlage"]];
const BREITE = 255, LUECKE = 90, ZEILE = 19, KOPF = 30, ABSTAND = 34, RAND = 16, ZUERST = 8;

// Baum: Sportanlage → Oberbegriff → Typen; Typen mit denselben Merkmalen stehen zusammen
function baumHtml(d) {
  const m = merkmale(d);
  const marken = namen => namen.map(n => link(`dm-feld-Sportanlage-${n}`, m.titel[n])).join("");
  const ast = g => {
    const gruppen = new Map();
    for (const t of d.typen.filter(x => x.oberbegriff === g.schluessel)) {
      const k = JSON.stringify(t.felder);
      gruppen.set(k, [...(gruppen.get(k) || []), t]);
    }
    return `<li><h4>${esc(g.titel)}</h4><ul>` + [...gruppen.values()].map(typen => {
      const f = typen[0].felder;
      return `<li class="dm-blatt"><div>${typen.map(t => link(`typ-${t.schluessel}`, t.titel)).join(", ")}</div>`
        + `<div class="dm-marken">${!f ? `<span class="klein">noch nicht festgelegt, alle möglich</span>`
          : f.length ? marken(f) : `<span class="klein">nur die allgemeinen</span>`}</div></li>`;
    }).join("") + `</ul></li>`;
  };
  return `<h3>Sportanlage nach Typ</h3><p class="dm-text">Jede Sportanlage hat die allgemeinen Merkmale, `
    + `je nach Typ kommen weitere dazu.</p><div class="dm-baum"><div class="dm-wurzel"><h4>Sportanlage</h4>`
    + `<div class="dm-marken">${marken(m.allgemein)}</div></div><ul>${d.gruppen.map(ast).join("")}</ul></div>`;
}

export function diagramm(el, d) {
  const offen = new Set();
  const klassen = Object.fromEntries(d.klassen.map(k => [k.name, k]));
  const spalten = SPALTEN.map(s => s.filter(n => klassen[n]));
  for (const n of Object.keys(klassen)) if (!spalten.flat().includes(n) && d.beziehungen.some(b => b.von === n || b.zu === n)) spalten[2].push(n);
  const linien = d.beziehungen.filter(b => spalten.flat().includes(b.von) && spalten.flat().includes(b.zu));

  function zeichne() {
    const kasten = {};
    const hoehen = spalten.map((namen, s) => {
      let y = RAND;
      for (const n of namen) {
        const k = klassen[n], mitLinie = new Set(linien.filter(b => b.von === n).map(b => b.feld));
        const lang = k.felder.length > ZUERST + mitLinie.size + 2;
        const felder = !lang || offen.has(n) ? k.felder : k.felder.filter((f, i) => i < ZUERST || mitLinie.has(f.name));
        const h = KOPF + (felder.length + (lang ? 1 : 0)) * ZEILE + 8;
        kasten[n] = { s, x: RAND + s * (BREITE + LUECKE), y, h, felder, lang, titel: k.titel, zahl: k.felder.length };
        y += h + ABSTAND;
      }
      return y;
    });
    // die Sportanlagen so tief, dass die Linie der Sportstätte unter Spalte 3 hindurchpasst
    const unten = hoehen[2] + 10, a = kasten.Sportanlage;
    if (a && a.y + a.h < unten + 40) a.y = unten + 40 - a.h;
    const breite = RAND * 2 + spalten.length * BREITE + (spalten.length - 1) * LUECKE;
    const hoehe = Math.max(...Object.values(kasten).map(k => k.y + k.h), unten) + RAND;
    const anzahl = b => (b.viele ? "0..n" : b.pflicht ? "1" : "0..1");
    // breite, unsichtbare Linie zum Treffen mit der Maus, darauf die sichtbare
    const gruppe = (b, klasse, weg, text) => `<g class="dm-bez" data-bez="${linien.indexOf(b)}">`
      + `<title>${esc(`${klassen[b.von].titel} → ${klassen[b.zu].titel} (${b.feld}, ${anzahl(b)})`)}</title>`
      + `<path class="dm-treffer" d="${weg}"/><path class="${klasse}" d="${weg}" marker-end="url(#dm-spitze)"/>${text}</g>`;
    const linie = b => {
      const v = kasten[b.von], z = kasten[b.zu];
      const y1 = v.y + KOPF + (v.felder.findIndex(f => f.name === b.feld) + 0.5) * ZEILE + 2;
      const klasse = `dm-linie${b.verweis ? " verweis" : ""}`;
      const text = (x, y, anker) => `<text class="dm-anzahl" x="${x}" y="${y - 5}" text-anchor="${anker}">${anzahl(b)}</text>`;
      if (v.s === z.s) {  // dieselbe Spalte: außen herum
        const x = v.x + BREITE, y2 = b.von === b.zu ? y1 - 2 * ZEILE : z.y + (z.y < v.y ? z.h - 12 : KOPF / 2);
        return gruppe(b, klasse, `M${x},${y1} C${x + 45},${y1} ${x + 45},${y2} ${x + 2},${y2}`, text(x + 12, y2, "start"));
      }
      const rechts = z.s > v.s, x1 = rechts ? v.x + BREITE : v.x, x2 = rechts ? z.x - 2 : z.x + BREITE + 2;
      const r = rechts ? 1 : -1, anker = rechts ? "end" : "start";
      if (Math.abs(z.s - v.s) > 1) {  // über eine Spalte hinweg: darunter hindurch
        const xa = kasten[spalten[v.s + r][0]].x + (rechts ? 0 : BREITE), xb = xa + r * BREITE;
        const y2 = Math.min(Math.max(unten, z.y + KOPF), z.y + z.h - 12);
        return gruppe(b, klasse, `M${x1},${y1} C${x1 + r * 60},${y1} ${xa - r * 60},${unten} ${xa},${unten} L${xb},${unten} `
          + `C${xb + r * 40},${unten} ${x2 - r * 40},${y2} ${x2},${y2}`, text(x2 - r * 10, y2, anker));
      }
      // mehrere Linien auf dieselbe Klasse: untereinander ankommen
      const gleiche = linien.filter(l => l.zu === b.zu && kasten[l.von].s === v.s), i = gleiche.indexOf(b);
      const y2 = Math.min(z.y + KOPF / 2 + i * 20, z.y + z.h - 8);
      return gruppe(b, klasse, `M${x1},${y1} C${x1 + r * 55},${y1} ${x2 - r * 55},${y2} ${x2},${y2}`, text(x2 - r * 10, y2, anker));
    };
    const kaestchen = n => {
      const k = kasten[n], innen = k.y + KOPF;
      const typ = f => (f.ziel && klassen[f.ziel] ? "" : f.typ.replace("Liste von Text", "Texte").replace("Anzahl je Wert", "Anzahl je …"));
      return `<g class="dm-klasse" data-klasse="${esc(n)}"><rect x="${k.x}" y="${k.y}" width="${BREITE}" height="${k.h}" rx="8"/>`
        + `<path class="kopf" data-kopf d="M${k.x},${innen - 4} v${-(KOPF - 12)} a8,8 0 0 1 8,-8 h${BREITE - 16} a8,8 0 0 1 8,8 v${KOPF - 12} z"/>`
        + `<text class="titel" data-kopf x="${k.x + 12}" y="${k.y + 18}">${esc(k.titel)}</text>`
        + k.felder.map((f, i) => `<text data-feld="${esc(f.name)}" x="${k.x + 12}" y="${innen + i * ZEILE + 15}"${f.pflicht ? ' class="pflicht"' : f.nur_typen ? ' class="je-typ"' : ""}>${esc(f.name)}`
          + `<title>${esc([f.titel, f.beschreibung].filter(Boolean).join(" – "))}</title></text>`
          + `<text class="typ" x="${k.x + BREITE - 12}" y="${innen + i * ZEILE + 15}" text-anchor="end">${esc(typ(f))}</text>`).join("")
        + (k.lang ? `<text class="mehr" role="button" tabindex="0" data-mehr="${esc(n)}" x="${k.x + 12}" y="${innen + k.felder.length * ZEILE + 15}">`
          + `${offen.has(n) ? "weniger anzeigen" : `+ ${k.zahl - k.felder.length} weitere anzeigen`}</text>` : "") + `</g>`;
    };
    el.querySelector(".dm-diagramm").innerHTML = `<svg viewBox="0 0 ${breite} ${hoehe}" width="${breite}" height="${hoehe}" role="group" aria-label="Klassendiagramm">`
      + `<defs>${["dm-spitze", "dm-spitze-an"].map(id => `<marker id="${id}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="10" markerHeight="10" `
        + `orient="auto" markerUnits="userSpaceOnUse"><path d="M0,0 L10,5 L0,10 z"/></marker>`).join("")}</defs>`
      + linien.map(linie).join("") + spalten.flat().map(kaestchen).join("") + `</svg>`;
  }
  // Hervorheben: Linie (oder ihr Feld) → diese Linie; Kopf einer Klasse → alle ihre Linien
  function hebeHervor(ziel) {
    const svg = el.querySelector(".dm-diagramm svg");
    const bez = ziel && ziel.closest("[data-bez]"), klasse = ziel && ziel.closest("[data-klasse]");
    const an = linien.filter((b, i) => (bez ? i === Number(bez.dataset.bez) : klasse && ("kopf" in ziel.dataset
      ? b.von === klasse.dataset.klasse || b.zu === klasse.dataset.klasse
      : b.von === klasse.dataset.klasse && b.feld === ziel.dataset.feld)));
    svg.classList.toggle("hebt", an.length > 0);
    svg.querySelectorAll("[data-bez]").forEach(g => {
      const ja = an.includes(linien[g.dataset.bez]);
      g.classList.toggle("an", ja);
      g.querySelector(".dm-linie").setAttribute("marker-end", `url(#dm-spitze${ja ? "-an" : ""})`);
    });
    svg.querySelectorAll("[data-klasse]").forEach(g => {
      const n = g.dataset.klasse;
      g.classList.toggle("an", an.some(b => b.von === n || b.zu === n));
      g.querySelectorAll("[data-feld]").forEach(t => t.classList.toggle("an", an.some(b => b.von === n && b.feld === t.dataset.feld)));
    });
  }
  el.classList.add("breit");
  el.innerHTML = `<h2>Diagramm</h2><p class="dm-text">Durchgezogene Linie: Die Klasse enthält die andere. Gestrichelt: Sie nennt sie über ihre ID `
    + `oder ihren Namen. <b>Fett</b>: Pflicht. <i>Kursiv</i>: nur bei bestimmten Anlagentypen, siehe unten. Die Zahl am Pfeil sagt, wie viele es sein können. `
    + `Fahre mit der Maus über einen Pfeil, um zu sehen, was er verbindet, oder über den Namen einer Klasse für alle ihre Pfeile.</p>`
    + `<div class="dm-diagramm"></div>${baumHtml(d)}`;
  zeichne();
  const umschalten = ev => {
    const m = ev.target.closest("[data-mehr]");
    if (!m || (ev.type === "keydown" && ev.key !== "Enter" && ev.key !== " ")) return;
    ev.preventDefault();
    const n = m.dataset.mehr;
    if (offen.has(n)) offen.delete(n); else offen.add(n);
    zeichne();
    if (ev.type === "keydown") el.querySelector(`[data-mehr="${n}"]`).focus();
  };
  const bild = el.querySelector(".dm-diagramm");
  bild.addEventListener("pointerover", ev => hebeHervor(ev.target));
  bild.addEventListener("pointerleave", () => hebeHervor(null));
  el.addEventListener("click", umschalten);
  el.addEventListener("click", ev => {  // Typ → Begriffe, Merkmal → Attribute (datenmodell.js)
    const b = ev.target.closest("[data-ziel]");
    if (!b) return;
    ev.preventDefault();
    b.dispatchEvent(new CustomEvent("dm-ziel", { bubbles: true, detail: b.dataset.ziel }));
  });
  el.addEventListener("keydown", umschalten);
}
