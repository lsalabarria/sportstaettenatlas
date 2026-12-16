// Eine vorhandene Sportstätte löschen (Vorschlag „aenderung“ mit loeschen): Grund aus dem Modell
// (Vorschlag.loeschgrund), bei einer Doppelung die Sportstätte, die bleibt. Beim Übernehmen
// verschwindet sie mit ihren Sportanlagen (protokolliert in daten/entfernt.csv); mit „abgerissen
// oder aufgegeben“ kommt sie stattdessen nach daten/stillgelegt/ (pflege/vorschlaege.py).
import { z } from "./zustand.js";
import { zeigeTeile } from "./anlagen.js";
import { F } from "./formular.js";
import { staettenSuche } from "./neue_objekte.js";
import { planePruefung } from "./pruefung.js";
import { modellFelder } from "../../daten/schema.js";
import { esc, verbinde } from "../../lib/text.js";

const feld = k => (modellFelder("Vorschlag").find(([x]) => x === k) || []);
export const GRUENDE = () => (feld("loeschgrund")[3] || {}).enum || [];
export const DOPPELUNG = () => GRUENDE()[1];  // wie modell.LOESCHGRUENDE

export function teilHtml() {
  return `<fieldset id="v-teil-weg" hidden><legend>Sportstätte löschen</legend>
    <label class="bestaetigen"><input type="checkbox" name="st-loeschen"> Diese Sportstätte gibt es nicht (mehr) –
      mit ihren Sportanlagen löschen</label>
    <div id="v-weg-angaben" hidden>
      <label class="feld"><span>${esc(feld("loeschgrund")[1]?.title || "Grund")} *</span>
        <select name="st-loeschgrund"><option value="">bitte wählen</option>`
    + GRUENDE().map(g => `<option>${esc(g)}</option>`).join("") + `</select></label>
      <div id="v-weg-doppelung" hidden><span class="chips-titel">Die Sportstätte, die bleibt *</span>
        <div id="v-weg-ziel"></div>
        <input type="search" id="v-weg-suche" placeholder="Name, Ort oder ID der Sportstätte, die bleibt"
          aria-label="Sportstätte suchen, die bleibt"><ul id="v-weg-treffer" class="treffer"></ul></div>
      <p class="hinweis">Beim Übernehmen wird die Sportstätte mit ihren Sportanlagen entfernt; Stützpunkte nennen
        sie dann nicht mehr (bei einer Doppelung stattdessen die, die bleibt).</p>
    </div></fieldset>`;
}
export function starte() {
  z.wegZiel = null;
  z.form.querySelector('[name="st-loeschen"]').addEventListener("change", zeigeTeile);
  F("st-loeschgrund").addEventListener("change", zeigeWeg);
  staettenSuche(z.el.querySelector("#v-weg-suche"), z.el.querySelector("#v-weg-treffer"),
    id => !!z.original && z.original.p.id === id,
    id => { z.wegZiel = id; zeigeWeg(); planePruefung(); });
  z.el.querySelector("#v-weg-ziel").addEventListener("click", ev => {
    if (ev.target.closest("[data-weg-ziel-weg]")) { z.wegZiel = null; zeigeWeg(); planePruefung(); }
  });
}
// Werte: { grund, doppelung_von } oder null (nicht löschen)
export function wegWerte() {
  const cb = F("st-loeschen");
  if (!cb || !cb.checked || !z.original || z.unter || F("art").value !== "aenderung") return null;
  const grund = F("st-loeschgrund").value;
  return { grund, doppelung_von: grund === DOPPELUNG() ? z.wegZiel : null };
}
export function wegFehler(w) {
  const out = [];
  if (!w.grund) out.push("Grund des Löschens: bitte wählen");
  else if (w.grund === DOPPELUNG() && !w.doppelung_von) out.push("Doppelung: bitte die Sportstätte wählen, die bleibt");
  return out;
}
export function wegDaten(w) {
  const d = { version: 1, art: "aenderung", sportstaette_id: z.original.p.id, loeschen: true, loeschgrund: w.grund };
  if (w.doppelung_von) d.doppelung_von = w.doppelung_von;
  return d;
}
export const wegZielName = id => { const e = z.NACH_ID.get(id); return e ? e.p.name || e.kat : id; };
// Teil zeigen bzw. verbergen; beim Löschen die Angaben und Sportanlagen ausblenden
export function zeigeWeg() {
  const teil = z.el.querySelector("#v-teil-weg");
  if (!teil) return;
  teil.hidden = !(F("art").value === "aenderung" && z.original && !z.unter);
  const w = wegWerte();
  z.el.querySelector("#v-weg-angaben").hidden = !w;
  z.el.querySelector("#v-weg-doppelung").hidden = !w || w.grund !== DOPPELUNG();
  const e = z.wegZiel && z.NACH_ID.get(z.wegZiel);
  z.el.querySelector("#v-weg-ziel").innerHTML = e ? `<span class="chip-s">${esc(wegZielName(z.wegZiel))}`
    + ` <small>${esc(verbinde([e.p.kategorie, e.p.adresse]))}</small>`
    + `<button type="button" data-weg-ziel-weg aria-label="andere wählen">×</button></span>` : "";
  if (w) {
    z.el.querySelector("#v-teil-staette").hidden = true;
    z.el.querySelector("#v-teil-anlagen").hidden = true;
    z.el.querySelector("#v-dubletten").hidden = true;
  }
}
