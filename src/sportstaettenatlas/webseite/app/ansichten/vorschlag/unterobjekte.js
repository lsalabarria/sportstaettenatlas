// Felder, die aus Unterobjekten bestehen: der Zähler (dict, Anzahl je Wert, z. B.
// Funktionsräume) und die Objektliste (list von Objekten, z. B. Energieträger, Verbräuche,
// Sanierungen, Förderungen). Rendern, Lesen und Füllen für die Sportstätte; die Objektliste
// einer Sportanlage (anlageListe…) hält ihren Wert zusätzlich als Text in einem versteckten
// Feld, wie alle Angaben einer Anlage (anlagen.js).
import { z } from "./zustand.js";
import { istZahl } from "./formular.js";
import { zahlAus } from "./anlagen.js";
import { planePruefung } from "./pruefung.js";
import { modellFelder } from "../../daten/schema.js";
import { esc, leer } from "../../lib/text.js";

// --- Zähler: Anzahl je Wert eines Auswahltyps (dict[Wert, Anzahl]) ---
export function zaehlerEingabe(f) {
  const { pfad, p, t } = f;
  const titel = esc(p.title || pfad) + (p.description ? ` <span class="hinweis">(${esc(p.description)})</span>` : "");
  return `<div class="zaehler-feld" data-feld="${esc(pfad)}"><span class="chips-titel">${titel}</span><div class="zaehler">`
    + (t.propertyNames.enum || []).map(w => `<label><span>${esc(w)}</span>`
      + `<input type="number" min="0" step="1" data-wert="${esc(w)}" aria-label="${esc(w)}"></label>`).join("")
    + `</div></div>`;
}

const zaehlerEl = f => z.form.querySelector(`.zaehler-feld[data-feld="${f.pfad}"]`);

export function leseZaehler(f) {
  const el = zaehlerEl(f), out = {};
  if (el) {
    for (const i of el.querySelectorAll("[data-wert]")) {
      const n = parseInt(i.value, 10);
      if (Number.isFinite(n) && n > 0) out[i.dataset.wert] = n;
    }
  }
  return out;
}

export function fuelleZaehler(f, w) {
  const el = zaehlerEl(f);
  if (!el) return;
  const werte = w && typeof w === "object" ? w : {};
  for (const i of el.querySelectorAll("[data-wert]")) i.value = werte[i.dataset.wert] || "";
}

// --- Objektliste: eine Zeile je Objekt, Felder aus dem Modell des Listentyps ---
const itemModell = f => (f.t.items.$ref || "").split("/").pop();
const itemFelder = f => modellFelder(itemModell(f))
  .filter(([, p]) => p.formular !== false)
  .map(([k, p, pflicht, t]) => ({ k, p, pflicht, t }));
const zeilenEl = f => z.form.querySelector(`.objektliste[data-feld="${f.pfad}"] .ol-zeilen`);
const itemFelderAus = d => modellFelder((d.t.items.$ref || "").split("/").pop())
  .filter(([, p]) => p.formular !== false).map(([k, p, pflicht, t]) => ({ k, p, pflicht, t }));

// Eingabe für ein Feld eines Unterobjekts (nach Typ), Wert vorbelegt
function teilEingabe(d, wert) {
  const { k, p, t } = d;
  const label = esc(p.title || k) + (p.einheit ? ` (${esc(p.einheit)})` : "") + (d.pflicht ? " *" : "");
  const v = leer(wert) ? "" : wert;
  const titel = p.description ? ` title="${esc(p.description)}"` : "";
  if (t.enum) {
    return `<label><span>${label}</span><select data-k="${esc(k)}"${titel}><option value="">${d.pflicht ? "– bitte wählen –" : "nicht bekannt"}</option>`
      + t.enum.map(o => `<option${o === v ? " selected" : ""}>${esc(o)}</option>`).join("") + `</select></label>`;
  }
  if (istZahl(t)) {
    return `<label><span>${label}</span><input data-k="${esc(k)}" type="number" step="${t.type === "integer" ? "1" : "any"}"`
      + (t.minimum !== undefined ? ` min="${t.minimum}"` : "") + (t.maximum !== undefined ? ` max="${t.maximum}"` : "")
      + ` value="${esc(v)}"${titel}></label>`;
  }
  return `<label><span>${label}</span><input data-k="${esc(k)}"${t.maxLength ? ` maxlength="${t.maxLength}"` : ""}`
    + ` value="${esc(v)}"${titel}></label>`;
}

