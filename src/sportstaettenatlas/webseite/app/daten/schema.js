// Datenmodell (daten/schema.json, erzeugt aus src/sportstaettenatlas/modell/)
// Felder, Beschriftungen (title), Auswahllisten (enum), Regeln (minimum, pattern …) und
// Angaben für die Webseite (gruppe, widget, formular, uebersicht, einheit) stehen nur dort.
import { leer, zahl } from "../lib/text.js";
import { ANLAGEN_TYPEN } from "./anlagen.js";
import { komplexName } from "./sportkomplexe.js";

export let SCHEMA = { $defs: {} };
export function setzeSchema(schema) { SCHEMA = schema; }
// Zuordnungen und Regeln ohne eigenes Feld (modell.schema: "atlas"): Organisationstypen,
// ALKIS-Typgruppe → Kategorie, Muster für E-Mail-Adressen
export const ATLAS = () => SCHEMA.atlas || {};
// Name des Landes, für das die Seite gebaut ist (hilfen.land, in schema.json)
export const landName = () => (ATLAS().land || {}).name || "dem Land";
export const enthaeltEmail = x => !!ATLAS().email && new RegExp(ATLAS().email).test(JSON.stringify(x));
// Felder eines Modells: [[Name, Eigenschaft, Pflicht, Typ]] – Typ ohne „oder leer“, Verweise
// aufgelöst (z. B. adresse → Adresse mit ref: "Adresse")
export function modellFelder(modell) {
  const m = SCHEMA.$defs[modell] || { properties: {} };
  return Object.entries(m.properties).map(([k, p]) => [k, p, (m.required || []).includes(k), feldTyp(p)]);
}
function feldTyp(p) {
  const t = p.anyOf ? p.anyOf.find(x => x.type !== "null") || {} : p;
  const ref = (t.$ref || "").split("/").pop();
  return ref ? { ...SCHEMA.$defs[ref], ref } : t;
}
// Wert eines Feldes als Text (ohne HTML): Listen mit Komma, Zahlen mit Tausenderpunkt und
// Einheit (einheit, oder einheit_aus: aus einem anderen Feld des Datensatzes x), Anzahl je
// Wert als „3× Sand, 1× Rasen“
export function feldText(p, t, v, x = {}) {
  if (p.widget === "sportkomplex") return leer(v) ? "" : komplexName(v);
  if (leer(v) || (typeof v === "object" && !Array.isArray(v) && !Object.keys(v).length)) return "";
  if (Array.isArray(v)) {  // Liste von Werten oder von Objekten (Energieträger, Sanierungen …)
    if (!v.some(x => x && typeof x === "object")) return v.join(", ");
    return v.map(x => Object.values(x).filter(y => !leer(y)).join(" ")).join("; ");
  }
  if (typeof v === "object") return Object.entries(v).map(([k, n]) => `${zahl(n)}× ${k}`).join(", ");
  if ((t.type === "integer" || t.type === "number") && p.widget !== "jahr") {
    const einheit = p.einheit_aus ? x[p.einheit_aus] : p.einheit;
    return zahl(v) + (einheit ? " " + einheit : "");
  }
  return String(v);
}
// Ist ein Feld für diese Sportanlage gedacht? (Angabe fuer: Typen aus modell.MERKMALE). Bei
// einem Typ, den die Liste nicht kennt, gelten alle Felder.
export function passtFuer(p, typ) {
  return !p.fuer || !typ || !(typ in ANLAGEN_TYPEN) || p.fuer.includes(typ);
}
// Felder, deren Wert nur als Einheit eines anderen Feldes erscheint (Währung der Baukosten)
export function nurEinheit(modell) {
  return new Set(modellFelder(modell).map(([, p]) => p.einheit_aus).filter(Boolean));
}
// Grenzen und Muster der Prüfungen (modell.PRUEFUNG) und Meldungen (modell.MELDUNGEN)
export const PRUEFUNG = () => ATLAS().pruefung || {};
const meldung = (regel, werte) =>
  (ATLAS().meldungen || {})[regel].replace(/\{(\w+)\}/g, (_, k) => werte[k]);
