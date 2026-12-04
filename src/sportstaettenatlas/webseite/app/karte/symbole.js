// Symbole für Sportstätten (nach Kategorie) und Sportanlagen (nach Gruppe, einzelne Typen
// eigens): eigene Strichzeichnungen auf einem Raster von 24 × 24 (SVG-Pfade). Dieselben Pfade
// zeichnen die Punkte der Karte auf das Canvas (symbolPunkt, ab einer Zoomstufe) und stehen als
// kleines Inline-SVG in Filter, Popups, Liste und Änderungsliste (symbol).
import { anlagenGruppe } from "../daten/anlagen.js";

const KREIS = (x, y, r) => `M${x + r} ${y}a${r} ${r} 0 1 1 ${-2 * r} 0a${r} ${r} 0 1 1 ${2 * r} 0`;
const WELLE = y => `M3 ${y}c1.5 -1.3 3 -1.3 4.5 0s3 1.3 4.5 0s3 -1.3 4.5 0s3 1.3 4.5 0`;
export const PFADE = {
  spielfeld: `M3 6h18v12H3z M12 6v12 ${KREIS(12, 12, 2.5)}`,
  tennis: `${KREIS(12, 12, 9)} M6 5.4c2.6 2.6 2.6 10.6 0 13.2 M18 5.4c-2.6 2.6 -2.6 10.6 0 13.2`,
  halle: "M3 10l9 -6l9 6 M5 9v11h14v-11 M10 20v-5h4v5",
  leichtathletik: "M8 5h8a7 7 0 0 1 0 14h-8a7 7 0 0 1 0 -14z M8 9h8a3 3 0 0 1 0 6h-8a3 3 0 0 1 0 -6z",
  bad: `${WELLE(8)} ${WELLE(13)} ${WELLE(18)}`,
  reiten: "M7 4v7a5 5 0 0 0 10 0v-7 M9.6 7.5v.5 M14.4 7.5v.5 M9.6 11v.5 M14.4 11v.5",
  schiessen: `${KREIS(12, 12, 9)} ${KREIS(12, 12, 4.5)} ${KREIS(12, 12, 0.6)}`,
  freizeit: "M12 3l6 8h-3.5l4.5 6h-14l4.5 -6h-3.5z M12 17v4",
  rad_motor: `${KREIS(6, 16, 3.5)} ${KREIS(18, 16, 3.5)} M6 16l3.5 -7h6l2.5 7 M9.5 9l2.5 7l3.5 -7 M8 6h3`,
  wasser: "M12 3v13 M12 4.5l6.5 11.5h-6.5 M12 7.5l-5 8.5h5 M3 19c2 1.3 4 1.3 6 0s4 -1.3 6 0s4 1.3 6 0",
  winter: "M12 3v18 M4.2 7.5l15.6 9 M4.2 16.5l15.6 -9 M9.8 4.8l2.2 2.2l2.2 -2.2 M9.8 19.2l2.2 -2.2l2.2 2.2",
  luft: "M12 3c1 0 1.6 1 1.6 2.5v4.3l7.4 4v2l-7.4 -2v4l2 1.5v1.5l-3.6 -1l-3.6 1v-1.5l2 -1.5v-4"
    + "l-7.4 2v-2l7.4 -4v-4.3c0 -1.5 .6 -2.5 1.6 -2.5z",
  neben: "M6 21v-16a2 2 0 0 1 2 -2h8a2 2 0 0 1 2 2v16 M3 21h18 M14.5 12.5v.5",
  weitere: `${KREIS(6, 12, 1.4)} ${KREIS(12, 12, 1.4)} ${KREIS(18, 12, 1.4)}`,
  fitness: "M4 9.5v5 M7 7v10 M17 7v10 M20 9.5v5 M7 12h10",
  golf: "M8 21v-18l9 4l-9 4 M5 21h6",
  klettern: "M3 20l6.5 -11l3.5 6l2.5 -4l5.5 9z",
  stern: "M12 3l2.7 5.6l6.1 .9l-4.4 4.3l1 6.1l-5.4 -2.9l-5.4 2.9l1 -6.1l-4.4 -4.3l6.1 -.9z",
};
const KATEGORIE = {
  "Sportplatz": "spielfeld", "Sporthalle": "halle", "Tennissportstätte": "tennis",
  "Öffentlicher Sport- und Bewegungsraum": "freizeit", "Reitsportstätte": "reiten",
  "Schwimmsportstätte": "bad", "Schießsportstätte": "schiessen", "Fitnessstudio": "fitness",
  "Golfsportstätte": "golf", "Roll- und Skatesportstätte": "freizeit",
  "Sportgelegenheiten in sonstigen Gebäuden": "halle", "Radsportstätte": "rad_motor",
  "Flugsportstätte": "luft", "Wintersportstätte": "winter", "Wassersportstätte": "wasser",
  "Klettersportstätte": "klettern", "Motorsportstätte": "rad_motor", "Eissportstätte": "winter",
  "Leistungsstützpunkt": "stern", "Segelsportstätte": "wasser",
};
// Typen, die ein eigenes Symbol statt das ihrer Gruppe bekommen
const TYP = {
  "Golfplatz": "golf", "Bahnengolf": "golf", "Klettersportanlage Outdoor": "klettern",
  "Klettersporthalle": "klettern", "Calisthenicsanlage": "fitness", "Gerätebereich": "fitness",
};
const gibt = n => (n in PFADE ? n : "weitere");
export const symbolFuerKategorie = k => gibt(KATEGORIE[k]);
export const symbolFuerTyp = t => gibt(TYP[t] || anlagenGruppe(t));
export const symbolFuerGruppe = g => gibt(g);