export function objektlisteEingabe(f) {
  const { pfad, p } = f;
  return `<div class="objektliste" data-feld="${esc(pfad)}"><span class="chips-titel">${esc(p.title || pfad)}</span>`
    + `<div class="ol-zeilen"></div>`
    + `<button type="button" class="knopf2 ol-dazu">+ ${esc(p.title || "Eintrag")} hinzufügen</button></div>`;
}

function neueZeile(ziel, felder, obj, geaendert) {
  const zeile = document.createElement("div");
  zeile.className = "ol-zeile";
  zeile.innerHTML = felder.map(d => teilEingabe(d, obj[d.k])).join("")
    + `<button type="button" class="weg" aria-label="Zeile entfernen" title="Zeile entfernen">×</button>`;
  zeile.querySelector(".weg").addEventListener("click", () => { zeile.remove(); geaendert(); });
  ziel.appendChild(zeile);
}

export function objektlisteZeile(f, obj = {}) {
  const ziel = zeilenEl(f);
  if (ziel) neueZeile(ziel, itemFelder(f), obj, planePruefung);
}

export function leseObjektliste(f) {
  return liesZeilen(zeilenEl(f), itemFelder(f));
}

function liesZeilen(ziel, felder) {
  const out = [];
  if (!ziel) return out;
  for (const zeile of ziel.querySelectorAll(".ol-zeile")) {
    const o = {};
    for (const { k, t } of felder) {
      const el = zeile.querySelector(`[data-k="${k}"]`);
      const x = el ? String(el.value || "").trim() : "";
      if (x === "") continue;
      o[k] = istZahl(t) ? zahlAus(x) : x;
    }
    if (Object.keys(o).length) out.push(o);
  }
  return out;
}

export function fuelleObjektliste(f, w) {
  const ziel = zeilenEl(f);
  if (!ziel) return;
  ziel.innerHTML = "";
  for (const obj of Array.isArray(w) ? w : []) objektlisteZeile(f, obj);
}

// Hinzufügen-Knöpfe der Objektlisten verdrahten (einmal beim Aufbau des Formulars)
export function verdrahteObjektlisten() {
  for (const box of z.el.querySelectorAll(".objektliste")) {
    const f = z.FELDER.find(f => f.pfad === box.dataset.feld);
    if (f) box.querySelector(".ol-dazu").addEventListener("click", () => { objektlisteZeile(f); planePruefung(); });
  }
}

// --- Objektliste einer Sportanlage ---
// Als Text: JSON der Einträge, je Eintrag die Felder in der Reihenfolge des Modells ("" = leer);
// so vergleicht die Änderungsliste den alten mit dem neuen Stand
export function anlageListeText(d, liste) {
  const felder = itemFelderAus(d);
  const eintraege = (Array.isArray(liste) ? liste : [])
    .map(o => Object.fromEntries(felder.filter(f => !leer(o[f.k])).map(f => [f.k, o[f.k]])))
    .filter(o => Object.keys(o).length);
  return eintraege.length ? JSON.stringify(eintraege) : "";
}
export function anlageListeEingabe(d, text) {
  const { pfad, p } = d;
  return `<div class="objektliste ol-anlage breit" data-d="${d.i}"${p.description ? ` title="${esc(p.description)}"` : ""}>`
    + `<span class="chips-titel">${esc(p.title || pfad)}</span><div class="ol-zeilen"></div>`
    + `<button type="button" class="knopf2 ol-dazu">+ ${esc(p.title || "Eintrag")} hinzufügen</button>`
    + `<input type="hidden" data-f="${esc(pfad)}" value="${esc(text || "")}"></div>`;
}
// Nach dem Einfügen: Zeilen aus dem versteckten Feld, Hinzufügen und Ändern halten es aktuell
export function verdrahteAnlageListe(box, d) {
  const ziel = box.querySelector(".ol-zeilen"), feld = box.querySelector("input[type=hidden]");
  const felder = itemFelderAus(d);
  const sync = () => { feld.value = anlageListeText(d, liesZeilen(ziel, felder)); planePruefung(); };
  const alt = (() => { try { return feld.value ? JSON.parse(feld.value) : []; } catch { return []; } })();
  for (const o of alt) neueZeile(ziel, felder, o, sync);
  box.querySelector(".ol-dazu").addEventListener("click", () => neueZeile(ziel, felder, {}, sync));
  box.addEventListener("input", sync);
  box.addEventListener("change", sync);
}
