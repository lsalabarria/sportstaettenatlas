// Die Karte: Hintergründe, Popups, Links zu Luftbild und Google Maps, Leiste für Suche und Filter.
import { esc, leer, zahl } from "../lib/text.js";

export const karte = L.map("karte", { preferCanvas: true, maxZoom: 19 });
// Eigene Position für Steuerelemente: die Leiste rechts neben der Karte (#leiste, index.html).
// Suche, Filter und Legenden kommen mit L.control({ position: "leiste" }) dorthin statt über
// die Karte; Leaflet hängt sie in der Reihenfolge des Hinzufügens an (Suche zuerst).
karte._controlCorners.leiste = document.getElementById("leiste");
// Die Leiste nimmt der Karte Platz weg (und ändert ihre Breite, wenn sie gefüllt oder geleert
// wird): Leaflet muss die neue Größe kennen, sonst passen Zoom und Mitte nicht
new ResizeObserver(() => karte.invalidateSize({ pan: false })).observe(document.getElementById("karte"));
// Auf Grenzen zoomen, ohne dass etwas unter den Knöpfen (oben links und rechts) oder der Zeile
// mit den Quellen (unten) liegt: der Rand wächst um deren Größe. rand: Abstand dazu in Pixeln
export function einpassen(grenzen, { rand = 20, ...optionen } = {}) {
  const ecke = n => karte._controlCorners[n];
  return karte.fitBounds(grenzen, {
    paddingTopLeft: [rand + ecke("topleft").offsetWidth, rand + ecke("topright").offsetHeight],
    paddingBottomRight: [rand, rand + ecke("bottomright").offsetHeight], ...optionen });
}
// Knopf oben rechts in der Karte: Leiste aus- und einblenden (der Browser merkt es sich)
const LEISTE_ZU = "sportstaettenatlas.leisteZu";
const leisteKnopf = L.control({ position: "topright" });
leisteKnopf.onAdd = () => {
  const b = L.DomUtil.create("button", "leiste-knopf");
  b.type = "button";
  b.setAttribute("aria-controls", "leiste");
  L.DomEvent.disableClickPropagation(b);
  const setze = zu => {
    document.getElementById("bereich").classList.toggle("leiste-zu", zu);
    b.setAttribute("aria-expanded", String(!zu));
    b.title = zu ? "Suche und Filter einblenden" : "Suche und Filter ausblenden";
    b.innerHTML = zu ? "‹ Suche und Filter" : "›";
  };
  let zu = false;
  try { zu = localStorage.getItem(LEISTE_ZU) === "1"; } catch { /* ohne Speicher: offen */ }
  setze(zu);
  b.addEventListener("click", () => {
    zu = !zu; setze(zu);
    try { localStorage.setItem(LEISTE_ZU, zu ? "1" : "0"); } catch { /* egal */ }
  });
  return b;
};
leisteKnopf.addTo(karte);
const DATEN_HINWEIS = QUELLE ? " | Daten: " + esc(QUELLE) : "";
// basemap.de (BKG) erlaubt den Abruf auch aus lokal geöffneten Dateien (file://);
// die OSM-Kacheln verlangen dagegen einen Referer und liefern dort 403.
export const BASEMAP = "https://sgx.geodatenzentrum.de/wmts_basemapde/tile/1.0.0/"
  + "{layer}/default/GLOBAL_WEBMERCATOR/{z}/{y}/{x}.png";
export const BKG = '&copy; <a href="https://basemap.de">basemap.de</a> / BKG '
  + new Date().getFullYear() + " (CC BY 4.0)";
// Standard: die farbige Karte, etwas zurückgenommen (Klasse „sanft“, stil.css), damit sich die
// Punkte abheben; die graue bleibt zur Auswahl
const hintergruende = {
  "basemap.de Farbe": L.tileLayer(BASEMAP, { layer: "de_basemapde_web_raster_farbe",
    maxNativeZoom: 18, maxZoom: 19, className: "sanft", attribution: BKG + DATEN_HINWEIS }),
  "basemap.de Grau": L.tileLayer(BASEMAP, { layer: "de_basemapde_web_raster_grau",
    maxNativeZoom: 18, maxZoom: 19, attribution: BKG + DATEN_HINWEIS }),
  "OpenStreetMap": L.tileLayer(
    "https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
      + DATEN_HINWEIS }),
};
hintergruende["basemap.de Farbe"].addTo(karte);
L.control.layers(hintergruende, null, { position: "topleft" }).addTo(karte);
karte.setView([49.95, 7.45], 8);

const POPUP = { maxWidth: 460, minWidth: 260, autoPanPadding: [30, 30] };
// Ein langes Fenster passt in die Karte (scrollt darin), statt oben abgeschnitten zu werden
karte.on("popupopen", ev => {
  const h = Math.max(200, karte.getSize().y - 90);
  if (ev.popup.options.maxHeight !== h) { ev.popup.options.maxHeight = h; ev.popup.update(); }
});
karte.on("popupopen popupclose", ev => karte.getContainer().classList.toggle("fenster-offen",
  ev.type === "popupopen"));
