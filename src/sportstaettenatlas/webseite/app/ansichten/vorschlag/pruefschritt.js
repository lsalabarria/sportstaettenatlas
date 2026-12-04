// Prüfschritt vor LimeSurvey: Der fertige Vorschlag in Sätzen, als Vorher/Nachher und als
// Änderungsliste; erst „An LimeSurvey übergeben“ öffnet die Umfrage. Das Formular bleibt, wie
// es ist („Zurück und bearbeiten“).
import { z } from "./zustand.js";
import { baum, baumHtml, vorherNachher, zusammenfassung } from "./aenderungsliste.js";
import { VORSCHLAG_FRAGEN } from "./hilfen.js";
import { merkeAnfang } from "./wechsel.js";
import { esc } from "../../lib/text.js";

export function zeigePruefschritt(daten, v, u) {
  z.bereit = { daten, v, u };
  const liste = baum(v), saetze = zusammenfassung(liste), vn = vorherNachher(liste);
  const box = z.el.querySelector("#v-pruefschritt");
  box.innerHTML = `<h2>Vorschlag prüfen</h2>
      <p class="unter">So wird Ihr Vorschlag übergeben. Stimmt alles? Sonst zurück und bearbeiten.</p>
      <div class="pruef-raster"><div>
        <h3>Was sich ändert</h3>
        <ul class="saetze">${saetze.map(s => `<li>${esc(s)}</li>`).join("") || "<li>Nur eine Anmerkung</li>"}</ul>
        ${vn ? `<h3>Bisher und neu</h3>${vn}` : ""}
        ${v.anmerkung ? `<h3>Anmerkung</h3><p class="anmerkung">${esc(v.anmerkung)}</p>` : ""}
      </div><div class="aenderungen"><b>Übersicht</b>${baumHtml(liste, false)}</div></div>
      <p class="hinweis">„An LimeSurvey übergeben“ öffnet die Umfrage in einem neuen Tab – dort nur noch
        absenden. Nach einer Prüfung erscheint die Änderung im Atlas.</p>
      <div class="weiter"><button type="button" class="knopf2" id="v-zurueck">← Zurück und bearbeiten</button>
        <button type="button" class="knopf-gross" id="v-uebergeben">An LimeSurvey übergeben →</button></div>`;
  z.el.querySelector(".vorschlag .raster").hidden = true;
  z.el.querySelector(".vorschlag > h2").hidden = true;
  z.el.querySelector(".vorschlag > p.unter").hidden = true;
  box.hidden = false;
  z.el.scrollTop = 0;
  box.querySelector("#v-uebergeben").focus({ preventScroll: true });
}
export function zeigeFormular() {
  const box = z.el && z.el.querySelector("#v-pruefschritt");
  if (!box || box.hidden) return;
  box.hidden = true;
  z.el.querySelector(".vorschlag .raster").hidden = false;
  z.el.querySelector(".vorschlag > h2").hidden = false;
  z.el.querySelector(".vorschlag > p.unter").hidden = false;
  if (z.vkarte) z.vkarte.invalidateSize();
}
// Erst jetzt an die Umfrage (neuer Tab); danach wieder das Formular mit der Meldung
export function uebergebe() {
  const { daten, v, u } = z.bereit || {};
  if (!daten) return;
  zeigeFormular();
  const ausgabe = z.el.querySelector("#v-ausgabe");
  if (u) {
    ausgabe.innerHTML = `<div class="ok">Die Umfrage wurde in einem neuen Tab geöffnet – bitte dort absenden. Falls nicht: `
      + `<a href="${esc(u)}" target="_blank" rel="noopener">hier weiter zu LimeSurvey</a>.</div>`;
    window.open(u, "_blank", "noopener");
  } else {
    ausgabe.innerHTML = `<div class="warnung"><b>Der Link zur LimeSurvey-Umfrage ist noch nicht eingetragen</b> `
      + `(in <code>konfig.js</code>: <code>vorschlag_url</code>). Übertragen würde in der Frage `
      + `<code>${esc(VORSCHLAG_FRAGEN.data)}</code>:<pre class="umbruch">${esc(JSON.stringify(daten, null, 2))}</pre>`
      + (v.anmerkung ? `und in <code>${esc(VORSCHLAG_FRAGEN.kommentar)}</code>: ${esc(v.anmerkung)}` : "") + `</div>`;
  }
  ausgabe.scrollIntoView({ behavior: "smooth", block: "nearest" });
  z.bereit = null;
  merkeAnfang();  // übergeben: ein Wechsel verliert nichts mehr
}
