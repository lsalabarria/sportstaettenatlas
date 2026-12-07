// Befund zu einem Eintrag einer Datenquelle (Vorschlag „quelle“, bisher nur ALKIS): Was stimmt
// an der ALKIS-Sportstätte nicht – keine Sportstätte (auch: falscher Typ), gibt es nicht mehr –
// oder zu welcher Sportstätte des Atlas gehört sie. Übergeben werden nur der Befund und der
// Bezugspunkt (Lage der ALKIS-Sportstätte); beim Übernehmen kommt eine Zeile nach
// daten/abgleich/alkis.csv, und der nächste Abgleich wendet sie an (bis 100 m um den Punkt).
// Erreichbar nur über „Als Fehler in ALKIS melden“ in Karte und Liste des Datenabgleichs.
import { z } from "./zustand.js";
import { F } from "./formular.js";
import { staettenSuche } from "./neue_objekte.js";
import { planePruefung } from "./pruefung.js";
import { sende } from "./senden.js";
import { modellFelder } from "../../daten/schema.js";
import { esc, verbinde } from "../../lib/text.js";

const QUELLEN = { alkis: "ALKIS" };
const feld = k => (modellFelder("Vorschlag").find(([x]) => x === k) || []);
export const BEFUNDE = () => (feld("befund")[3] || {}).enum || [];
export const ZUORDNUNG = () => BEFUNDE()[2];  // wie modell.BEFUNDE
const ERKLAERUNG = {  // nach der Reihenfolge in modell.BEFUNDE
  0: "Die Fläche ist keine Sportstätte, oder ALKIS führt sie unter einem falschen Typ.",
  1: "Die Sportstätte gab es, sie ist aber abgerissen oder aufgegeben.",
  2: "Die Sportstätte steht im Atlas, nur weiter weg oder unter anderem Namen.",
};

