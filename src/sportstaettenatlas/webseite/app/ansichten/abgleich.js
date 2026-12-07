// Reiter „Datenabgleich“: externe Datenquellen im Vergleich mit dem Bestand. Code der Quellen
// in src/sportstaettenatlas/abgleich/<name>/, Dateien in docs/daten/abgleich/<name>/,
// Verzeichnis docs/daten/abgleich/index.json; hier je Quelle, wie sie erscheint.
import { abgleichAlkis } from "./abgleich/alkis.js";
import { abgleichSchulen } from "./abgleich/schulen.js";

export const ABGLEICH = {
  alkis: { titel: "ALKIS", erzeuge: () => abgleichAlkis() },
  schulen: { titel: "Schulen", erzeuge: () => abgleichSchulen() },
};
