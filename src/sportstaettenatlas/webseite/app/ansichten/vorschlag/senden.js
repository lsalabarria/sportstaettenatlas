// Weiter: Vorschlag prüfen (Regeln), dann der Prüfschritt; von dort als JSON an LimeSurvey.
import { z } from "./zustand.js";
import { neueOrgDaten, nkFehler, uebernimmUnter } from "./neue_objekte.js";
import { orgAenderungen, orgFehler } from "./organisationen.js";
import { aenderungen, pruefe, regelVerstoesse, vorschlagDaten, zeigeFehlerliste } from "./pruefung.js";
import { zeigePruefschritt } from "./pruefschritt.js";
import { weiterKomplex } from "./sportkomplexe.js";
import { weiterStuetzpunkt } from "./stuetzpunkte.js";
import { weiterQuelle } from "./quelle.js";
import { werte } from "./werte.js";
import { wegDaten, wegFehler } from "./loeschen.js";
import { URL_HOECHSTENS, VORSCHLAG_FRAGEN } from "./hilfen.js";
import { enthaeltEmail } from "../../daten/schema.js";
import { KONFIG } from "../../seite.js";

// Beim Anlegen der Ansicht (ansichtVorschlag), in dieser Reihenfolge
export function starte() {
  z.gebaut = false;
}

// --- Weiter zu LimeSurvey ---
export function weiter() {
  pruefe();
  const v = werte(), fehler = [];
  if (z.unter) return uebernimmUnter(v);
  if (v.art === "organisation") return weiterOrg(v);
  if (v.art === "sportkomplex") return weiterKomplex(v);
  if (v.art === "stuetzpunkt") return weiterStuetzpunkt(v);
  if (v.art === "quelle") return weiterQuelle(v);
  if (v.weg) return sende(wegDaten(v.weg), v, wegFehler(v.weg));  // Sportstätte löschen
  if (v.art !== "neu" && !z.original) fehler.push("Welche Sportstätte soll geändert werden? (oben auswählen)");
  fehler.push(...regelVerstoesse(v));
  if (enthaeltEmail(v)) fehler.push("Bitte keine E-Mail-Adressen eintragen");
  const alle = aenderungen(v).map(([k]) => k);
  const geaendert = alle.filter(k => k !== "anlagen" && k !== "neuer_sportkomplex");
  if (z.original && !alle.length && !v.anmerkung) {
    fehler.push("Änderung: mindestens ein Feld oder eine Sportanlage ändern oder eine Anmerkung schreiben");
  }
  if (v.neuer_sportkomplex) fehler.push(...nkFehler(v));
  const cb = z.el.querySelector("#v-keine-doppelung");
  if (v.art === "neu" && z.dubletten.length && !(cb && cb.checked)) {
    fehler.push("Mögliche Doppelung prüfen (rechts) und bestätigen, dass es eine andere Sportstätte ist");
  }
  const daten = vorschlagDaten(v, geaendert, v.art === "neu" && cb && cb.checked ? z.dubletten.map(d => d.e.p.id) : []);
  sende(daten, v, fehler);
}
// Vorschlag als JSON für LimeSurvey (Frage data), Anmerkung in kommentar; ohne Fehler zum Prüfschritt
// (dort kommt zur Anmerkung ggf. die Begründung für neue Regelverstöße)
export function sende(daten, v, fehler) {
  if (!daten.loeschen && daten.art !== "quelle") {
    const orgs = neueOrgDaten(v, fehler);
    if (orgs.length) daten.neue_organisationen = orgs;
  }
  if (umfrageUrl(daten, v.anmerkung).length > URL_HOECHSTENS) fehler.push(ZU_LANG);
  zeigeFehlerliste(fehler);
  if (fehler.length) return;
  z.el.querySelector("#v-ausgabe").innerHTML = "";
  zeigePruefschritt(daten, v);  // erst dort „An LimeSurvey übergeben“
}
export const ZU_LANG = "Der Vorschlag ist zu umfangreich für eine Übergabe – bitte auf mehrere Vorschläge aufteilen "
  + "(z. B. erst die Angaben, dann die Sportanlagen, oder neue Sportstätten einzeln).";
// Adresse der Umfrage mit dem Vorschlag (Frage data) und dem Kommentar; "" ohne vorschlag_url
export function umfrageUrl(daten, kommentar) {
  const params = new URLSearchParams();
  params.set(VORSCHLAG_FRAGEN.data, JSON.stringify(daten));
  if (kommentar && VORSCHLAG_FRAGEN.kommentar) params.set(VORSCHLAG_FRAGEN.kommentar, kommentar);
  return KONFIG.vorschlag_url ? KONFIG.vorschlag_url + (KONFIG.vorschlag_url.includes("?") ? "&" : "?")
    + "newtest=Y&" + params : "";
}
export function weiterOrg(v) {
  const fehler = orgFehler(v.organisation, v.loeschen);
  const geaendert = orgAenderungen(v.organisation);
  if (z.orgOriginal && z.orgOriginal.imVerzeichnis && !v.loeschen && !geaendert.length && !v.anmerkung) {
    fehler.push("Änderung: mindestens ein Feld ändern, löschen wählen oder eine Anmerkung schreiben");
  }
  if (enthaeltEmail(v.organisation)) fehler.push("Bitte keine E-Mail-Adressen eintragen");
  const daten = { version: 1, art: "organisation" };
  if (z.orgOriginal && z.orgOriginal.imVerzeichnis) daten.organisation_id = z.orgOriginal.o.id;
  if (v.loeschen) daten.loeschen = true;
  else daten.organisation = v.organisation;
  if (!v.loeschen && geaendert.length && z.orgOriginal) daten.geaendert = geaendert;
  sende(daten, v, fehler);
}