// Inline-SVG (Farbe: currentColor); titel für Bildschirmleser, sonst nur Schmuck
export function symbol(name, titel = "") {
  return `<svg class="sym" viewBox="0 0 24 24"${titel ? ` role="img" aria-label="${titel.replace(/"/g, "&quot;")}"`
    : ` aria-hidden="true"`}><path d="${PFADE[gibt(name)]}"/></svg>`;
}

// Punkt der Karte mit Symbol: ein L.CircleMarker (Canvas), der ab SYMBOL_AB Pixel Radius das
// Symbol weiß in den Kreis zeichnet. Klickfläche, Popups und Hervorheben bleiben wie beim Kreis.
export const SYMBOL_AB = 7;
const PFAD2D = new Map();
const pfad2d = n => PFAD2D.get(n) || PFAD2D.set(n, new Path2D(PFADE[n])).get(n);
const SymbolPunkt = L.CircleMarker.extend({
  _updatePath() {
    L.CircleMarker.prototype._updatePath.call(this);
    const ctx = this._renderer && this._renderer._ctx, r = this._radius;
    if (!ctx || r < SYMBOL_AB || this._empty()) return;
    const s = (r * 1.3) / 24, p = this._point;
    ctx.save();
    ctx.translate(p.x - 12 * s, p.y - 12 * s);
    ctx.scale(s, s);
    ctx.strokeStyle = "#fff";
    ctx.lineWidth = 2.3;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.stroke(pfad2d(gibt(this.options.symbol)));
    ctx.restore();
  },
});
export const symbolPunkt = (latlng, name, optionen = {}) => new SymbolPunkt(latlng, { ...optionen, symbol: name });
// Radius der Punkte je Zoomstufe: klein in der Übersicht, mit Symbol, wenn man nah ist
// (ab 14: 20 px Durchmesser, das Symbol etwa 13 px; ab 16: 28 px)
export const radiusFuerZoom = z => (z >= 16 ? 14 : z >= 15 ? 12 : z >= 14 ? 10 : z >= 12 ? 5 : 4);
