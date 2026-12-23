// Datenmodell → Attribute: alle Merkmale je Klasse als Tabelle, dazu die Felder je Anlagentyp
// und die Auswahllisten. Tabellen: tabellen.js.
import { esc } from "../../lib/text.js";
import { navigation, suchleiste, verdrahte } from "./gemeinsam.js";
import { klassenHtml, listenHtml, PLATZHALTER, tabelle, zieleVon } from "./tabellen.js";

export function attribute(el, d) {
  const ziele = [...zieleVon(d.klassen), ["dm-merkmale", "Felder je Anlagentyp"], ["dm-listen", "Auswahllisten"]];
  el.innerHTML = `<h2>Attribute</h2><p class="dm-text">Alle Merkmale mit Typ und Regeln.</p><ul class="dm-text">`
    + `<li><b>Pflicht:</b> Jeder Datensatz dieser Klasse braucht den Wert, sonst ist er ungültig. Das gilt nur innerhalb der Klasse: `
    + `Ein Jahresverbrauch braucht eine Menge, eine Sportstätte aber keinen Jahresverbrauch. Die ID steht ohne „ja“, weil ein neuer Datensatz noch keine hat; `
    + `in den gespeicherten Daten ist sie Pflicht.</li>`
    + `<li><b>Nur für bestimmte Typen:</b> Das Formular zeigt das Feld nur dort. Es darf auch dann leer bleiben.</li>`
    + `<li><b>Hinweis:</b> Eine Prüfung, die nur auf Auffälliges aufmerksam macht.</li></ul>`
    + `<p class="dm-text">Angaben ohne Wert fehlen in den Daten ganz.</p>`
    + `<div class="dm-rahmen">${navigation(ziele)}<div>${suchleiste(ziele, PLATZHALTER)}`
    + klassenHtml(d.klassen, d.listen)
    + `<section id="dm-merkmale" data-abschnitt><h3>Felder je Anlagentyp</h3><p class="dm-text">Felder, die hier nicht stehen, gelten für alle Typen.</p>`
    + tabelle(["Anlagentypen", "Felder"], d.merkmale.map(m => `<tr data-such="${esc(`${m.typen} ${m.felder.join(" ")}`.toLowerCase())}">`
      + `<td>${esc(m.typen)}</td><td>${esc(m.felder.join(", ")) || "–"}</td></tr>`).join(""))
    + (d.ohne_merkmale.length ? `<p class="dm-text">Ohne eigene Liste – hier sind alle Felder möglich: ${esc(d.ohne_merkmale.join(", "))}.</p>` : "")
    + `</section>${listenHtml(d.listen, "dm-listen")}</div></div>`;
  return verdrahte(el);
}
