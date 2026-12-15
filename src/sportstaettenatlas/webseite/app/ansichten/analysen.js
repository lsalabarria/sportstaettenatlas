// Reiter „Analysen“: Auswertungen des Bestands (Code in src/sportstaettenatlas/analysen/,
// Dateien in docs/daten/analysen/<name>/, Verzeichnis docs/daten/analysen/index.json); hier je
// Analyse, wie sie erscheint: { titel, erzeuge } wie in abgleich.js. Der Reiter fehlt, solange
// es kein Ergebnis gibt.
import { analyseErreichbarkeit } from "./analysen/erreichbarkeit.js";
import { analyseVersorgung } from "./analysen/versorgung.js";

export const ANALYSEN = {
  versorgung: { titel: "Versorgung je Kreis", erzeuge: start => analyseVersorgung(start) },
  erreichbarkeit: { titel: "Erreichbarkeit", erzeuge: start => analyseErreichbarkeit(start) },
};
