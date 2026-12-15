// Namen vergleichen, Abstände, Lage in Flächen, Pfade in Objekten (wie bestand/pruefung.py).
// norm_name, aehnlich, abstand_m und org_kern rechnen in bestand/pruefung.py (Python) genauso;
// tests/regeln_faelle.json prüft beide
import { leer } from "./text.js";

export function normName(s) {
  return String(s || "").toLowerCase().replace(/ä/g, "ae").replace(/ö/g, "oe")
    .replace(/ü/g, "ue").replace(/ß/g, "ss").replace(/[^a-z0-9]+/g, " ").trim();
}
function bigramme(s) {
  const t = ` ${normName(s)} `, out = new Map();
  for (let i = 0; i < t.length - 1; i++) {
    const b = t.slice(i, i + 2); out.set(b, (out.get(b) || 0) + 1);
  }
  return out;
}
// Ähnlichkeit zweier Namen (Dice-Koeffizient der Buchstabenpaare, 0 … 1)
export function aehnlich(a, b) {
  if (!normName(a) || !normName(b)) return 0;
  const x = bigramme(a), y = bigramme(b);
  let gemeinsam = 0, n = 0;
  for (const [k, v] of x) { n += v; gemeinsam += Math.min(v, y.get(k) || 0); }
  for (const v of y.values()) n += v;
  return n ? 2 * gemeinsam / n : 0;
}
export function abstand(lat1, lon1, lat2, lon2) {
  const r = Math.PI / 180, dlat = (lat2 - lat1) * r, dlon = (lon2 - lon1) * r;
  const h = Math.sin(dlat / 2) ** 2 + Math.cos(lat1 * r) * Math.cos(lat2 * r) * Math.sin(dlon / 2) ** 2;
  return 12742000 * Math.asin(Math.sqrt(h));
}
function imRing(x, y, ring) {
  let drin = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i], [xj, yj] = ring[j];
    if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) drin = !drin;
  }
  return drin;
}
export function punktIn(lon, lat, g) {
  const polys = g.type === "Polygon" ? [g.coordinates] : g.type === "MultiPolygon" ? g.coordinates : [];
  return polys.some(p => p.length && imRing(lon, lat, p[0]) && !p.slice(1).some(l => imRing(lon, lat, l)));
}
// --- Ort der Adresse ↔ Gemeinde an der Koordinate (wie ort_und_land in bestand/pruefung.py) ---
// „Koblenz, Stadt“, „Berg (Pfalz)“, „Stadt Daun“ → „koblenz“, „berg“, „daun“
export function ortKern(t) {
  return normName(String(t || "").replace(/\(.*?\)|,.*$/g, "")).split(" ")
    .filter(w => w && !["stadt", "gemeinde", "ortsgemeinde"].includes(w)).join(" ");
}
// Passt der Ort zur Gemeinde? Auch Ortsteile („Koblenz-Metternich“) und Gemeinden mit Zusatz
export function ortPasst(ort, gemeinde) {
  const o = ortKern(ort), g = ortKern(gemeinde);
  if (!o || !g) return true;
  const os = o.split(" "), gs = g.split(" ");
  return o === g || os[0] === gs[0] || os.includes(g) || gs.includes(o);
}
// Kürzester Abstand eines Punkts zur Grenze einer Fläche, in Metern (genähert, wie
// abstand_zum_rand_m)
export function abstandZumRand(lon, lat, g) {
  const polys = g.type === "Polygon" ? [g.coordinates] : g.type === "MultiPolygon" ? g.coordinates : [];
  const k = Math.cos(lat * Math.PI / 180);
  let best = Infinity;
  for (const p of polys) for (const ring of p) for (let i = 0; i + 1 < ring.length; i++) {
    const ax = ring[i][0] * k, ay = ring[i][1], bx = ring[i + 1][0] * k, by = ring[i + 1][1], px = lon * k;
    const dx = bx - ax, dy = by - ay;
    const t = Math.min(1, Math.max(0, ((px - ax) * dx + (lat - ay) * dy) / (dx * dx + dy * dy || 1)));
    best = Math.min(best, Math.hypot(px - ax - t * dx, lat - ay - t * dy));
  }
  return best * 111320;
}
const entfernung = m => m >= 1000 ? `${(m / 1000).toFixed(1).replace(".", ",")} km` : `${Math.round(m)} m`;
// Meldung der Prüfung „Ort“ (oder null): ort aus der Adresse, Punkt, gemeinden [{ name, geometry }]
export function ortMeldung(ort, lon, lat, gemeinden, toleranz) {
  if (!ort || lon == null || lat == null) return null;
  const hier = gemeinden.find(g => punktIn(lon, lat, g.geometry));
  if (!hier || !hier.name || ortPasst(ort, hier.name)) return null;
  const passend = gemeinden.filter(g => ortPasst(ort, g.name));
  if (!passend.length) return `adresse.ort: „${ort}“ ist keine Gemeinde, die Koordinate liegt in ${hier.name}`;
  const d = Math.min(...passend.map(g => abstandZumRand(lon, lat, g.geometry)));
  if (d <= toleranz) return null;
  return `adresse.ort: „${ort}“, die Koordinate liegt aber in ${hier.name}, ${entfernung(d)} außerhalb von `
    + String(ort).replace(/,.*$/, "").trim();
}
// Name, unter dem eine Kommune als Eigentümer/Betreiber erscheint: "Ortsgemeinde X", "Stadt Y"
export function zerlegeAdresse(text) {
  // "Musterstraße 12a, 56068 Koblenz" → Teile; sonst alles als Straße
  const m = /^\s*(.*?)(?:\s+(\d+\s?[a-zA-Z]?(?:\s?[-–]\s?\d+[a-zA-Z]?)?))?\s*,\s*(\d{5})\s+(.+?)\s*$/.exec(text || "");
  if (!m) return { strasse: text || "" };
  return { strasse: m[1] || "", hausnummer: m[2] || "", plz: m[3], ort: m[4] };
}

// Werte in verschachtelten Objekten über Pfade wie "adresse.plz"
export function hole(o, pfad) { return pfad.split(".").reduce((x, k) => (x == null ? undefined : x[k]), o); }
export function setze(o, pfad, w) {
  const teile = pfad.split(".");
  let x = o;
  for (const k of teile.slice(0, -1)) x = x[k] ??= {};
  x[teile[teile.length - 1]] = w;
}
// leere Werte weglassen (wie beim Speichern in daten/)
export function ohneLeere(o) {
  if (Array.isArray(o)) return o.map(ohneLeere).filter(v => !leer(v));
  if (o && typeof o === "object") {
    const r = {};
    for (const [k, v] of Object.entries(o)) {
      const w = ohneLeere(v);
      if (!leer(w) && !(w && typeof w === "object" && !Array.isArray(w) && !Object.keys(w).length)) r[k] = w;
    }
    return r;
  }
  return o;
}
export const listeAus = x => String(x || "").split(/[,;]/).map(t => t.trim()).filter(Boolean);
