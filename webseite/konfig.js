// Einstellungen der Webseite. Diese Datei kann direkt auf GitHub bearbeitet werden
// (Stift-Symbol); nach dem Speichern ist die Änderung nach ein bis zwei Minuten online.
// `sportstaettenatlas seite` überschreibt sie nicht.
window.KONFIG = {
  titel: "Sportstättenatlas Rheinland-Pfalz",

  // Link zur LimeSurvey-Umfrage (sportstaette_vorschlagen.lss). „Weiter zu LimeSurvey“ im
  // Reiter „Vorschlag“ öffnet sie und schreibt den ganzen Vorschlag als JSON in die Frage
  // „data“, die Anmerkung in die Frage „kommentar“.
  vorschlag_url: "https://limesurvey.hs-koblenz.de/index.php/868266?lang=de",

  // Knopf „Bug melden“: neues Ticket auf GitHub mit der Vorlage .github/ISSUE_TEMPLATE/fehler.yml.
  // Leer = kein Knopf.
  fehler_url: "https://github.com/lsalabarria/sportstaettenatlas/issues/new?template=fehler.yml",

  // Pflichtangaben für öffentliche Webseiten: Links auf die Seiten der Hochschule Koblenz
  // (unten rechts). Leer = kein Link.
  impressum_url: "https://www.hs-koblenz.de/rechtliche-informationen/impressum",
  datenschutz_url: "https://www.hs-koblenz.de/rechtliche-informationen/datenschutz",

  // Lizenz der Daten (Download-Seite). Vorschlag: dieselbe Lizenz wie die ALKIS-Daten.
  // Vorher klären, ob die Rechte am bisherigen Atlas-Bestand das zulassen.
  lizenz: "Datenlizenz Deutschland – Namensnennung – Version 2.0 (dl-de/by-2-0)",
  lizenz_url: "https://www.govdata.de/dl-de/by-2-0",
  // So sollen Nutzende die Quelle nennen (ergänzt um den Quellenvermerk der ALKIS-Daten)
  namensnennung: "Sportstättenatlas Rheinland-Pfalz",

  // Ortssuche über OpenStreetMap (Nominatim). false = nur Suche in den eigenen Daten.
  ortssuche: true,
};
