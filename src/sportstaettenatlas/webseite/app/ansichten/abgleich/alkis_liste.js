// ALKIS-Abgleich als Liste (Umschalter in alkis.js): je Gruppe die Einträge des gewählten
// Gebiets – bestätigt (ALKIS-Sportstätte mit Eintrag im Atlas), bestätigt – aber nicht aktuell
// (der Eintrag im Atlas ist stillgelegt, ALKIS führt die Fläche noch), Lage prüfen (Atlas-Eintrag,
// nächste ALKIS-Sportstätte 100–200 m entfernt), nicht in ALKIS, nur in ALKIS, Fehler in ALKIS
// (Befund aus daten/abgleich/alkis.csv: keine Sportstätte, gibt es nicht mehr), unklar (Befund
// „unklar“: geprüft, aber nicht eindeutig). Suche,
// Sortierung, CSV-Download (liste.js); „Karte“ springt zum Eintrag, dazu die Vorschläge.
import { gemeindeName } from "../../karte/gebiete.js";
import { esc, leer, suchtext, zahl } from "../../lib/text.js";
import { ANSICHTEN } from "../umschalten.js";
import { ATLAS as SCHEMA_ATLAS } from "../../daten/schema.js";
import { abgleichListe } from "./liste.js";
export const GRUPPEN = [
  ["bestaetigt", "Bestätigt", "ALKIS-Sportstätte mit Eintrag im Atlas"],
  ["nichtaktuell", "Bestätigt – aber nicht aktuell", "ALKIS-Sportstätte, die im Atlas stillgelegt ist – ALKIS führt sie noch"],
  ["lage", "Lage prüfen", "Eintrag im Atlas, nächste ALKIS-Sportstätte 100–200 m entfernt"],
  ["nicht", "Nicht in ALKIS", "Eintrag im Atlas ohne ALKIS-Sportstätte im Umkreis von 200 m"],
  ["nur", "Nur in ALKIS", "ALKIS-Sportstätte ohne Eintrag im Atlas – vielleicht neu"],
  ["fehler", "Fehler in ALKIS", "ALKIS-Sportstätte, die laut Befund keine (mehr) ist"],
  ["unklar", "Unklar", "geprüft, aber nicht eindeutig, ob es eine Sportstätte ist – lässt sich erneut melden"],
];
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
  const { zuordnung: ZUORDNUNG, offen: OFFEN } = SCHEMA_ATLAS().quellen.alkis;  // „gehört zu Sportstätte“, „unklar“
  const nachId = Object.fromEntries(STAETTEN.features.map(f => [f.properties.sportstaette_id, f.properties]));
  const out = [];
  for (const f of STAETTEN.features) {
    const p = f.properties, [lat, lon] = mitte(f);
    const nichtAktuell = p.verifikation_stufe === "bestätigt – aber nicht aktuell";
    const bestaetigt = p.verifikation_stufe === "bestätigt" || nichtAktuell;
    const unklar = p.befund === OFFEN;
    const fehler = !leer(p.befund) && p.befund !== ZUORDNUNG && !unklar, datum = p.befund_datum ? ` (${p.befund_datum})` : "";
    out.push({
      gruppe: fehler ? "fehler" : unklar ? "unklar" : nichtAktuell ? "nichtaktuell" : bestaetigt ? "bestaetigt" : "nur",
      name: (bestaetigt && p.alt_name) || p.name || p.typ || p.sportstaette_id,
      typ: p.kategorie || p.typ || p.typgruppe || "",
      hinweis: fehler ? `Befund: ${p.befund}${datum}` : unklar ? `unklar${datum}; ALKIS: ${p.typ || p.typgruppe || "Sportstätte"}`
        : p.befund === ZUORDNUNG ? `von Hand zugeordnet${datum}; ALKIS: ${p.typ || p.typgruppe || "Sportstätte"}`
        : nichtAktuell ? `im Atlas stillgelegt; ALKIS: ${p.typ || p.typgruppe || "Sportstätte"}`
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

// el: eigenes Element (liste.js: unterseite); zeilen aus alkisZeilen; zurKarte(zeile oder null)
export function alkisListe(el, zeilen, { zurKarte, start }) {
  return abgleichListe(el, zeilen, {
    titel: "ALKIS-Abgleich", gruppen: GRUPPEN, standard: "nur", start, zurKarte, datei: "alkis",
    spalten: [["name", "Name"], ["typ", "Typ"], ["gemeinde", "Gemeinde"], ["hinweis", "Hinweis"]],
    csv: [["gruppe", x => Object.fromEntries(GRUPPEN.map(([g, t]) => [g, t]))[x.gruppe]], ["name", x => x.name],
      ["typ", x => x.typ], ["gemeinde", x => x.gemeinde], ["hinweis", x => x.hinweis], ["lat", x => x.lat],
      ["lon", x => x.lon], ["alkis_id", x => x.alkis], ["atlas_id", x => x.atlas]],
    aktionen(x) {
      const v = ANSICHTEN.vorschlag;
      if (v && (x.gruppe === "nur" || x.gruppe === "unklar")) return [`<a href="#" data-vorschlag-alkis="${esc(x.alkis)}">als neue Sportstätte vorschlagen</a>`,
        `<a href="#" data-alkis-befund="${esc(x.alkis)}">Befund zu ALKIS melden</a>`];
      if (v && x.atlas && v.hat(x.atlas)) return [`<a href="#" data-bearbeiten="${esc(x.atlas)}">Angaben ändern</a>`];
      return [];
    },
  });
}
