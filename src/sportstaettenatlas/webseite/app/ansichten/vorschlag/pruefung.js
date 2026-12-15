// Prüfungen: Regeln, Doppelungen, Änderungen anzeigen.
import { z } from "./zustand.js";
import { anlageGeaendert, anlageModell, anlageModellFelder, anlagenAenderung } from "./anlagen.js";
import { typListe } from "./formular.js";
import { komplexText, zeigeNeueOrgs, zeigePfad } from "./neue_objekte.js";
import { zeigeListe } from "./aenderungsliste.js";
import { markiere } from "./markierung.js";
import { ausEintrag, werte } from "./werte.js";
import { PRUEFUNG, objektFehler } from "../../daten/schema.js";
import { esc } from "../../lib/text.js";
import { abstand, aehnlich, hole, normName, ohneLeere } from "../../lib/vergleich.js";

// --- Prüfungen ---
export function planePruefung() { clearTimeout(z.pruefen); z.pruefen = setTimeout(pruefe, 250); }
export function pruefe() {
  if (!z.form) return;
  const v = werte();
  zeigeNeueOrgs(v);
  zeigeListe(v);
  markiere(v);
  zeigePfad();
  if (["organisation", "sportkomplex", "stuetzpunkt", "quelle"].includes(v.art)) return;
  z.dubletten = sucheDubletten(v);
  const box = z.el.querySelector("#v-dubletten");
  if (!z.dubletten.length) {
    box.innerHTML = v.art !== "anlagen" && (v.sportstaette.name || z.lage)
      ? `<div class="ok">✓ Keine ähnliche Sportstätte in der Nähe gefunden.</div>` : "";
  } else {
    box.innerHTML = `<div class="warnung"><b>Mögliche Doppelung</b> – ist die Sportstätte schon eingetragen?<ul>`
      + z.dubletten.map(d => `<li><b>${esc(d.e.p.name || d.e.kat)}</b> <span class="q">${esc(d.e.p.kategorie || "")}`
        + `${d.e.p.adresse ? " · " + esc(d.e.p.adresse) : ""}</span><br><span class="grund">${d.gruende.map(esc).join(" · ")}</span>`
        + `<br><a href="#" data-zeige="${esc(d.e.p.id)}">auf der Karte</a> · `
        + `<a href="#" data-bearbeiten="${esc(d.e.p.id)}">stattdessen diese ändern</a></li>`).join("")
      + `</ul>${v.art === "neu" ? `<label class="bestaetigen"><input type="checkbox" id="v-keine-doppelung"`
        + `${box.dataset.bestaetigt === "1" ? " checked" : ""}> Ich habe geprüft: Es ist eine andere Sportstätte.</label>` : ""}</div>`;
    const cb = box.querySelector("#v-keine-doppelung");
    if (cb) cb.addEventListener("change", () => { box.dataset.bestaetigt = cb.checked ? "1" : ""; });
    box.querySelectorAll("[data-zeige]").forEach(a => a.addEventListener("click", ev => {
      ev.preventDefault(); const e = z.NACH_ID.get(a.dataset.zeige);
      if (z.vkarte && e) z.vkarte.setView([e.lat, e.lon], 18); }));
  }
  typListe();
}
export function sucheDubletten(v) {
  const out = [];
  // Beim Ändern nur prüfen, wenn Name oder Lage geändert wurden
  if (v.art === "anlagen") return out;
  if (z.original && !aenderungen(v).some(([k]) => k === "name" || k === z.FELD_LAGE.pfad)) return out;
  const s = v.sportstaette, a = s.adresse || {};
  const adresse = normName(`${a.strasse || ""} ${a.hausnummer || ""}`);
  for (const e of z.bestand.eintraege) {
    if (z.original && e === z.original) continue;
    const g = [];
    let punkte = 0;
    const d = z.lage ? abstand(z.lage[0], z.lage[1], e.lat, e.lon) : null;
    const sim = aehnlich(s.name, e.p.name);
    const gleicheKat = s.kategorie && s.kategorie === e.p.kategorie;
    const P = PRUEFUNG();
    if (d !== null && d <= P.nah_m) { g.push(`nur ${Math.round(d)} m entfernt`); punkte += 3; }
    else if (d !== null && d <= P.kategorie_nah_m && gleicheKat) { g.push(`gleiche Kategorie, ${Math.round(d)} m entfernt`); punkte += 2; }
    const nahGenug = d === null ? (a.ort && normName(a.ort) === normName(e.p.ort)) || (a.plz && a.plz === e.p.plz) : d <= P.name_nah_m;
    if (sim >= P.aehnlich && nahGenug) { g.push(sim >= P.gleicher_name ? "gleicher Name" : "sehr ähnlicher Name"); punkte += 2; }
    if (adresse && a.hausnummer && adresse === normName(`${e.p.strasse || ""} ${e.p.hausnummer || ""}`)
        && (!a.plz || a.plz === e.p.plz)) { g.push("gleiche Adresse"); punkte += 2; }
    if (punkte) out.push({ e, gruende: g, punkte, d: d ?? 1e9 });
  }
  return out.sort((a, b) => b.punkte - a.punkte || a.d - b.d).slice(0, 6);
}
// Geänderte Felder: [[Pfad, alter Text, neuer Text]]
export function aenderungen(v) {
  if (!z.original) return [];
  const alt = ausEintrag(z.original), out = [];
  // Vergleichstext: Listen von Objekten und dicts (Energieträger, Verbräuche, Funktionsräume)
  // stabil als JSON (Objekt-Schlüssel sortiert); einfache Listen sortiert, Skalare als Text.
  const stabil = x => JSON.stringify(x, (_, v) => (v && typeof v === "object" && !Array.isArray(v)
    ? Object.fromEntries(Object.keys(v).sort().map(k => [k, v[k]])) : v));
  const text = x => {
    if (x == null) return "";
    if (Array.isArray(x)) return !x.length ? ""
      : x.some(y => y && typeof y === "object") ? stabil(x) : [...x].sort().join(", ");
    if (typeof x === "object") return Object.keys(x).length ? stabil(x) : "";
    return String(x);
  };
  if (v.art === "anlagen") {
    const a = anlagenAenderung(v.anlagenliste);
    return a.length ? [["anlagen", "", a.join("\n")]] : [];
  }
  for (const f of z.FELDER) {
    if (f.p.widget === "karte") {
      const d = z.lage ? abstand(z.lage[0], z.lage[1], alt.lage.lat, alt.lage.lon) : 0;
      if (d > 5) out.push([f.pfad, "", `um ${Math.round(d)} m verschoben`]);
      continue;
    }
    const ta = text(hole(alt, f.pfad)), tn = text(hole(v.sportstaette, f.pfad));
    if (ta.trim() !== tn.trim()) out.push([f.pfad, ta, tn]);
  }
  const a = anlagenAenderung(v.anlagenliste);
  if (a.length) out.push(["anlagen", "", a.join("\n")]);
  if (v.neuer_sportkomplex) out.push(["neuer_sportkomplex", "", komplexText(v)]);
  return out;
}
export function zeigeFehlerliste(liste) {
  const box = z.el.querySelector("#v-fehler");
  box.hidden = !liste.length;
  box.innerHTML = liste.length ? "<b>Bitte noch ergänzen:</b><ul>" + liste.map(f => `<li>${esc(f)}</li>`).join("") + "</ul>" : "";
  if (liste.length) box.scrollIntoView({ behavior: "smooth", block: "center" });
}
// Alle Verstöße gegen die Regeln des Datenmodells
export function regelVerstoesse(v) {
  const fehler = [];
  if (v.art !== "anlagen") {
    // nur Felder, die das Formular zeigt (übrige Angaben eines Eintrags bleiben, wie sie sind)
    const imFormular = feld => z.FELDER.some(f => feld === f.pfad || feld.startsWith(`${f.pfad}.`));
    if (!v.sportstaette.lage && z.FELD_LAGE.pflicht) {
      fehler.push(`${z.FELD_LAGE.p.title}: in der Karte auf die Sportstätte klicken`);
    }
    fehler.push(...objektFehler("Sportstaette", v.sportstaette)
      .filter(f => imFormular(f.feld) && f.feld !== z.FELD_LAGE.pfad).map(f => f.text));
  }
  for (const a of v.anlagenliste.filter(x => !x.entfernt)) {
    fehler.push(...objektFehler("Sportanlage", anlageModell(a), `Sportanlage „${a.typ || "?"}“: `).map(f => f.text));
  }
  return [...new Set(fehler)];
}
// Der Vorschlag nach dem Modell „Vorschlag“ (modell/)
// Neu: alle Anlagen; beim Ändern nur neue und geänderte (die übrigen bleiben, wie sie sind).
// Ändern sich nur Anlagen, geht der Vorschlag ohne die Angaben der Sportstätte (art anlagen).
// tests/vorschlag_faelle.json: dieselben Fälle übernimmt pflege/vorschlaege.py in den Bestand.
export function vorschlagDaten(v, geaendert, geprueft) {
  const nurAnlagen = v.art === "aenderung" && !geaendert.length && !v.neuer_sportkomplex;
  const d = { version: 1, art: nurAnlagen ? "anlagen" : v.art };
  if (z.original) d.sportstaette_id = z.original.p.id;
  if (!nurAnlagen) d.sportstaette = ohneLeere(v.sportstaette);
  const liste = v.anlagenliste.filter(a => !a.entfernt && a.typ && (v.art === "neu" || !a.id || anlageGeaendert(a)));
  const weg = v.anlagenliste.filter(a => a.entfernt && a.id).map(a => a.id);
  if (v.art === "neu" || liste.length || weg.length) {
    d.anlagen = liste.flatMap(a => Array.from({ length: a.id ? 1 : a.n }, () => anlageModell(a)));
  }
  if (weg.length) d.entfernte_anlagen = weg;
  const felder = Object.fromEntries(liste.filter(a => a.id).map(a => [a.id, anlageModellFelder(a)]));
  if (v.art !== "neu" && Object.keys(felder).length) d.anlagen_geaendert = felder;
  if (v.neuer_sportkomplex) { d.neuer_sportkomplex = v.neuer_sportkomplex; d.sportstaetten = [...z.nkStaetten]; }
  if (geaendert.length) d.geaendert = geaendert;
  if (z.ars) d.gemeinde = z.ars;
  if (geprueft.length) d.dubletten_geprueft = geprueft;
  return d;
}
