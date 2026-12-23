// Tabellen der Klassen und Auswahllisten für die Unterreiter Attribute und Vorschläge.
import { esc } from "../../lib/text.js";

const link = (ziel, text, titel = "") => `<a href="#" data-ziel="${esc(ziel)}"${titel ? ` title="${esc(titel)}"` : ""}>${esc(text)}</a>`;
export const tabelle = (kopf, zeilen) => `<div class="dm-tabelle"><table class="tabelle"><thead><tr>`
  + `${kopf.map(t => `<th>${t}</th>`).join("")}</tr></thead><tbody>${zeilen}</tbody></table></div>`;

// Tabellen der Klassen; ein Typ aus `listen` verweist auf seine Auswahlliste, sonst
// auf seine Klasse
export function klassenHtml(klassen, auswahl) {
  const listen = new Set(auswahl.map(l => l.name));
  const zeile = (k, f) => {
    const regeln = f.regeln.map(esc);
    if (f.nur_typen) regeln.push(link("dm-merkmale", "nur für bestimmte Typen", f.nur_typen));
    if (f.nur_kategorien) regeln.push(`nur bei ${esc(f.nur_kategorien)}`);
    const such = [k.titel, f.name, f.titel, f.typ, f.beschreibung, ...f.regeln].join(" ").toLowerCase();
    return `<tr data-such="${esc(such)}"><td><code>${esc(f.name)}</code></td><td>${esc(f.titel)}</td>`
      + `<td>${f.ziel ? link(`dm-${listen.has(f.ziel) ? "liste" : "klasse"}-${f.ziel}`, f.typ) : esc(f.typ)}</td>`
      + `<td>${f.pflicht ? "ja" : ""}</td><td>${regeln.join("; ")}</td><td>${esc(f.beschreibung)}</td></tr>`;
  };
  return klassen.map(k => `<section id="dm-klasse-${esc(k.name)}" data-abschnitt><h3>${esc(k.titel)}</h3>`
    + (k.beschreibung ? `<p class="dm-text">${esc(k.beschreibung)}</p>` : "")
    + (k.ablage ? `<p class="dm-text klein">${esc(k.ablage)}</p>` : "")
    + tabelle(["Feld", "Bezeichnung", "Typ", "Pflicht", "Regeln", "Beschreibung"], k.felder.map(f => zeile(k, f)).join(""))
    + (k.beispiel ? `<details><summary>Beispiel</summary><pre>${esc(JSON.stringify(k.beispiel, null, 2))}</pre></details>` : "")
    + `</section>`).join("");
}
export const listenHtml = (listen, id) => `<section id="${id}" data-abschnitt><h3>Auswahllisten</h3>`
  + tabelle(["Liste", "Werte"], listen.map(l => `<tr id="dm-liste-${esc(l.name)}" data-such="${esc(`${l.titel} ${l.werte.join(" ")}`.toLowerCase())}">`
    + `<td>${esc(l.titel)}</td><td>${l.werte.map(w => esc(w)).join(" · ")}</td></tr>`).join("")) + `</section>`;
export const zieleVon = klassen => klassen.map(k => [`dm-klasse-${k.name}`, k.titel]);
export const PLATZHALTER = "Suchen: Feld, Bezeichnung, Beschreibung …";
