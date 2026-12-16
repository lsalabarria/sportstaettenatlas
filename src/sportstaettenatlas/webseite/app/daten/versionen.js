// Wo die Dateien einer Sportstätte im Git-Repository liegen (bestand.geojson: „versionen“ ist die
// Adresse bei GitHub, „ordner“ der Pfad je Sportstätte, „geaendert“ der Tag der letzten
// Änderung; webseite/versionen.py). Nicht Teil des Datenmodells.
export let VERSIONEN = "";
export function setzeVersionen(fc) { VERSIONEN = (fc && fc.versionen) || ""; }
export const ordnerUrl = p => (VERSIONEN && p.ordner ? VERSIONEN + p.ordner : "");