// Regeln zwischen Feldern (braucht, nachkommastellen, teil_von) für ein Objekt nach dem Modell
// → [{ regel, feld, text }]. Dieselbe Rechnung wie modell.zwischen_feldern (Python);
// tests/regeln_faelle.json prüft beide. Im Text steht der Titel des Feldes, nicht sein Name.
export function regelFunde(modell, o, praefix = "") {
  const out = [], titel = k => (SCHEMA.$defs[modell].properties[k] || {}).title || k;
  for (const [k, p] of modellFelder(modell)) {
    const w = o[k];
    if (p.braucht && !leer(w) && leer(o[p.braucht])) {
      out.push({ regel: "braucht", feld: p.braucht,
        text: praefix + meldung("braucht", { feld: titel(p.braucht), wenn: p.title }) });
    }
    if (p.nachkommastellen && typeof w === "number"
        && (String(w).split(".")[1] || "").length < p.nachkommastellen) {
      out.push({ regel: "nachkommastellen", feld: k,
        text: praefix + meldung("nachkommastellen", { feld: p.title, n: p.nachkommastellen, wert: w }) });
    }
    if (p.teil_von && Array.isArray(w) && w.length) {
      const fehlt = w.filter(x => !(o[p.teil_von] || []).includes(x));
      if (fehlt.length) out.push({ regel: "teil_von", feld: k,
        text: praefix + meldung("teil_von", { feld: p.title, fehlt: fehlt.join(", "), unter: titel(p.teil_von) }) });
    }
  }
  return out;
}
export const regelnZwischen = (modell, o, praefix = "") => regelFunde(modell, o, praefix).map(f => f.text);
// Regeln eines Feldes aus dem Datenmodell (Pflicht, Zahl, Auswahlliste, Grenzen, Format,
// Länge) → Liste von Meldungen
export function regelFehler(f, w, label) {
  const { p, t, pflicht } = f;
  if (leer(w)) return pflicht ? [`${label}: bitte angeben`] : [];
  const out = [];
  if (t.type === "integer" || t.type === "number") {
    if (typeof w !== "number" || Number.isNaN(w) || (t.type === "integer" && !Number.isInteger(w))) {
      return [`${label}: als ${t.type === "integer" ? "ganze " : ""}Zahl`];
    }
  }
  const werte = Array.isArray(w) ? w : [w];
  for (const x of werte) {
    if (t.enum && !t.enum.includes(x) && !t.enum.includes(Number(x))) out.push(`${label}: bitte aus der Liste wählen`);
    if (t.minimum !== undefined && x < t.minimum) out.push(`${label}: mindestens ${t.minimum}`);
    if (t.maximum !== undefined && x > t.maximum) out.push(`${label}: höchstens ${t.maximum}`);
    if (t.pattern && typeof x === "string" && !new RegExp(t.pattern).test(x)) {
      out.push(`${label}: ${p.description || "Format passt nicht"}`);
    }
    if (t.maxLength && String(x).length > t.maxLength) out.push(`${label}: höchstens ${t.maxLength} Zeichen`);
  }
  return out;
}

// Alle Regeln eines Objekts nach dem Modell, wie Pydantic beim Übernehmen (modell.pruefe):
// die Felder, auch in Unterobjekten (Lage, Adresse) und je Wert eines Zählers, und die Regeln
// zwischen Feldern → [{ feld: "lage.lat", text }]. tests/felder_faelle.json prüft beide Seiten.
// Im Text steht vor jeder Meldung `praefix`, dann der Titel (im Unterobjekt „Lage (Breitengrad)“).
export function objektFehler(modell, o, praefix = "", oben = null, pfad = "") {
  const out = [], titel = p => oben ? `${oben} (${p.title})` : p.title;
  for (const [k, p, pflicht, t] of modellFelder(modell)) {
    const w = o[k], feld = pfad + k;
    if (t.ref && w && typeof w === "object") {
      out.push(...objektFehler(t.ref, w, praefix, titel(p), `${feld}.`));
    } else if (p.widget === "zaehler" && w && typeof w === "object") {
      for (const [x, n] of Object.entries(w)) {
        for (const text of regelFehler({ p, t: t.additionalProperties || {} }, n, `${praefix}${titel(p)} (${x})`)) {
          out.push({ feld: `${feld}.${x}`, text });
        }
      }
    } else {
      for (const text of regelFehler({ p, t, pflicht }, w, praefix + titel(p))) out.push({ feld, text });
    }
  }
  for (const f of regelFunde(modell, o, praefix)) out.push({ feld: pfad + f.feld, text: f.text });
  return out;
}

