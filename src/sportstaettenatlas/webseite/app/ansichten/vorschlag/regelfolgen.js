// Neue Regelverstöße vor der Übergabe: die Hinweis-Regeln des Datenmodells (daten/hinweise.js)
// für den Stand vorher und nachher des Vorschlags – gezeigt wird nur, was neu dazukommt (wie
// `sportstaettenatlas vorschlaege` mit pflege/regelfolgen.py beim Übernehmen). Verglichen wird
// je Objekt, Prüfung und Feld: Ändert sich nur der Text einer Meldung, ist sie nicht neu.
// Die harten Regeln des Modells prüft das Formular schon vorher (sie verhindern die Übergabe);
// Doppelungen bestätigt man im Formular. Von den Prüfungen mit Verwaltungsgebieten rechnet das
// Formular nur „Ort“ (Ort der Adresse ↔ Gemeinde an der Koordinate, wie ort_und_land); die übrigen
// und die über den ganzen Bestand (Kreis, Schreibweise …) rechnet nur `sportstaettenatlas pruefen`.
import { z } from "./zustand.js";
import { anlageModell } from "./anlagen.js";
import { F } from "./formular.js";
import { neueStaette, orgNamen } from "./neue_objekte.js";
import { koWerte } from "./sportkomplexe.js";
import { spWerte } from "./stuetzpunkte.js";
import { ausEintrag } from "./werte.js";
import { hinweisFunde, profil } from "../../daten/hinweise.js";
import { orgVon } from "../../daten/organisationen.js";
import { SPORTKOMPLEXE, komplexName } from "../../daten/sportkomplexe.js";
import { STUETZPUNKTE } from "../../daten/stuetzpunkte.js";
import { PRUEFUNG } from "../../daten/schema.js";
import { schluesselName } from "../../lib/text.js";
import { ortMeldung } from "../../lib/vergleich.js";

const feld = m => m.split(":")[0];
const schluessel = f => `${f.ziel}|${f.pruefung}|${feld(f.meldung)}`;
// Funde nachher, die es vorher (gleiches Objekt, gleiche Prüfung, gleiches Feld) nicht gab
function nurNeue(vorher, nachher) {
  const alt = new Set(vorher.map(schluessel)), gesehen = new Set();
  return nachher.filter(f => { const k = schluessel(f); if (alt.has(k) || gesehen.has(k)) return false; gesehen.add(k); return true; });
}
const name = (art, n) => `${art} „${n}“`;
const anlageName = a => name("Sportanlage", a.typ || "?") + (a.bezeichnung ? ` (${a.bezeichnung})` : "");
const heute = () => new Date().toISOString().slice(0, 10);
const mitOrt = (ziel, wo) => f => ({ ...f, ziel, wo });

// Organisationen, die der Vorschlag neu ins Verzeichnis einträgt (Schlüssel → { name, typ })
function neueOrgs(v) {
  const out = new Map();
  for (const k of orgNamen(v).keys()) {
    const o = z.neueOrgs.get(k);
    if (o && o.eintragen) out.set(k, { name: o.name, typ: o.typ });
  }
  return out;
}
const kontextMit = neue => ({ profil: profil(), finde: n => orgVon(n) || neue.get(schluesselName(n)) || null });
const kontextVorher = () => ({ profil: profil(), finde: n => orgVon(n) });
// neue Organisationen: ihre eigenen Hinweise (z. B. ohne Art)
const orgFunde = neue => [...neue.values()].flatMap(o => hinweisFunde("Organisation", o, kontextMit(neue))
  .map(mitOrt("org:" + schluesselName(o.name), name("Organisation", o.name))));

// Prüfung „Ort“ für eine Sportstätte an einer Lage (braucht die Gemeinden, karte.js lädt sie)
function ortFunde(st, lage, ziel, wo) {
  if (!z.gemeinden || !lage || lage.lat == null) return [];
  const m = ortMeldung((st.adresse || {}).ort, lage.lon, lage.lat, z.gemeinden, PRUEFUNG().ort_toleranz_m);
  return m ? [{ pruefung: "Ort", meldung: m, ziel, wo }] : [];
}
// Eine Sportstätte (nach dem Modell, mit anlagen) → Funde mit Ziel und Ort
function staette(st, ziel, wo, kontext) {
  return [...hinweisFunde("Sportstaette", st, kontext).map(mitOrt(ziel, wo)),
    ...(st.anlagen || []).flatMap(a => hinweisFunde("Sportanlage", a, { ...kontext, oben: st })
      .map(mitOrt(`${ziel}/${a.id}`, `${wo} – ${anlageName(a)}`)))];
}
// Anlagen aus dem Formular: vorher (gespeicherte Werte vorhandener Zeilen) und nachher
// (ohne entfernte); neue Anlagen bekommen eine vorläufige Kennung
const anlagenVorher = v => v.anlagenliste.filter(a => a.id).map(a => ({ ...anlageModell({ ...a.alt, id: a.id }), id: a.id }));
const anlagenNachher = v => v.anlagenliste.filter(a => !a.entfernt && a.typ).map(a => ({ ...anlageModell(a), id: a.id || `+${a.nr}` }));

