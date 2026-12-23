// Hinweis-Regeln des Datenmodells (modell/hinweise.py): Auffälligkeiten, die einen Datensatz
// nicht ungültig machen (Sanierung vor Baujahr, Lux ohne Flutlicht, Organisation nicht im
// Verzeichnis …). Die Regeln stehen nur im Modell – in schema.json am Feld bzw. an der Klasse
// („hinweise“); hier steht dieselbe Rechnung wie finde_hinweise in Python, ohne eigene Regeln.
// tests/regeln_faelle.json („hinweise“) prüft, dass beide dasselbe melden.
import { ATLAS, PRUEFUNG, SCHEMA, landName, modellFelder } from "./schema.js";
import { abstand, normName } from "../lib/vergleich.js";

const leer = w => w == null || w === "" || (Array.isArray(w) && !w.length)
  || (typeof w === "object" && !Array.isArray(w) && !Object.keys(w).length);
const liste = w => Array.isArray(w) ? w : w ? [w] : [];
const ganz = w => Number.isInteger(w);
const zahl = w => typeof w === "number" && Number.isFinite(w);
const vorlage = (m, werte) => m.replace(/\{(\w+)\}/g, (x, k) => (k in werte ? String(werte[k]) : x));
const hole = (werte, kontext, pfad) => pfad.startsWith("../") ? (kontext.oben || {})[pfad.slice(3)] : werte[pfad];

// Zahl wie Pythons format(x, "g"): höchstens 6 gültige Stellen, ohne Nullen am Ende
export function zahlG(x) {
  if (x === 0 || !Number.isFinite(x)) return String(x);
  const [m, e] = x.toExponential(5).split("e"), exp = Number(e);
  const ohneNullen = t => t.includes(".") ? t.replace(/0+$/, "").replace(/\.$/, "") : t;
  if (exp < -4 || exp >= 6) return `${ohneNullen(m)}e${exp < 0 ? "-" : "+"}${String(Math.abs(exp)).padStart(2, "0")}`;
  return ohneNullen(x.toFixed(5 - exp));
}
// Grenzwerte (modell.PRUEFUNG) mit den Angaben des Landes – wie bestand/pruefung.profil
export const profil = () => ({ ...PRUEFUNG(), plz: (ATLAS().land || {}).plz || [], land: landName() });