export function teilHtml() {
  return `<fieldset id="v-teil-quelle" hidden><legend>Befund zu einer Datenquelle</legend>
    <div id="v-quelle-eintrag"></div>
    <div class="radios" id="v-quelle-befunde">` + BEFUNDE().map((b, i) => `<label><input type="radio" name="quelle-befund" `
      + `value="${esc(b)}"> <b>${esc(b)}</b> <span class="hinweis">${esc(ERKLAERUNG[i] || "")}</span></label>`).join("")
    + `</div>
    <div id="v-quelle-ziel-teil" hidden><span class="chips-titel">Sportstätte im Atlas *</span>
      <div id="v-quelle-ziel"></div>
      <input type="search" id="v-quelle-suche" placeholder="Name, Ort oder ID der Sportstätte im Atlas"
        aria-label="Sportstätte im Atlas suchen"><ul id="v-quelle-treffer" class="treffer"></ul></div>
    <p class="hinweis">Übergeben werden nur der Befund und die Lage der Fläche. Der Atlas selbst ändert sich nicht;
      der nächste Abgleich zeigt die Fläche dann als Fehler in ALKIS bzw. als bestätigt.</p></fieldset>`;
}
export function starte() {
  z.quelle = null; z.quelleZiel = null;
  z.el.querySelector("#v-quelle-befunde").addEventListener("change", () => { zeigeQuelle(); planePruefung(); });
  staettenSuche(z.el.querySelector("#v-quelle-suche"), z.el.querySelector("#v-quelle-treffer"),
    () => false, id => { z.quelleZiel = id; zeigeQuelle(); planePruefung(); });
  z.el.querySelector("#v-quelle-ziel").addEventListener("click", ev => {
    if (ev.target.closest("[data-quelle-ziel-weg]")) { z.quelleZiel = null; zeigeQuelle(); planePruefung(); }
  });
}
// Eintrag der Quelle wählen: { quelle: "alkis", name, typ, adresse, lat, lon }
export function waehleQuelle(eintrag) {
  z.quelle = eintrag; z.quelleZiel = null;
  z.form.querySelectorAll('[name="quelle-befund"]').forEach(i => { i.checked = false; });
  zeigeQuelle();
}
const befund = () => (z.form && z.form.querySelector('[name="quelle-befund"]:checked') || {}).value || "";
const zielName = id => { const e = z.NACH_ID.get(id); return e ? e.p.name || e.kat : id; };
export function zeigeQuelle() {
  const teil = z.el && z.el.querySelector("#v-teil-quelle");
  if (!teil) return;
  const art = F("art").value;
  teil.hidden = art !== "quelle";
  z.el.querySelector("#v-art-quelle").hidden = art !== "quelle";
  if (art !== "quelle") return;
  const q = z.quelle;
  z.el.querySelector("#v-quelle-eintrag").innerHTML = q ? `<table class="info"><tr><td>Quelle</td><td>${esc(QUELLEN[q.quelle] || q.quelle)}</td></tr>`
    + `<tr><td>Name</td><td>${esc(q.name || "–")}</td></tr><tr><td>Typ</td><td>${esc(q.typ || "–")}</td></tr>`
    + (q.adresse ? `<tr><td>Adresse</td><td>${esc(q.adresse)}</td></tr>` : "")
    + `<tr><td>Lage</td><td>${q.lat.toFixed(5)}, ${q.lon.toFixed(5)}</td></tr></table>`
    : `<p class="hinweis">Bitte im Datenabgleich bei einer Fläche „Als Fehler in ALKIS melden“ wählen.</p>`;
  const zuordnung = befund() === ZUORDNUNG();
  z.el.querySelector("#v-quelle-ziel-teil").hidden = !zuordnung;
  const e = z.quelleZiel && z.NACH_ID.get(z.quelleZiel);
  z.el.querySelector("#v-quelle-ziel").innerHTML = e ? `<span class="chip-s">${esc(zielName(z.quelleZiel))}`
    + ` <small>${esc(verbinde([e.p.kategorie, e.p.adresse]))}</small>`
    + `<button type="button" data-quelle-ziel-weg aria-label="andere wählen">×</button></span>` : "";
}
export function quelleDaten() {
  const q = z.quelle, b = befund();
  if (!q) return null;
  const d = { version: 1, art: "quelle", quelle: q.quelle, befund: b,
    bezugspunkt: { lat: Number(q.lat.toFixed(6)), lon: Number(q.lon.toFixed(6)) } };
  if (b === ZUORDNUNG() && z.quelleZiel) d.sportstaette_id = z.quelleZiel;
  return d;
}
export function quelleFehler() {
  if (!z.quelle) return ["Welche Fläche? Bitte im Datenabgleich „Als Fehler in ALKIS melden“ wählen"];
  const b = befund();
  if (!b) return ["Befund: bitte wählen"];
  if (b === ZUORDNUNG() && !z.quelleZiel) return ["Gehört zu Sportstätte: bitte die Sportstätte im Atlas wählen"];
  return [];
}
// Knoten für die Änderungsliste (aenderungsliste.js)
export function quelleBaum() {
  const q = z.quelle, b = befund();
  if (!q) return [];
  const zeilen = b ? [{ titel: "Befund", neu: b }] : [];
  if (b === ZUORDNUNG() && z.quelleZiel) zeilen.push({ titel: "Sportstätte im Atlas", neu: zielName(z.quelleZiel) });
  const name = q.name || q.typ || "Fläche";
  return [{ z: "+", art: `Befund zu ${QUELLEN[q.quelle] || q.quelle}`, name, zeilen, kinder: [],
    satz: !b ? "" : b === ZUORDNUNG() ? `${QUELLEN[q.quelle]}-Fläche „${name}“ gehört zur Sportstätte „${zeilen[1] ? zeilen[1].neu : "?"}“ im Atlas.`
      : `${QUELLEN[q.quelle]}-Fläche „${name}“ als Fehler in ${QUELLEN[q.quelle]} melden: ${b}.` }];
}
export const weiterQuelle = v => sende(quelleDaten() || {}, v, quelleFehler());
