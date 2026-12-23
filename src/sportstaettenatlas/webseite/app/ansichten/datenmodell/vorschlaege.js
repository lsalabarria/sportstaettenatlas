// Datenmodell → Vorschläge: das Format, in dem ein Vorschlag aus dem Formular kommt
// (daten/vorschlagsformat.json, Code: modell/vorschlag.py). Nicht Teil des Modells; dessen Klassen
// sind hier Links in die Attribute (dm-ziel, siehe gemeinsam.js).
import { navigation, suchleiste, verdrahte } from "./gemeinsam.js";
import { klassenHtml, listenHtml, PLATZHALTER, zieleVon } from "./tabellen.js";

export function vorschlaege(el, d) {
  const ziele = [...zieleVon(d.klassen), ["dm-listen-vorschlag", "Auswahllisten"]];
  el.innerHTML = `<h2>Vorschläge</h2><p class="dm-text">Das Format, in dem das Formular „Vorschlag“ eine Änderung abschickt. Es gehört `
    + `nicht zum Datenmodell, übernimmt aber dessen Klassen, z. B. Sportstätte und Sportanlage; die Links führen zu ihren Attributen. `
    + `Welche Felder ein Vorschlag braucht, hängt von seiner Art ab. „Pflicht“ sind hier nur die, die immer nötig sind.</p>`
    + `<div class="dm-rahmen">${navigation(ziele)}<div>${suchleiste(ziele, PLATZHALTER)}`
    + klassenHtml(d.klassen, d.listen) + listenHtml(d.listen, "dm-listen-vorschlag") + `</div></div>`;
  return verdrahte(el);
}
