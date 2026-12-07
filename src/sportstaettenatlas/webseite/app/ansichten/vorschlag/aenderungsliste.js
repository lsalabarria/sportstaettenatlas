// Änderungsliste: was der Vorschlag ändert, als Baum wie bei Git (+ neu, ~ geändert,
// − entfernt, = unverändert), gegliedert nach Objekten: Sportkomplex oder Stützpunkt →
// Sportstätte → Sportanlage, dazu neue Organisationen. Rechts neben dem Formular (anklickbar:
// springt zum Feld, zur Sportanlage oder zur neuen Sportstätte) und im Prüfschritt vor dem
// Übergeben, dort mit einer Zusammenfassung in Sätzen. Liest nur den Zustand; der Vorschlag
// selbst (JSON) entsteht wie bisher in senden.js, sportkomplexe.js und stuetzpunkte.js.
import { z } from "./zustand.js";
import { anlageFelderGeaendert, anlageKurz, anlageModell } from "./anlagen.js";
import { F } from "./formular.js";
import { wegZielName } from "./loeschen.js";
import { neueStaette, orgNamen } from "./neue_objekte.js";
import { orgWerte } from "./organisationen.js";
import { quelleBaum } from "./quelle.js";
import { aenderungen } from "./pruefung.js";
import { koWerte } from "./sportkomplexe.js";
import { spWerte } from "./stuetzpunkte.js";
import { NEUER_KOMPLEX } from "./hilfen.js";
import { komplexName } from "../../daten/sportkomplexe.js";
import { symbol, symbolFuerKategorie, symbolFuerTyp } from "../../karte/symbole.js";
import { esc, leer } from "../../lib/text.js";
import { hole, ohneLeere } from "../../lib/vergleich.js";

// Knoten: { z: "+" | "~" | "−" | "=", art, name, zeilen: [{ titel, alt?, neu, feld? }], kinder,
//   zuordnung (eine vorhandene Sportstätte kommt dazu oder geht), neu (ref einer neuen
//   Sportstätte), ziel ("sportkomplex" | "stuetzpunkt"), anlage (Zeile der Tabelle),
//   oben (der Sportkomplex/Stützpunkt, während eine neue Sportstätte darin bearbeitet wird),
//   aktiv (die gerade bearbeitete), n (Anzahl bei „=“) }
export const MINUS = "−";
export const text = x => leer(x) ? "" : Array.isArray(x) ? x.join(", ")
  : typeof x === "object" ? "" : String(x);
const anzeige = (f, w) => f && f.p.widget === "sportkomplex" ? (w && w !== NEUER_KOMPLEX ? komplexName(w) : "") : w;
const geht = k => k && (k.z !== "=" || (k.kinder || []).some(geht));

// --- Baum aufbauen -----------------------------------------------------------------------------
export function baum(v) {
  const out = [];
  if (z.unter) {
    const aktuell = { ref: z.unter.ref || "__aktuell", sportstaette: ohneLeere(v.sportstaette),
      anlagen: v.anlagenliste.filter(a => !a.entfernt && a.typ).flatMap(a => Array.from({ length: a.id ? 1 : a.n }, () => anlageModell(a))),
      anlagenliste: v.anlagenliste };
    out.push(...(z.unter.ziel === "sportkomplex" ? komplexBaum(aktuell) : stuetzpunktBaum(aktuell)));
  } else if (v.art === "sportkomplex") out.push(...komplexBaum(null));
  else if (v.art === "stuetzpunkt") out.push(...stuetzpunktBaum(null));
  else if (v.art === "organisation") out.push(...organisationBaum(v));
  else if (v.art === "quelle") return quelleBaum().filter(geht);  // nur der Befund
  else out.push(...staetteBaum(v));
  out.push(...neueOrgsKnoten(v));
  return out.filter(geht);
}