// Sportkomplexe, deren Sportstätten sich ändern. nachher: Sportstätten-ID → { kid, lat, lon }
// (kid null: nicht mehr in einem Komplex); neu: { id, werte } eines neuen oder geänderten
function komplexe(nachher, neu = null) {
  const betroffen = new Set(neu ? [neu.id] : []);
  for (const [sid, x] of nachher) {
    const e = z.NACH_ID.get(sid);
    if (e && e.p.sportkomplex) betroffen.add(e.p.sportkomplex);
    if (x.kid) betroffen.add(x.kid);
  }
  const out = [];
  for (const kid of betroffen) {
    const k = SPORTKOMPLEXE.get(kid), werte = neu && neu.id === kid ? neu.werte : k;
    const vorherM = k ? k.mitglieder : [];
    const nachherM = [...vorherM.filter(m => !nachher.has(m.id)),
      ...[...nachher].filter(([, x]) => x.kid === kid).map(([id, x]) => ({ id, lat: x.lat, lon: x.lon }))];
    const mit = mitOrt("komplex:" + kid, name("Sportkomplex", (werte && werte.name) || "neuer Sportkomplex"));
    const funde = (w, m) => hinweisFunde("Sportkomplex", w, { profil: profil(), mitglieder: m }).map(mit);
    out.push(...nurNeue(k ? funde(k, vorherM) : [], funde(werte || {}, nachherM)));
  }
  return out;
}
const lageVon = id => {
  const e = z.NACH_ID.get(id), n = neueStaette(id), l = n && n.sportstaette.lage;
  return e ? { lat: e.lat, lon: e.lon } : l ? { lat: l.lat, lon: l.lon } : {};
};
// neue Sportstätten, die ein Sportkomplex oder Stützpunkt mitbringt
function neueStaetten(ids, kontext) {
  return z.neueStaetten.filter(n => ids.has(n.ref)).flatMap(n => staette(
    { ...n.sportstaette, anlagen: (n.anlagen || []).map((a, i) => ({ ...a, id: a.id || `+${i}` })) },
    "staette:" + n.ref, name("Neue Sportstätte", n.sportstaette.name || n.sportstaette.kategorie || "ohne Name"), kontext));
}

