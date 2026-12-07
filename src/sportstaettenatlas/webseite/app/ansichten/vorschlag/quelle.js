// Befund zu einem Eintrag einer Datenquelle (Vorschlag „quelle“). Welche Befunde es je Quelle
// gibt und welcher eine Sportstätte nennt bzw. eine Lage setzt, steht im Modell (schema.json:
// atlas.quellen, aus modell.QUELLEN); hier nur die Texte.
// - ALKIS: keine Sportstätte (auch: falscher Typ), gibt es nicht mehr, gehört zu einer Sportstätte
//   des Atlas. Übergeben werden Befund und Bezugspunkt (Lage der ALKIS-Sportstätte); der nächste
//   Abgleich wendet ihn an (bis 100 m um den Punkt).
// - Schulen: Ausnahmen von „Sportstätte im Umkreis“ – keine eigene Sportstätte, nutzt eine (weiter
//   entfernte) Sportstätte, Lage korrigiert (in der Karte gesetzt). Übergeben wird die Schulnummer.
// Beim Übernehmen kommt eine Zeile nach daten/abgleich/<quelle>.csv. Erreichbar über die Links
// in Karte und Liste des Datenabgleichs („Befund zu ALKIS melden“, „Ausnahme melden“).
import { z } from "./zustand.js";
import { F } from "./formular.js";
import { setzeLage } from "./karte.js";
import { staettenSuche } from "./neue_objekte.js";
import { planePruefung } from "./pruefung.js";
import { sende } from "./senden.js";
import { ATLAS } from "../../daten/schema.js";
import { esc, verbinde } from "../../lib/text.js";

const modellQuelle = q => ((ATLAS().quellen || {})[q] || { befunde: [] });
// je Quelle: Name, Überschrift, Erklärung je Befund
const TEXTE = {
  alkis: { name: "ALKIS", titel: "Befund zu ALKIS melden", art: "Befund zu ALKIS",
    satz: (name, b, ziel) => (ziel ? `ALKIS-Fläche „${name}“ gehört zur Sportstätte „${ziel}“ im Atlas.`
      : b === modellQuelle("alkis").offen ? `ALKIS-Fläche „${name}“: unklar, ob es eine Sportstätte ist.`
        : `ALKIS-Fläche „${name}“ als Fehler in ALKIS melden: ${b}.`), erklaerung: {
    "keine Sportstätte": "Die Fläche ist keine Sportstätte, oder ALKIS führt sie unter einem falschen Typ.",
    "gibt es nicht mehr": "Die Sportstätte gab es, sie ist aber abgerissen oder aufgegeben.",
    "gehört zu Sportstätte": "Die Sportstätte steht im Atlas, nur weiter weg oder unter anderem Namen.",
    "unklar": "Geprüft, aber nicht eindeutig zu sagen, ob es eine Sportstätte ist (z. B. Schulhof, Gelände nicht einsehbar)." } },
  schulen: { name: "Schuldatenbank", titel: "Ausnahme für eine Schule melden", art: "Ausnahme Schule",
    satz: (name, b, ziel) => (ziel ? `Ausnahme für die Schule „${name}“: nutzt die Sportstätte „${ziel}“.`
      : `Ausnahme für die Schule „${name}“: ${b}.`), erklaerung: {
    "keine eigene Sportstätte": "Die Schule hat keine eigene Sportstätte (z. B. Sport findet anderswo oder gar nicht statt).",
    "nutzt Sportstätte": "Die Schule nutzt eine Sportstätte, die weiter entfernt liegt.",
    "Lage korrigiert": "Die Schule liegt woanders – bitte in der Karte die richtige Lage setzen." } },
};
const quelle = () => (z.quelle && z.quelle.quelle) || "alkis";
const info = () => TEXTE[quelle()] || { name: quelle(), titel: "Befund melden", art: "Befund", erklaerung: {},
  satz: (name, b, ziel) => `Befund zu „${name}“: ${b}${ziel ? ` – „${ziel}“` : ""}.` };
const istZuordnung = b => !!b && b === modellQuelle(quelle()).zuordnung;
const istLage = b => !!b && b === modellQuelle(quelle()).lage;