// Neue oder geänderte Sportstätte (mit neuem Sportkomplex, wenn einer angelegt wird)
function staetteBaum(v) {
  const orig = z.original, s = v.sportstaette;
  if (v.art !== "neu" && !orig) return [];
  if (v.weg) {  // löschen: nur die Sportstätte mit dem Grund
    const zeilen = v.weg.grund ? [{ titel: "Grund", neu: v.weg.grund + (v.weg.doppelung_von
      ? ` – „${wegZielName(v.weg.doppelung_von)}“ bleibt` : "") }] : [];
    return [{ z: MINUS, art: "Sportstätte", name: orig.p.name || orig.kat, zeilen, kinder: [],
      grund: zeilen.length ? zeilen[0].neu : "", sym: symbolFuerKategorie(orig.kat) }];
  }
  const zeilen = [];
  if (orig) {
    for (const [k, alt, neu] of aenderungen(v)) {
      if (k === "anlagen" || k === "neuer_sportkomplex") continue;
      const f = z.FELDER.find(x => x.pfad === k);
      zeilen.push(f && f.p.widget === "karte" ? { titel: z.TITEL[k], neu, feld: k }
        : { titel: z.TITEL[k] || k, alt: anzeige(f, alt), neu: anzeige(f, neu), feld: k });
    }
  } else zeilen.push(...ausgefuellt(s));
  const kinder = anlagenKnoten(v.anlagenliste, !!orig);
  const name = s.name || (orig && (orig.p.name || orig.kat)) || s.kategorie || "neue Sportstätte";
  if (!orig && !zeilen.length && !kinder.length) return [];
  const st = { z: orig ? (zeilen.length || kinder.some(geht) ? "~" : "=") : "+", art: "Sportstätte", name, zeilen, kinder,
    sym: symbolFuerKategorie(s.kategorie || (orig && orig.kat)) };
  if (!v.neuer_sportkomplex) return [st];
  const ko = { z: "+", art: "Sportkomplex", name: v.neuer_sportkomplex.name || "neuer Sportkomplex",
    zeilen: z.KO_FELDER.map(f => ({ titel: f.p.title, neu: text(hole(v.neuer_sportkomplex, f.k)), feld: "nk." + f.k })).filter(x => x.neu),
    kinder: [st, ...[...z.nkStaetten].map(id => zuordnung("+", id, "sportkomplex"))] };
  return [ko];
}
// Ausgefüllte Felder einer neuen Sportstätte
function ausgefuellt(s, mitFeld = true) {
  const out = [];
  for (const f of z.FELDER) {
    const w = hole(s, f.pfad);
    if (f.p.widget === "karte") { if (w) out.push({ titel: f.p.title, neu: "in der Karte gesetzt", feld: mitFeld ? f.pfad : undefined }); continue; }
    const t = text(anzeige(f, w));
    if (t) out.push({ titel: f.p.title || f.pfad, neu: t, feld: mitFeld ? f.pfad : undefined });
  }
  return out;
}
// Sportanlagen aus der Tabelle: neu, geändert, entfernt; unveränderte zusammengefasst
function anlagenKnoten(liste, mitVorhandenen) {
  const out = [];
  let gleich = 0;
  for (const a of liste) {
    if (!a.id) {
      if (!a.typ) continue;
      out.push({ z: "+", art: "Sportanlage", name: anlageKurz(a), anlage: a.nr, n: a.n, sym: symbolFuerTyp(a.typ),
        zeilen: z.ANLAGE_EINGABEN.filter(e => a[e.k]).map(e => ({ titel: e.titel, neu: a[e.k] })) });
      continue;
    }
    const alt = { ...a.alt, n: 1 };
    if (a.entfernt) { out.push({ z: MINUS, art: "Sportanlage", name: anlageKurz(alt), anlage: a.nr, zeilen: [], sym: symbolFuerTyp(alt.typ) }); continue; }
    const felder = anlageFelderGeaendert(a);
    if (felder.length) {
      out.push({ z: "~", art: "Sportanlage", name: anlageKurz(alt), anlage: a.nr, sym: symbolFuerTyp(a.typ || alt.typ),
        zeilen: felder.map(([, titel, x, y]) => ({ titel, alt: x, neu: y })) });
    } else gleich++;
  }
  if (gleich && mitVorhandenen) out.push({ z: "=", art: "Sportanlage", name: `${gleich} weitere unverändert`, n: gleich, zeilen: [] });
  return out;
}
// Anlagen einer neuen Sportstätte (nach dem Modell, je Anlage einzeln): gleiche zusammen
function anlagenGruppiert(anlagen) {
  const n = new Map();
  for (const a of anlagen || []) {
    const k = anlageKurz({ typ: a.typ, bezeichnung: a.bezeichnung, n: 1 });
    n.set(k, [(n.get(k) || [0])[0] + 1, a.typ]);
  }
  return [...n].map(([k, [x, typ]]) => ({ z: "+", art: "Sportanlage", name: (x > 1 ? `${x}× ` : "") + k, n: x, zeilen: [],
    sym: symbolFuerTyp(typ) }));
}
// Eine neue Sportstätte in einem Sportkomplex oder Stützpunkt
function neueKnoten(n, ziel, aktiv) {
  const s = n.sportstaette || {};
  const zeilen = aktiv ? ausgefuellt(s) : (n.fehler || []).length
    ? [{ titel: "noch unvollständig", neu: n.fehler[0] + (n.fehler.length > 1 ? ` (und ${n.fehler.length - 1} weitere)` : "") }] : [];
  return { z: "+", art: "Sportstätte", name: s.name || s.kategorie || "neue Sportstätte", neu: n.ref, ziel, aktiv,
    sym: symbolFuerKategorie(s.kategorie),
    unvollstaendig: !aktiv && (n.fehler || []).length > 0, zeilen,
    kinder: aktiv ? anlagenKnoten(n.anlagenliste, false) : anlagenGruppiert(n.anlagen) };
}
// Eine vorhandene Sportstätte kommt in den Sportkomplex/Stützpunkt (+) oder geht (−)
function zuordnung(zeichen, id, ziel) {
  const e = z.NACH_ID.get(id), zeilen = [];
  if (zeichen === "+" && ziel === "sportkomplex" && e && e.p.sportkomplex && (!z.koOriginal || e.p.sportkomplex !== z.koOriginal.id)) {
    zeilen.push({ titel: "bisher in", neu: komplexName(e.p.sportkomplex) });
  }
  return { z: zeichen, art: "Sportstätte", zuordnung: true, name: e ? e.p.name || e.kat : id, zeilen,
    sym: symbolFuerKategorie(e && e.kat) };
}
// Sportstätten eines Sportkomplexes oder Stützpunkts: neue, dazukommende, gehende, gleiche
function staettenKinder(ids, vorher, ziel, aktuell) {
  const out = [];
  let gleich = 0;
  for (const id of ids) {
    const n = aktuell && id === aktuell.ref ? aktuell : neueStaette(id);
    if (n) { out.push(neueKnoten(n, ziel, n === aktuell)); continue; }
    if (vorher.has(id)) { gleich++; continue; }
    out.push(zuordnung("+", id, ziel));
  }
  for (const id of vorher) if (!ids.has(id)) out.push(zuordnung(MINUS, id, ziel));
  if (gleich) out.push({ z: "=", art: "Sportstätte", name: `${gleich} weitere unverändert`, n: gleich, zeilen: [] });
  return out;
}
// Angaben eines Objekts im Vergleich zum Original (oder ausgefüllt, wenn es neu ist)
function felderZeilen(felder, orig, neu, wert = (o, f) => hole(o, f.k)) {
  const out = [];
  for (const f of felder) {
    const a = orig ? text(wert(orig, f)) : "", b = text(wert(neu, f));
    if (a !== b) out.push(orig ? { titel: f.p.title, alt: a, neu: b, feld: f.pfad } : { titel: f.p.title, neu: b, feld: f.pfad });
  }
  return out;
}
function komplexBaum(aktuell) {
  const orig = z.koOriginal, loeschen = !!(F("ko-loeschen") && F("ko-loeschen").checked), k = koWerte();
  const name = k.name || (orig && orig.name) || "neuer Sportkomplex";
  if (loeschen && orig) return [{ z: MINUS, art: "Sportkomplex", name: orig.name, zeilen: [], kinder: [], oben: !!aktuell }];
  const ids = new Set(z.koStaetten);
  if (aktuell) ids.add(aktuell.ref);
  const kinder = staettenKinder(ids, new Set(orig ? orig.mitglieder.map(m => m.id) : []), "sportkomplex", aktuell);
  const zeilen = felderZeilen(z.KO_FELDER, orig, k);
  return [{ z: !orig ? "+" : zeilen.length || kinder.some(geht) ? "~" : "=", art: "Sportkomplex", name, zeilen, kinder, oben: !!aktuell }];
}
function stuetzpunktBaum(aktuell) {
  const orig = z.spOriginal, loeschen = !!(F("stp-loeschen") && F("stp-loeschen").checked), sp = spWerte();
  const name = sp.name || (orig && orig.name) || "neuer Stützpunkt";
  if (loeschen && orig) return [{ z: MINUS, art: "Stützpunkt", name: orig.name, zeilen: [], kinder: [], oben: !!aktuell }];
  const ids = new Set(z.spStaetten);
  if (aktuell) ids.add(aktuell.ref);
  const kinder = staettenKinder(ids, new Set(orig ? orig.sportstaetten || [] : []), "stuetzpunkt", aktuell);
  const vorherKo = new Set(orig ? orig.sportkomplexe || [] : []);
  for (const id of z.spKomplexe) if (!vorherKo.has(id)) kinder.push({ z: "+", art: "Sportkomplex", zuordnung: true, name: komplexName(id), zeilen: [] });
  for (const id of vorherKo) if (!z.spKomplexe.has(id)) kinder.push({ z: MINUS, art: "Sportkomplex", zuordnung: true, name: komplexName(id), zeilen: [] });
  const zeilen = felderZeilen(z.SP_FELDER, orig, sp, (o, f) => o[f.k]);
  return [{ z: !orig ? "+" : zeilen.length || kinder.some(geht) ? "~" : "=", art: "Stützpunkt", name, zeilen, kinder, oben: !!aktuell }];
}
function organisationBaum(v) {
  const o = orgWerte(), orig = z.orgOriginal && z.orgOriginal.imVerzeichnis ? z.orgOriginal.o : null;
  if (v.loeschen && orig) return [{ z: MINUS, art: "Organisation", name: orig.name, zeilen: [], kinder: [] }];
  const zeilen = felderZeilen(z.ORG_FELDER, orig, o, (x, f) => x[f.k]);
  if (!orig && !zeilen.length) return [];
  return [{ z: orig ? (zeilen.length ? "~" : "=") : "+", art: "Organisation", name: o.name || (orig && orig.name) || "neue Organisation", zeilen, kinder: [] }];
}
// Neue Organisationen, die mit dem Vorschlag eingetragen werden (Häkchen „eintragen“)
function neueOrgsKnoten(v) {
  let namen = orgNamen(v);
  if (z.unter) {  // dazu die der übrigen neuen Sportstätten des Komplexes bzw. Stützpunkts
    const unter = z.unter;
    z.unter = null;
    try { namen = new Map([...orgNamen({ ...v, art: unter.ziel }), ...namen]); } finally { z.unter = unter; }
  }
  const out = [];
  for (const k of namen.keys()) {
    const o = z.neueOrgs.get(k);
    if (o && o.eintragen) out.push({ z: "+", art: "Organisation", name: o.name, zeilen: o.typ ? [{ titel: "Art", neu: o.typ }] : [] });
  }
  return out;
}

