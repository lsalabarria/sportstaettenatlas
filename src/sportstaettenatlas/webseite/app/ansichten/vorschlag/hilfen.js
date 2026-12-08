// Einstellungen der Übergabe an LimeSurvey, Regeln je Feld.
import { KONFIG } from "../../seite.js";

export const VORSCHLAG_FRAGEN = { data: "data", kommentar: "kommentar",
  ...(KONFIG.vorschlag_felder && KONFIG.vorschlag_felder.data ? KONFIG.vorschlag_felder : {}) };
export const URL_HOECHSTENS = 8000;  // längere Adressen lehnen manche Webserver ab

export const NEUER_KOMPLEX = "__neu";  // Auswahl „neuer Sportkomplex“ bei einer Sportstätte
