// Prüfschritt vor LimeSurvey: Der fertige Vorschlag in Sätzen, als Vorher/Nachher und als
// Änderungsliste; erst „An LimeSurvey übergeben“ öffnet die Umfrage. Das Formular bleibt, wie
// es ist („Zurück und bearbeiten“). Löst der Vorschlag neue Regelverstöße aus (Prüfungen des
// Bestands, regelfolgen.js), stehen sie oben; übergeben lässt er sich dann nur mit einer
// Begründung, die zur Anmerkung in den Kommentar der Umfrage kommt.
import { z } from "./zustand.js";
import { baum, baumHtml, vorherNachher, zusammenfassung } from "./aenderungsliste.js";
import { URL_HOECHSTENS, VORSCHLAG_FRAGEN } from "./hilfen.js";
import { neueRegelverstoesse, ohneFeld } from "./regelfolgen.js";
import { ZU_LANG, umfrageUrl } from "./senden.js";
import { merkeAnfang } from "./wechsel.js";
import { esc } from "../../lib/text.js";

const ZEIGEN_HOECHSTENS = 12;  // weitere Funde nur gezählt
export const BEGRUENDUNG_HOECHSTENS = 1000;
// Anmerkung und Begründung → Text für den Kommentar der Umfrage
export function kommentar(anmerkung, funde, begruendung) {
  if (!funde.length) return anmerkung || "";
  const pruefungen = [...new Set(funde.map(f => f.pruefung))].join(", ");
  return [anmerkung, `Begründung zu neuen Auffälligkeiten (${pruefungen}): ${begruendung}`].filter(Boolean).join("\n\n");
}
function fundeHtml(funde) {
  if (!funde.length) return `<p class="ok regelfolgen" id="v-regelfolgen">✓ Der Vorschlag löst keine neuen Auffälligkeiten in der Prüfung des Bestands aus.</p>`;
  const n = funde.length, rest = n - ZEIGEN_HOECHSTENS;
  return `<div class="warnung regelfolgen" id="v-regelfolgen">
      <b>${n === 1 ? "Eine neue Auffälligkeit" : `${n} neue Auffälligkeiten`}</b> – so würde die Prüfung des Bestands
      nach der Übernahme melden:
      <ul>${funde.slice(0, ZEIGEN_HOECHSTENS).map(f => `<li><b>${esc(f.pruefung)}</b> · ${esc(f.wo)}: ${esc(ohneFeld(f.meldung))}</li>`).join("")}
        ${rest > 0 ? `<li class="q">… und ${rest} weitere</li>` : ""}</ul>
      <p>Stimmt es trotzdem so? Dann bitte kurz begründen – die Begründung geht als Kommentar mit dem Vorschlag
        an die Umfrage. Sonst zurück und bearbeiten.</p>
      <label class="feld"><span>Begründung</span><textarea id="v-begruendung" rows="3" maxlength="${BEGRUENDUNG_HOECHSTENS}"
        placeholder="z. B. Die Postleitzahl stimmt, die Sportstätte liegt direkt an der Landesgrenze.">${esc(z.begruendung || "")}</textarea></label>
      <div class="fehler-inline" id="v-begruendung-fehler" role="alert" hidden></div>
    </div>`;
}

export function zeigePruefschritt(daten, v) {
  const funde = neueRegelverstoesse(v);
  z.bereit = { daten, v, funde };
  const liste = baum(v), saetze = zusammenfassung(liste), vn = vorherNachher(liste);
  const box = z.el.querySelector("#v-pruefschritt");
  box.innerHTML = `<h2>Vorschlag prüfen</h2>
      <p class="unter">So wird Ihr Vorschlag übergeben. Stimmt alles? Sonst zurück und bearbeiten.</p>
      ${fundeHtml(funde)}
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
  const begr = box.querySelector("#v-begruendung");
  if (begr) begr.addEventListener("input", () => { z.begruendung = begr.value; box.querySelector("#v-begruendung-fehler").hidden = true; });
  box.querySelector("#v-uebergeben").focus({ preventScroll: true });
}
function begruendungFehlt(text) {
  const f = z.el.querySelector("#v-begruendung-fehler");
  f.textContent = text; f.hidden = false;
  const begr = z.el.querySelector("#v-begruendung");
  if (begr) begr.focus();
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
  const { daten, v, funde = [] } = z.bereit || {};
  if (!daten) return;
  const begruendung = (z.begruendung || "").trim();
  if (funde.length && !begruendung) return begruendungFehlt("Bitte begründen, warum es trotzdem so stimmt – oder zurück und bearbeiten.");
  const text = kommentar(v.anmerkung, funde, begruendung), u = umfrageUrl(daten, text);
  if (u.length > URL_HOECHSTENS) return begruendungFehlt(ZU_LANG);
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
      + (text ? `und in <code>${esc(VORSCHLAG_FRAGEN.kommentar)}</code>:<pre class="umbruch">${esc(text)}</pre>` : "") + `</div>`;
  }
  ausgabe.scrollIntoView({ behavior: "smooth", block: "nearest" });
  z.bereit = null;
  z.begruendung = "";
  merkeAnfang();  // übergeben: ein Wechsel verliert nichts mehr
}
