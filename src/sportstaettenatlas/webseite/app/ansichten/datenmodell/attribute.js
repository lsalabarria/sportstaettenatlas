// Datenmodell → Attribute: alle Merkmale je Klasse als Tabelle, dazu die Felder je Anlagentyp
// und die Auswahllisten. Tabellen: tabellen.js.
import { esc } from "../../lib/text.js";
import { navigation, suchleiste, verdrahte } from "./gemeinsam.js";
import { klassenHtml, link, listenHtml, merkmale, PLATZHALTER, tabelle, zieleVon } from "./tabellen.js";

export function attribute(el, d) {
  const m = merkmale(d), typen = Object.fromEntries(d.typen.map(t => [t.schluessel, t.titel]));
  const offen = d.typen.filter(t => !t.felder), typ = t => link(`typ-${t}`, typen[t]);
  const zeile = (links, namen, rechts, felder) => `<tr data-such="${esc(`${namen} ${felder.map(f => m.titel[f]).join(" ")}`.toLowerCase())}">`
    + `<td>${links}</td><td>${rechts}</td></tr>`;
  const ziele = [...zieleVon(d.klassen), ["dm-merkmale", "Merkmale je Anlagentyp"], ["dm-listen", "Auswahllisten"]];
  el.innerHTML = `<h2>Attribute</h2><p class="dm-text">Alle Merkmale mit Typ und Regeln.</p><ul class="dm-text">`
    + `<li><b>Pflicht:</b> Jeder Datensatz dieser Klasse braucht den Wert, sonst ist er ungültig. Das gilt nur innerhalb der Klasse: `
    + `Ein Jahresverbrauch braucht eine Menge, eine Sportstätte aber keinen Jahresverbrauch. Die ID steht ohne „ja“, weil ein neuer Datensatz noch keine hat; `
    + `in den gespeicherten Daten ist sie Pflicht.</li>`
    + `<li><b>Nur bei … Typen:</b> Das Merkmal gibt es nur bei diesen Anlagentypen. Es darf auch dort leer bleiben.</li>`
    + `<li><b>Bool (Ja/Nein):</b> In den Daten steht „ja“ oder „nein“, ohne Wert ist es unbekannt.</li>`
    + `<li><b>Hinweis:</b> Eine Prüfung, die nur auf Auffälliges aufmerksam macht.</li></ul>`
    + `<p class="dm-text">Angaben ohne Wert fehlen in den Daten ganz.</p>`
    + `<div class="dm-rahmen">${navigation(ziele)}<div>${suchleiste(ziele, PLATZHALTER)}`
    + klassenHtml(d.klassen, d.listen)
    + `<section id="dm-merkmale" data-abschnitt><h3>Merkmale je Anlagentyp</h3><p class="dm-text">Zusätzlich zu den allgemeinen Merkmalen.</p>`
    + tabelle(["Anlagentypen", "Merkmale"], [
      zeile("alle (allgemein)", "alle", m.links(m.allgemein), m.allgemein),
      ...d.merkmale.map(g => zeile(g.typen.map(typ).join(", "), g.typen.map(t => typen[t]).join(" "),
        m.links(g.felder) || "keine weiteren", g.felder)),
      offen.length ? zeile(offen.map(t => typ(t.schluessel)).join(", "), offen.map(t => t.titel).join(" "), "noch nicht festgelegt, alle möglich", []) : "",
    ].join(""))
    + `</section>${listenHtml(d.listen, "dm-listen")}</div></div>`;
  return verdrahte(el);
}
