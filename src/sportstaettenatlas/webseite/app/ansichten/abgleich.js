// Reiter „Datenabgleich“: externe Datenquellen im Vergleich mit dem Bestand (Code in
// src/sportstaettenatlas/abgleich/<name>/) und die Regelverstöße des Bestands (bestand/
// pruefung.py). Dateien in docs/daten/abgleich/<name>/, Verzeichnis
// docs/daten/abgleich/index.json; hier je Eintrag, wie er erscheint.
import { abgleichAlkis } from "./abgleich/alkis.js";
import { abgleichRegeln } from "./abgleich/regeln.js";
import { abgleichSchulen } from "./abgleich/schulen.js";

// in dieser Reihenfolge; der erste öffnet sich mit dem Reiter
export const ABGLEICH = {
  regeln: { titel: "Regelverstöße", erzeuge: start => abgleichRegeln(start) },
  alkis: { titel: "ALKIS", erzeuge: start => abgleichAlkis(start) },
  schulen: { titel: "Schulen", erzeuge: start => abgleichSchulen(start) },
};
