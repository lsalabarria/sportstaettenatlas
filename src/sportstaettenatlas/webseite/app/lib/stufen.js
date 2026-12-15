// Fünf Stufen einer Farbe für Karten der Analysen (Quintile über die Gebiete): Grenzen, Stufe
// eines Werts und ihre Farbe. Sequentiell, hell → dunkel (dataviz: blaue Rampe, Stufen
// 100/250/400/550/700); grau ohne Wert.
export const STUFEN = ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"];
export const OHNE = "#d9d8d4";
// Quintile der Werte (null zählt nicht); gleiche Grenzen fallen zusammen
export function grenzen(werte) {
  const w = werte.filter(x => x != null).sort((a, b) => a - b);
  if (!w.length) return [];
  const g = [1, 2, 3, 4].map(i => w[Math.min(w.length - 1, Math.floor(i * w.length / 5))]);
  return [...new Set(g)].filter(b => b > w[0]);
}
export const stufe = (x, g) => (x == null ? -1 : g.filter(b => x >= b).length);
// Farbe der Stufe i von n: über die ganze Rampe verteilt (bei einer Stufe die mittlere)
export const farbe = (i, n) => (i < 0 ? OHNE : STUFEN[n < 2 ? 2 : Math.round(i * (STUFEN.length - 1) / (n - 1))]);