function fuerStaette(v) {
  const neue = neueOrgs(v), id = z.original ? z.original.p.id : "+neu";
  if (v.weg) return komplexe(new Map([[id, { kid: null }]]));  // löschen: nur ihr Sportkomplex verliert sie
  const alt = z.original ? { ...ausEintrag(z.original), anlagen: anlagenVorher(v) } : null;
  const st = { ...(v.art === "anlagen" && alt ? alt : v.sportstaette), anlagen: anlagenNachher(v) };
  const wo = name(z.original ? "Sportstätte" : "Neue Sportstätte", st.name || st.kategorie || "ohne Name");
  const ziel = "staette:" + id;
  const lageAlt = z.original ? { lat: z.original.lat, lon: z.original.lon } : null;
  const lageNeu = v.art === "anlagen" ? lageAlt : z.lage ? { lat: z.lage[0], lon: z.lage[1] } : null;
  const out = nurNeue(alt ? [...staette(alt, ziel, wo, kontextVorher()), ...ortFunde(alt, lageAlt, ziel, wo)] : [],
    [...staette(st, ziel, wo, kontextMit(neue)), ...ortFunde(st, lageNeu, ziel, wo)]);
  if (v.art !== "anlagen") {
    const lage = z.lage ? { lat: z.lage[0], lon: z.lage[1] } : {}, nk = v.neuer_sportkomplex;
    const nachher = new Map([[id, { kid: nk ? "+komplex" : st.sportkomplex || null, ...lage }]]);
    if (nk) for (const sid of z.nkStaetten) nachher.set(sid, { kid: "+komplex", ...lageVon(sid) });
    out.push(...komplexe(nachher, nk ? { id: "+komplex", werte: nk } : null));
  }
  return [...out, ...orgFunde(neue)];
}
function fuerOrganisation(v) {
  const vorher = z.orgOriginal && z.orgOriginal.imVerzeichnis ? z.orgOriginal.o : null;
  const neu = v.loeschen ? null : v.organisation;
  const namen = o => o ? [o.name, ...(o.weitere_namen || [])].map(schluesselName).filter(Boolean) : [];
  const alteNamen = new Set(namen(vorher)), neueNamen = new Set(namen(neu));
  const nachher = { profil: profil(), finde: n => {
    const k = schluesselName(n);
    return neueNamen.has(k) ? neu : alteNamen.has(k) ? null : orgVon(n);
  } };
  // Sportstätten und Stützpunkte, die die Organisation nennen: Steht ein Name danach nicht mehr
  // im Verzeichnis, meldet die Prüfung sie. (Die Art an der Sportstätte bleibt außen vor: In
  // den Daten der Karte steht bei fehlender Art schon die aus dem Verzeichnis.)
  const betroffen = new Set([...alteNamen, ...neueNamen]), nennt = n => n && betroffen.has(schluesselName(n)), out = [];
  for (const e of z.bestand.eintraege) {
    const st = { betreiber: e.p.betreiber, eigentuemer: e.p.eigentuemer, nutzer: e.p.nutzer };
    if (![st.betreiber, st.eigentuemer, ...(st.nutzer || [])].some(nennt)) continue;
    const funde = k => hinweisFunde("Sportstaette", st, k).filter(f => f.pruefung === "Organisation")
      .map(mitOrt("staette:" + e.p.id, name("Sportstätte", e.p.name || e.kat)));
    out.push(...nurNeue(funde(kontextVorher()), funde(nachher)));
  }
  for (const sp of STUETZPUNKTE.values()) {
    if (!nennt(sp.traeger)) continue;
    const funde = k => hinweisFunde("Stuetzpunkt", { traeger: sp.traeger }, k).map(mitOrt("stp:" + sp.id, name("Stützpunkt", sp.name)));
    out.push(...nurNeue(funde(kontextVorher()), funde(nachher)));
  }
  if (neu) {
    const mit = mitOrt("org", name("Organisation", neu.name || "ohne Name"));
    out.push(...nurNeue(vorher ? hinweisFunde("Organisation", vorher, kontextVorher()).map(mit) : [],
      hinweisFunde("Organisation", neu, nachher).map(mit)));
  }
  return out;
}
function fuerKomplex(v) {
  if (F("ko-loeschen") && F("ko-loeschen").checked) return [];  // Sportstätten verlieren nur den Verweis
  const kid = z.koOriginal ? z.koOriginal.id : "+komplex", nachher = new Map();
  for (const sid of z.koStaetten) nachher.set(sid, { kid, ...lageVon(sid) });
  for (const m of z.koOriginal ? z.koOriginal.mitglieder : []) if (!nachher.has(m.id)) nachher.set(m.id, { kid: null });
  const neue = neueOrgs(v);
  return [...komplexe(nachher, { id: kid, werte: koWerte() }), ...neueStaetten(z.koStaetten, kontextMit(neue)), ...orgFunde(neue)];
}
function fuerStuetzpunkt(v) {
  if (F("stp-loeschen") && F("stp-loeschen").checked) return [];
  const sp = spWerte(), neue = neueOrgs(v);
  const extra = { heute: heute(), komplex_name: komplexName,
    komplex_von: id => { const e = z.NACH_ID.get(id); return e ? e.p.sportkomplex : null; } };
  const mit = mitOrt("stp", name("Stützpunkt", sp.name || (z.spOriginal && z.spOriginal.name) || "ohne Name"));
  const vorher = z.spOriginal ? hinweisFunde("Stuetzpunkt", z.spOriginal, { ...kontextVorher(), ...extra }).map(mit) : [];
  return [...nurNeue(vorher, hinweisFunde("Stuetzpunkt", sp, { ...kontextMit(neue), ...extra }).map(mit)),
    ...neueStaetten(z.spStaetten, kontextMit(neue)), ...orgFunde(neue)];
}

// Der Vorschlag (Werte des Formulars) → [{ wo, pruefung, meldung }], nur was neu dazukommt
export function neueRegelverstoesse(v) {
  if (v.art === "quelle") return [];  // ein Befund ändert den Bestand nicht
  const f = v.art === "organisation" ? fuerOrganisation(v) : v.art === "sportkomplex" ? fuerKomplex(v)
    : v.art === "stuetzpunkt" ? fuerStuetzpunkt(v) : fuerStaette(v);
  return f.map(({ wo, pruefung, meldung }) => ({ wo, pruefung, meldung }));
}
// Meldung ohne das Feld vorne („adresse.plz: 12345 …“ → „12345 …“), für die Anzeige
export const ohneFeld = m => m.replace(/^[\w.]+: /, "");