const KOPIERHINWEIS = `<div class="hinweis">Text markieren und kopieren möglich</div>`;
// vorschau: eigener, kürzerer Inhalt für das Darüberfahren (sonst derselbe wie im Fenster)
export function info(layer, html, vorschau = html) {
  // Darüberfahren: kurze Vorschau; Klicken: bleibt stehen, Text lässt sich markieren. Solange
  // ein Fenster offen ist, gibt es keine Vorschau (sie läge über dem Fenster, stil.css).
  // html darf eine Funktion sein (Inhalt erst beim Anzeigen erzeugen – spart Zeit beim Start).
  layer.bindTooltip(vorschau, { sticky: true, className: "vorschau" });
  layer.bindPopup(typeof html === "function" ? () => html() + KOPIERHINWEIS
    : html + KOPIERHINWEIS, POPUP);
  layer.on("popupopen", () => layer.closeTooltip && layer.closeTooltip());
  return layer;
}
// Punkt beim Darüberfahren größer, mit hellem Ring, und vor den anderen
const HERVOR = { radius: 7, weight: 2.5, color: "#fff" };
// (mindestens 2 px größer als jetzt; der Radius kann je Zoomstufe wechseln: options.basisRadius)
export function hervorheben(layer) {
  let normal = null;
  layer.on("mouseover", () => {
    normal = { radius: layer.getRadius(), weight: layer.options.weight, color: layer.options.color };
    layer.setStyle({ ...HERVOR, radius: Math.max(HERVOR.radius, normal.radius + 2) });
    layer.bringToFront();
  });
  layer.on("mouseout", () => {
    if (!normal) return;
    layer.setStyle({ ...normal, radius: layer.options.basisRadius || normal.radius });
    normal = null;
  });
  return layer;
}
// Amtliches Luftbild (DOP20, LVermGeo RLP, dl-de/by-2-0): festes Bild (1000 × 1000 Pixel) mit
// der Stelle in der Mitte, direkt vom WMS des Landes – nah etwa 200 × 200 m, als Umgebung
// etwa 1 × 1 km
const LUFTBILD_WMS = "https://geo4.service24.rlp.de/wms/rp_dop20.fcgi";
export function luftbildUrl(lat, lon, halbeSeiteM = 100) {
  const dLat = halbeSeiteM / 111320, dLon = dLat / Math.cos(lat * Math.PI / 180);
  const bbox = [lon - dLon, lat - dLat, lon + dLon, lat + dLat].map(x => x.toFixed(6)).join(",");
  return `${LUFTBILD_WMS}?SERVICE=WMS&VERSION=1.1.1&REQUEST=GetMap&LAYERS=rp_dop20&STYLES=`
    + `&SRS=EPSG:4326&BBOX=${bbox}&WIDTH=1000&HEIGHT=1000&FORMAT=image/jpeg`;
}
// Links zu Google Maps und zum Luftbild (nah und Umgebung) für eine Stelle
const LUFTBILD_TITEL = "Amtliches Luftbild (DOP20, © GeoBasis-DE / LVermGeoRP, dl-de/by-2-0), ";
export function kartenLinks(lat, lon) {
  const t = `${(+lat).toFixed(6)}, ${(+lon).toFixed(6)}`;
  return `<a href="https://www.google.com/maps?q=${encodeURIComponent(t)}" target="_blank" `
    + `rel="noopener">Google Maps</a> · <a href="${luftbildUrl(+lat, +lon)}" target="_blank" `
    + `rel="noopener" title="${LUFTBILD_TITEL}etwa 200 × 200 m, die Stelle in der Mitte">Luftbild</a> `
    + `(<a href="${luftbildUrl(+lat, +lon, 500)}" target="_blank" rel="noopener" `
    + `title="${LUFTBILD_TITEL}etwa 1 × 1 km, die Stelle in der Mitte">Umgebung</a>)`;
}
// Koordinaten im Format von Google Maps ("Breite, Länge"), zum Kopieren
export function koord(lat, lon) {
  if (leer(lat) || leer(lon)) return "";
  const t = `${(+lat).toFixed(6)}, ${(+lon).toFixed(6)}`;
  return `<tr><td>Koordinaten</td><td><span class="koord">${t}</span> `
    + `${kartenLinks(lat, lon)}</td></tr>`;
}
export function bboxVon(geom) {
  let w = 180, s = 90, o = -180, n = -90;
  const lauf = c => {
    if (typeof c[0] === "number") {
      w = Math.min(w, c[0]); o = Math.max(o, c[0]); s = Math.min(s, c[1]); n = Math.max(n, c[1]);
    } else c.forEach(lauf);
  };
  if (geom && geom.coordinates) lauf(geom.coordinates);
  return [w, s, o, n];
}
export function punktGrenzen(lat, lon) { return L.latLngBounds([[lat, lon], [lat, lon]]); }
export const svgRenderer = L.svg({ padding: 0.3 });

// Panel in der Leiste (Filter, Legende): Klicks und Scrollen gehen nicht an die Karte.
// Zahlen stehen in <span class="n" data-n="schlüssel"> und werden je Gebiet neu gesetzt.
export function panelDiv(klasse) {
  const div = L.DomUtil.create("div", "panel " + klasse);
  L.DomEvent.disableClickPropagation(div);
  L.DomEvent.disableScrollPropagation(div);
  return div;
}
export function nSpan(k) { return `<span class="n" data-n="${esc(k)}"></span>`; }
export function setzeZahlen(div, zaehler) {
  div.querySelectorAll("[data-n]").forEach(el => {
    const w = zaehler[el.dataset.n] || 0;
    el.textContent = zahl(w);
    el.closest("label").classList.toggle("null", !w);
  });
}
