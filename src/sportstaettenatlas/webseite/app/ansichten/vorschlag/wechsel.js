// Rückfrage, bevor ein Wechsel Eingaben verwirft: andere Art des Vorschlags, eine andere
// Sportstätte, ein anderer Sportkomplex, Stützpunkt oder eine andere Organisation, „Formular
// leeren“ oder ein Link aus Karte und Liste ins Formular. Gefragt wird nur, wenn sich seit dem
// Beginn (oder dem letzten Übergeben) etwas geändert hat: Verglichen wird ein Abdruck aller
// Eingaben des Formulars.
import { z } from "./zustand.js";
import { anzahlAenderungen, baum } from "./aenderungsliste.js";
import { anlagenListe } from "./anlagen.js";
import { werte } from "./werte.js";

function abdruck() {
  const felder = [...z.form.elements].filter(e => e.name && !e.closest("#v-wechsel"))
    .map(e => [e.name, e.type === "checkbox" || e.type === "radio" ? e.checked : e.value]);
  return JSON.stringify({ felder, anlagen: anlagenListe().map(a => ({ ...a, nr: 0 })), lage: z.lage,
    chips: Object.entries(z.chips).map(([k, s]) => [k, [...s]]),
    mengen: [z.koStaetten, z.spStaetten, z.spKomplexe, z.nkStaetten].map(s => [...s]),
    neue: z.neueStaetten, unter: !!z.unter });
}
// Der jetzige Stand gilt als Anfang (nach dem Beginnen und nach dem Übergeben)
export function merkeAnfang() {
  if (!z.form) return;
  z.anfang = abdruck();
  z.artAnfang = z.form.elements.namedItem("art").value;
}
export const hatAenderungen = () => !!z.form && z.anfang !== undefined && abdruck() !== z.anfang;

// aktion ausführen – vorher fragen, wenn dabei Eingaben verloren gingen. wohin: Text für die
// Frage („zu …“); bleiben(): bei „Hier bleiben“ (z. B. die Auswahl zurückstellen)
export function bestaetige(aktion, { wohin = "", bleiben } = {}) {
  if (!hatAenderungen()) { aktion(); merkeAnfang(); return; }
  const d = z.el.querySelector("#v-wechsel");
  let n = 0;
  try { n = anzahlAenderungen(baum(werte())); } catch { n = 0; }
  d.querySelector(".text").textContent = `Sie haben in diesem Vorschlag schon etwas eingetragen`
    + (n ? ` (${n} ${n === 1 ? "Änderung" : "Änderungen"})` : "") + `. Beim Wechsel${wohin ? ` ${wohin}` : ""} `
    + `gehen diese Eingaben verloren.`;
  d.returnValue = "";
  d.onclose = () => {
    d.onclose = null;
    if (d.returnValue === "verwerfen") { aktion(); merkeAnfang(); } else if (bleiben) bleiben();
  };
  d.showModal();
}
export const DIALOG = `<dialog id="v-wechsel" class="wechsel" aria-labelledby="v-wechsel-titel">
    <form method="dialog"><h3 id="v-wechsel-titel">Eingaben verwerfen?</h3><p class="text"></p>
    <p class="hinweis">Tipp: Erst diesen Vorschlag prüfen und übergeben, dann wechseln.</p>
    <div class="knoepfe"><button value="bleiben" class="knopf2" autofocus>Hier bleiben</button>
      <button value="verwerfen" class="knopf-verwerfen">Verwerfen und wechseln</button></div></form></dialog>`;
