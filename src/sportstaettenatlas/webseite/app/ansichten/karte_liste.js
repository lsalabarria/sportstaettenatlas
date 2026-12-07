// Gemeinsames der Ergebnisse in „Datenabgleich“ und „Analysen“ (bereich.js): jedes zeigt sich
// als Karte oder als Liste bzw. Tabelle auf einer eigenen Seite.
// - unterseite(ansicht, name): eigenes Element in #seite-<ansicht>, damit sich die Klicks
//   mehrerer Ergebnisse nicht kreuzen; zeigen/verbergen schalten auch die Seite selbst
// - umschalter({ start, seite, karte, liste }): Karte ↔ Seite, Modus in der Adresse
//   (modus=<seite>, z. B. liste); karte und liste mit zeigen()/verbergen()
// - summeImGebiet(Z): Zahlen einer zusammenfassung.json ({ status, je_gemeinde,
//   ohne_gemeinde }) für das gewählte Gebiet → [Summen je Status, gesamt]
import { GEBIET, imGebiet } from "../karte/gebiete.js";
import { merkeZustand } from "./umschalten.js";

export function unterseite(ansicht, name) {
  const seite = document.getElementById("seite-" + ansicht);
  const el = document.createElement("div");
  el.dataset.unterseite = name; el.hidden = true;
  seite.appendChild(el);
  return {
    el,
    zeigen() { seite.hidden = false; el.hidden = false; },
    verbergen() { el.hidden = true; seite.hidden = true; },
  };
}

export function umschalter({ start, seite, karte, liste }) {
  let modus = start.get("modus") === seite ? seite : "karte", sichtbar = false;
  const teil = () => (modus === "karte" ? karte : liste);
  return {
    modus: () => modus,
    sichtbar: () => sichtbar,
    wechsle(neu) {
      if (neu === modus) return;
      if (sichtbar) teil().verbergen();
      modus = neu;
      if (sichtbar) teil().zeigen();
      merkeZustand();
    },
    zeigen() { sichtbar = true; teil().zeigen(); },
    verbergen() { sichtbar = false; teil().verbergen(); },
    zustand: mehr => (modus === "karte" ? "" : [`modus=${modus}`, mehr || ""].filter(Boolean).join("&")),
  };
}

export function summeImGebiet(Z) {
  const summe = Z.status.map(() => 0);
  for (const [ars, w] of Object.entries(Z.je_gemeinde)) if (imGebiet(ars)) w.forEach((x, i) => { summe[i] += x; });
  if (!GEBIET) Z.ohne_gemeinde.forEach((x, i) => { summe[i] += x; });
  return [summe, summe.reduce((a, b) => a + b, 0)];
}
