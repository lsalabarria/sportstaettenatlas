// Reiter mit Unterreitern: „Datenabgleich“ (externe Quellen, abgleich/) und „Analysen“
// (Auswertungen, analysen.js). Jeder Eintrag der Liste `eintraege` ({ name: { titel, erzeuge } })
// liefert mit erzeuge(start) ein Objekt wie eine Ansicht (starte, zeigen, verbergen, aktualisiere,
// gebietGeaendert, suchindex); die Unterreiter stehen in `wahl` (Element im Kopf), die Auswahl
// in der Adresse als <schluessel>=<name>. `start`: die Adresse beim Laden der Seite, wenn sie
// diesen Reiter nennt – nur der zuerst gezeigte Unterreiter liest daraus seinen Zustand
// (modus, Suche …), alle anderen beginnen leer.
import { esc } from "../lib/text.js";
import { ladeFehler } from "../seite.js";
import { AKTIV, merkeZustand } from "./umschalten.js";

export function ansichtBereich({ ansicht, titel, eintraege, namen, gewuenscht, schluessel, wahl, start = null }) {
  const inst = {};
  let aktiv = null, aktivName = null;
  wahl.innerHTML = namen.map(n => `<button type="button" data-unter="${esc(n)}">`
    + `${esc(eintraege[n].titel)}</button>`).join("");
  wahl.querySelectorAll("button").forEach(b => b.addEventListener("click", () =>
    waehle(b.dataset.unter).catch(ladeFehler)));
  async function waehle(name) {
    if (!namen.includes(name)) name = namen[0];
    if (!inst[name]) {
      inst[name] = eintraege[name].erzeuge(start || new URLSearchParams());
      start = null;  // gilt nur für den ersten
    }
    const a = inst[name];
    if (!a.gestartet) { await a.starte(); a.gestartet = true; }
    if (aktiv && aktiv !== a) aktiv.verbergen();
    aktiv = a; aktivName = name;
    wahl.querySelectorAll("button").forEach(b =>
      b.setAttribute("aria-pressed", b.dataset.unter === name ? "true" : "false"));
    if (AKTIV === ansicht) { a.zeigen(); merkeZustand(); }
  }
  return {
    titel,
    starte: () => waehle(gewuenscht),
    zeigen() { wahl.hidden = namen.length < 2; if (aktiv) aktiv.zeigen(); },
    verbergen() { wahl.hidden = true; if (aktiv) aktiv.verbergen(); },
    aktualisiere() { if (aktiv && aktiv.aktualisiere) aktiv.aktualisiere(); },
    gebietGeaendert() { for (const a of Object.values(inst)) if (a.gestartet) a.gebietGeaendert(); },
    suchindex: () => (aktiv ? aktiv.suchindex() : []),
    // Adresse: welcher Unterreiter (bei mehreren) und, was er selbst merkt (z. B. modus=liste)
    zustand: () => [namen.length > 1 && aktivName ? `${schluessel}=${aktivName}` : "",
      aktiv && aktiv.zustand ? aktiv.zustand() : ""].filter(Boolean).join("&"),
  };
}