function feldregel(r, name, wert, werte, kontext) {
  const art = r.regel, m = r.meldung, p = kontext.profil || {};
  if (art === "angeben") return leer(wert) ? [vorlage(m, { feld: name })] : [];
  if (leer(wert)) return [];
  if (art === "nicht_vor") {
    const b = hole(werte, kontext, r.bezug);
    return ganz(wert) && ganz(b) && wert < b ? [vorlage(m, { feld: name, wert, bezug: b })] : [];
  }
  if (art === "leer_wenn") {
    const b = r.bezug.map(x => hole(werte, kontext, x)).find(x => !leer(x));
    return b !== undefined && r.werte.includes(b) && wert !== 0 ? [vorlage(m, { feld: name, bezug: b })] : [];
  }
  if (art === "nur_mit") return String(hole(werte, kontext, r.bezug) ?? "").trim() ? [] : [vorlage(m, { feld: name })];
  if (art === "verdacht") {
    const t = String(wert).trim();
    return new RegExp(r.muster, "i").test(t) && !new RegExp(r.ausnahme, "i").test(t) ? [vorlage(m, { feld: name, wert: t })] : [];
  }
  if (art === "beginnt_mit") {
    if (!(r.aus in p)) return [];
    const t = String(wert);
    return p[r.aus].some(x => t.startsWith(x)) ? [] : [vorlage(m, { feld: name, wert: t, land: p.land || "" })];
  }
  if (art === "etwa_produkt") {
    const f = r.faktoren.map(x => hole(werte, kontext, x));
    if (![wert, ...f].every(zahl) || Math.min(wert, ...f) <= 0 || !(r.toleranz_aus in p)) return [];
    const soll = f.reduce((a, b) => a * b, 1);
    return Math.abs(wert - soll) > p[r.toleranz_aus] * soll ? [vorlage(m, { feld: name, wert: zahlG(wert), soll: zahlG(soll) })] : [];
  }
  if (art === "enthalten_in") {
    const da = new Set(liste(hole(werte, kontext, r.bezug)).map(normName));
    const fehlt = liste(wert).filter(x => !da.has(normName(x))).map(String);
    return fehlt.length ? [vorlage(m, { feld: name, fehlt: fehlt.join(", ") })] : [];
  }
  if (art === "im_verzeichnis" || art === "art_wie_verzeichnis") {
    if (!kontext.finde) return [];
    const out = [];
    for (const n of liste(wert)) {
      if (typeof n !== "string" || !n.trim()) continue;
      const o = kontext.finde(n);
      if (art === "im_verzeichnis" && !o) out.push(vorlage(m, { feld: name, wert: n }));
      if (art === "art_wie_verzeichnis" && o) {
        const typ = werte[r.artfeld], iv = o.typ;
        const gleichwertig = [typ, iv].includes(r.oberbegriff) && r.darunter.includes(typ) && r.darunter.includes(iv);
        if (typ && iv && typ !== iv && !gleichwertig) out.push(vorlage(m, { artfeld: r.artfeld, art: typ, name: o.name, art_verzeichnis: iv }));
      }
    }
    return out;
  }
  if (art === "nicht_vor_heute") {
    const t = String(wert);
    return kontext.heute && t < kontext.heute ? [vorlage(m, { feld: name, wert: t })] : [];
  }
  if (art === "nicht_doppelt_ueber") {
    if (!kontext.komplex_von) return [];
    const ueber = new Set(liste(werte[r.bezug]));
    return liste(wert).flatMap(sid => {
      const kid = kontext.komplex_von(sid);
      return kid && ueber.has(kid) ? [vorlage(m, { feld: name, wert: sid,
        komplex: kontext.komplex_name ? kontext.komplex_name(kid) : kid })] : [];
    });
  }
  throw new Error(`unbekannte Hinweis-Regel: ${art}`);
}
function klassenregel(r, modell, werte, kontext) {
  const art = r.regel, m = r.meldung, p = kontext.profil || {};
  if (art === "passt_zum_typ") {
    const typ = werte[r.typfeld], felder = (SCHEMA.$defs[modell] || {}).properties || {};
    if (!r.typen.includes(typ)) return [];  // unbekannter Typ: alle Felder erlaubt
    return Object.entries(werte).filter(([k, w]) => !leer(w) && felder[k] && felder[k].fuer && !felder[k].fuer.includes(typ))
      .map(([k]) => vorlage(m, { feld: k, typ }));
  }
  if (art === "passt_zur_kategorie") {
    const kat = werte[r.kategoriefeld], felder = (SCHEMA.$defs[modell] || {}).properties || {};
    return Object.entries(werte).filter(([k, w]) => !leer(w) && felder[k] && felder[k].fuer_kat && !felder[k].fuer_kat.includes(kat))
      .map(([k]) => vorlage(m, { feld: k, kategorie: kat }));
  }
  if (art === "braucht_anlage") {
    const wert = werte[r.wennfeld];
    if (!r.werte.includes(wert)) return [];
    const anlagen = werte.anlagen || [];
    if (anlagen.some(a => a && a.typ === r.anlagentyp)) return [];
    return [vorlage(m, { feld: r.wennfeld, wert, anlage: r.anlagentyp })];
  }
  if (art === "typische_anlage") {
    const kategorie = werte[r.kategoriefeld];
    if (leer(kategorie)) return [];  // fehlt: das meldet schon die Pflicht
    const typen = (werte.anlagen || []).filter(Boolean).map(a => a.typ);
    if (!typen.length) return [r.ohne];
    if (!Object.values(r.typen).some(k => k.includes(kategorie))) return [];
    // ein Typ ohne Zuordnung: lässt sich nicht entscheiden
    if (typen.some(t => !Object.hasOwn(r.typen, t) || r.typen[t].includes(kategorie))) return [];
    return [vorlage(m, { kategorie })];
  }
  const mitglieder = kontext.mitglieder;
  if (!mitglieder || !(r.aus in p)) return [];
  if (art === "mindestens_mitglieder") {
    const n = mitglieder.length, ab = p[r.aus];
    return n < ab ? [vorlage(m, { name: werte.name, n: `${n} ${n === 1 ? r.einzahl : r.mehrzahl}`, mindestens: ab })] : [];
  }
  if (art === "hoechstens_ausdehnung") {
    const l = mitglieder.filter(x => zahl(x.lat) && zahl(x.lon));
    let weit = 0;
    for (let i = 0; i < l.length; i++) for (let j = i + 1; j < l.length; j++) weit = Math.max(weit, abstand(l[i].lat, l[i].lon, l[j].lat, l[j].lon));
    return weit > p[r.aus] ? [vorlage(m, { name: werte.name, weit: weit.toFixed(0) })] : [];
  }
  throw new Error(`unbekannte Hinweis-Regel: ${art}`);
}
// Hinweis-Regeln eines Modells (auch seiner Teilobjekte wie der Adresse) für ein Objekt →
// [{ pruefung, meldung }]. Kontext wie in Python: profil, oben, finde, heute, komplex_von,
// komplex_name, mitglieder; fehlt etwas, entfallen die Regeln, die es brauchen.
export function hinweisFunde(modell, werte, kontext = {}, praefix = "") {
  const out = [], mit = r => m => out.push({ pruefung: r.pruefung, meldung: praefix + m });
  for (const r of (SCHEMA.$defs[modell] || {}).hinweise || []) klassenregel(r, modell, werte, kontext).forEach(mit(r));
  for (const [k, p, , t] of modellFelder(modell)) {
    for (const r of p.hinweise || []) feldregel(r, k, werte[k], werte, kontext).forEach(mit(r));
    const w = werte[k];
    if (t.ref && w && typeof w === "object" && !Array.isArray(w)) out.push(...hinweisFunde(t.ref, w, { ...kontext, oben: werte }, `${praefix}${k}.`));
  }
  return out;
}