// --- Darstellung -------------------------------------------------------------------------------
const KLASSE = { "+": "plus", "~": "tilde", [MINUS]: "minus", "=": "gleich" };
export const anzahlAenderungen = liste => liste.reduce((n, k) => n + (k.z !== "=" ? 1 : 0) + anzahlAenderungen(k.kinder || []), 0);
export function baumHtml(liste, klickbar) {
  const ziel = k => {
    if (!klickbar) return "";
    if (k.oben) return ` data-zurueck-oben="1" title="zurück zum ${esc(k.art)}"`;
    if (k.neu && !k.aktiv) return ` data-neu-bearbeiten="${esc(k.neu)}" data-ziel="${esc(k.ziel)}" title="öffnen und bearbeiten"`;
    if (k.anlage !== undefined) return ` data-anlage="${k.anlage}" title="zur Sportanlage"`;
    return "";
  };
  const zeile = x => `<li${klickbar && x.feld ? ` data-feld="${esc(x.feld)}" title="zum Feld"` : ""}>`
    + `<span class="t">${esc(x.titel)}:</span> ` + (x.alt !== undefined ? `<s>${esc(x.alt || "(leer)")}</s> → ` : "")
    + `<span class="w">${esc(x.neu || "(leer)")}</span></li>`;
  const knoten = k => {
    const z_ = ziel(k);
    return `<li class="k ${KLASSE[k.z]}${k.aktiv ? " aktiv" : ""}${k.unvollstaendig ? " unvollstaendig" : ""}">`
      + `<div class="kopf${z_ ? " klick" : ""}"${z_}${z_ ? ` tabindex="0" role="button"` : ""}><span class="z" aria-hidden="true">${k.z}</span>`
      + (k.sym && k.z !== "=" ? symbol(k.sym) : "")
      + (k.z === "=" ? `<span class="w">${esc(k.name)}</span>`
        : `<span class="art">${esc(k.art)}</span> <b>${esc(k.name)}</b>`
          + (k.zuordnung ? ` <small>${k.z === "+" ? "kommt dazu" : "nicht mehr dabei"}</small>` : "")
          + (k.aktiv ? ` <small>wird bearbeitet</small>` : ""))
      + `</div>` + (k.zeilen.length ? `<ul class="zeilen">${k.zeilen.map(zeile).join("")}</ul>` : "")
      + ((k.kinder || []).length ? `<ul class="baum">${k.kinder.map(knoten).join("")}</ul>` : "") + `</li>`;
  };
  return `<ul class="baum">${liste.map(knoten).join("")}</ul>`;
}
// Rechts neben dem Formular
export function zeigeListe(v) {
  const box = z.el.querySelector("#v-aenderungen");
  const liste = baum(v), n = anzahlAenderungen(liste);
  box.innerHTML = `<div class="aenderungen"><b>Ihre Änderungen</b>` + (n ? ` <span class="anzahl">${n}</span>` : "")
    + (liste.length ? baumHtml(liste, true)
      + `<div class="legende hinweis"><span class="plus">+ neu</span> <span class="tilde">~ geändert</span> `
      + `<span class="minus">${MINUS} entfernt</span></div>`
      : `<div class="hinweis">noch keine</div>`) + `</div>`;
}