export function teilHtml() {
  return `<fieldset id="v-teil-quelle" hidden><legend id="v-quelle-titel">Befund zu einer Datenquelle</legend>
    <div id="v-quelle-eintrag"></div>
    <div class="radios" id="v-quelle-befunde"></div>
    <div id="v-quelle-ziel-teil" hidden><span class="chips-titel">Sportstätte im Atlas *</span>
      <div id="v-quelle-ziel"></div>
      <input type="search" id="v-quelle-suche" placeholder="Name, Ort oder ID der Sportstätte im Atlas"
        aria-label="Sportstätte im Atlas suchen"><ul id="v-quelle-treffer" class="treffer"></ul></div>
    <p class="hinweis" id="v-quelle-lage-hinweis" hidden>Klick in die Karte rechts setzt die richtige Lage der
      Schule, die Markierung lässt sich verschieben.</p>
    <p class="hinweis">Übergeben wird nur der Befund. Der Atlas selbst ändert sich nicht; der nächste Abgleich
      berücksichtigt ihn.</p></fieldset>`;
}
export function starte() {
  z.quelle = null; z.quelleZiel = null;
  z.el.querySelector("#v-quelle-befunde").addEventListener("change", () => {
    if (istLage(befund()) && !z.lage && z.quelle.lat != null) setzeLage(z.quelle.lat, z.quelle.lon, true);
    zeigeQuelle(); planePruefung();
  });
  staettenSuche(z.el.querySelector("#v-quelle-suche"), z.el.querySelector("#v-quelle-treffer"),
    () => false, id => { z.quelleZiel = id; zeigeQuelle(); planePruefung(); });
  z.el.querySelector("#v-quelle-ziel").addEventListener("click", ev => {
    if (ev.target.closest("[data-quelle-ziel-weg]")) { z.quelleZiel = null; zeigeQuelle(); planePruefung(); }
  });
}
// Eintrag der Quelle wählen: { quelle: "alkis" | "schulen", eintrag (Schulnummer), name, typ,
// adresse, lat, lon }
export function waehleQuelle(eintrag) {
  z.quelle = eintrag; z.quelleZiel = null;
  const q = info();
  z.el.querySelector("#v-quelle-titel").textContent = q.titel;
  z.el.querySelector("#v-quelle-befunde").innerHTML = modellQuelle(eintrag.quelle).befunde.map(b =>
    `<label><input type="radio" name="quelle-befund" value="${esc(b)}"> <b>${esc(b)}</b> `
    + `<span class="hinweis">${esc(q.erklaerung[b] || "")}</span></label>`).join("");
  zeigeQuelle();
}
const befund = () => (z.form && z.form.querySelector('[name="quelle-befund"]:checked') || {}).value || "";
const zielName = id => { const e = z.NACH_ID.get(id); return e ? e.p.name || e.kat : id; };
const zahl6 = x => Number(Number(x).toFixed(6));
export function zeigeQuelle() {
  const teil = z.el && z.el.querySelector("#v-teil-quelle");
  if (!teil) return;
  const art = F("art").value;
  teil.hidden = art !== "quelle";
  z.el.querySelector("#v-art-quelle").hidden = art !== "quelle";
  if (art !== "quelle") return;
  const q = z.quelle, b = befund();
  z.el.querySelector("#v-quelle-eintrag").innerHTML = q ? `<table class="info"><tr><td>Quelle</td><td>${esc(info().name)}</td></tr>`
    + (q.eintrag ? `<tr><td>Schulnummer</td><td>${esc(q.eintrag)}</td></tr>` : "")
    + `<tr><td>Name</td><td>${esc(q.name || "–")}</td></tr><tr><td>Art</td><td>${esc(q.typ || "–")}</td></tr>`
    + (q.adresse ? `<tr><td>Adresse</td><td>${esc(q.adresse)}</td></tr>` : "")
    + (q.lat != null ? `<tr><td>Lage</td><td>${Number(q.lat).toFixed(5)}, ${Number(q.lon).toFixed(5)}</td></tr>` : "")
    + `</table>` : `<p class="hinweis">Bitte im Datenabgleich einen Eintrag wählen.</p>`;
  z.el.querySelector("#v-quelle-ziel-teil").hidden = !q || !istZuordnung(b);
  const lage = !!q && istLage(b);
  z.el.querySelector("#v-quelle-lage-hinweis").hidden = !lage;
  const karteTeil = z.el.querySelector("#v-karte-teil");
  if (lage && karteTeil.hidden) { karteTeil.hidden = false; if (z.vkarte) z.vkarte.invalidateSize(); }
  else if (!lage) karteTeil.hidden = true;
  const e = z.quelleZiel && z.NACH_ID.get(z.quelleZiel);
  z.el.querySelector("#v-quelle-ziel").innerHTML = e ? `<span class="chip-s">${esc(zielName(z.quelleZiel))}`
    + ` <small>${esc(verbinde([e.p.kategorie, e.p.adresse]))}</small>`
    + `<button type="button" data-quelle-ziel-weg aria-label="andere wählen">×</button></span>` : "";
}
export function quelleDaten() {
  const q = z.quelle, b = befund();
  if (!q) return null;
  const d = { version: 1, art: "quelle", quelle: q.quelle, befund: b };
  if (q.eintrag) d.eintrag = q.eintrag;
  if (!modellQuelle(q.quelle).eintrag) d.bezugspunkt = { lat: zahl6(q.lat), lon: zahl6(q.lon) };  // Befund am Bezugspunkt
  else if (istLage(b) && z.lage) d.bezugspunkt = { lat: zahl6(z.lage[0]), lon: zahl6(z.lage[1]) };
  if (istZuordnung(b) && z.quelleZiel) d.sportstaette_id = z.quelleZiel;
  return d;
}
export function quelleFehler() {
  if (!z.quelle) return ["Welcher Eintrag? Bitte im Datenabgleich wählen"];
  const b = befund();
  if (!b) return ["Befund: bitte wählen"];
  if (istZuordnung(b) && !z.quelleZiel) return [`${b}: bitte die Sportstätte im Atlas wählen`];
  if (istLage(b) && !z.lage) return ["Lage: bitte in der Karte die richtige Lage der Schule setzen"];
  return [];
}
// Knoten für die Änderungsliste (aenderungsliste.js), mit eigenem Satz für den Prüfschritt
export function quelleBaum() {
  const q = z.quelle, b = befund();
  if (!q) return [];
  const zeilen = b ? [{ titel: "Befund", neu: b }] : [];
  const ziel = istZuordnung(b) && z.quelleZiel ? zielName(z.quelleZiel) : "";
  if (ziel) zeilen.push({ titel: "Sportstätte im Atlas", neu: ziel });
  if (istLage(b) && z.lage) zeilen.push({ titel: "Lage", neu: `${z.lage[0].toFixed(5)}, ${z.lage[1].toFixed(5)}` });
  const name = q.name || q.typ || "Eintrag";
  return [{ z: "+", art: info().art, name, zeilen, kinder: [], satz: b ? info().satz(name, b, ziel) : "" }];
}
export const weiterQuelle = v => sende(quelleDaten() || {}, v, quelleFehler());