// --- Zusammenfassung in Sätzen (Prüfschritt) ---------------------------------------------------
const FORMEN = { "Sportstätte": ["Sportstätte", "Sportstätten"], "Sportanlage": ["Sportanlage", "Sportanlagen"],
  "Sportkomplex": ["Sportkomplex", "Sportkomplexe"], "Stützpunkt": ["Stützpunkt", "Stützpunkte"],
  "Organisation": ["Organisation", "Organisationen"] };
const anzahl = (n, art) => `${n} ${FORMEN[art][n === 1 ? 0 : 1]}`;
function satz(k) {
  if (k.satz !== undefined) return k.satz;  // eigener Satz (Befund zu einer Datenquelle)
  const gruppen = new Map();
  for (const c of k.kinder || []) {
    if (c.z === "=") continue;
    const verb = c.z === "+" ? (c.zuordnung ? "aufnehmen" : "neu") : c.z === "~" ? "ändern" : c.zuordnung ? "herausnehmen" : "entfernen";
    const key = `${c.art}|${verb}`;
    gruppen.set(key, (gruppen.get(key) || 0) + (c.art === "Sportanlage" && c.n ? c.n : 1));
  }
  const teile = [...gruppen].map(([key, n]) => { const [art, verb] = key.split("|"); return [anzahl(n, art), verb]; });
  const name = `„${k.name}“`;
  if (k.z === "+") {
    return `${k.art} ${name} neu eintragen` + (teile.length ? " mit " + teile.map(([t, verb]) =>
      verb === "aufnehmen" ? `${t} aus dem Bestand` : t).join(" und ") : "") + ".";
  }
  if (k.z === MINUS) {
    return `${k.art} ${name} ${k.art === "Sportkomplex" ? "auflösen" : "löschen"}${k.grund ? ` (${k.grund})` : ""}.`;
  }
  const was = [...(k.zeilen.length ? [k.zeilen.map(x => x.titel).join(", ") + " ändern"] : []),
    ...teile.map(([t, verb]) => `${t} ${verb === "neu" ? "hinzufügen" : verb}`)];
  return `${k.art} ${name}: ${was.join("; ") || "keine Änderung"}.`;
}
export function zusammenfassung(liste) {
  const out = [];
  const geh = k => {
    if (k.z === "=" || k.zuordnung || k.art === "Sportanlage") return;
    if (k.z !== "~" || k.zeilen.length || (k.kinder || []).some(c => c.z !== "=" && (c.art === "Sportanlage" || c.zuordnung))) out.push(satz(k));
    for (const c of k.kinder || []) geh(c);
  };
  liste.forEach(geh);
  return out;
}
// Vorher/Nachher je geändertem Objekt (Prüfschritt)
export function vorherNachher(liste) {
  const out = [];
  const geh = k => {
    const z_ = k.zeilen.filter(x => x.alt !== undefined);
    if (k.z === "~" && z_.length) {
      out.push(`<table class="vorher-nachher"><caption>${esc(k.art)} „${esc(k.name)}“</caption>`
        + `<thead><tr><th>Angabe</th><th>bisher</th><th>neu</th></tr></thead><tbody>`
        + z_.map(x => `<tr><td>${esc(x.titel)}</td><td class="alt">${esc(x.alt || "–")}</td><td class="neu">${esc(x.neu || "–")}</td></tr>`).join("")
        + `</tbody></table>`);
    }
    (k.kinder || []).forEach(geh);
  };
  liste.forEach(geh);
  return out.join("");
}
