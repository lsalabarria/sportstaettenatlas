// Start der Seite: Daten laden, Ansichten anlegen, die gewünschte zeigen (Einstieg).
import { ABGLEICH } from "./ansichten/abgleich.js";
import { ANALYSEN } from "./ansichten/analysen.js";
import { ansichtBereich } from "./ansichten/bereich.js";
import { ansichtBestand } from "./ansichten/bestand.js";
import { DATENMODELL } from "./ansichten/datenmodell.js";
import { ansichtListe } from "./ansichten/liste.js";
import { ansichtUebersicht } from "./ansichten/uebersicht.js";
import {
  AKTIV, ANSICHTEN, STANDARD, knoepfe, setzeStandard, zeige,
} from "./ansichten/umschalten.js";
import { ansichtVorschlag } from "./ansichten/vorschlag/ansicht.js";
import { setzeAnlagengruppen } from "./daten/anlagen.js";
import { setzeVersionen } from "./daten/versionen.js";
import { setzeOrganisationen } from "./daten/organisationen.js";
import { setzeSchema } from "./daten/schema.js";
import { setzeSportkomplexe } from "./daten/sportkomplexe.js";
import { setzeStuetzpunkte } from "./daten/stuetzpunkte.js";
import {
  GEBIET, NACH_S, grenzenVon, setzeGebiet, starteGebietswahl,
} from "./karte/gebiete.js";
import { einpassen, karte } from "./karte/karte.js";
import { fertig, holeJson, kopfzeile, ladeFehler, zeigeFehler } from "./seite.js";

// auch nach Zoom; lädt Flächen des neuen Ausschnitts
karte.on("moveend", () => { const a = ANSICHTEN[AKTIV]; if (a && a.aktualisiere) a.aktualisiere(); });

// ---------- Start -----------------------------------------------------------------------
(async function start() {
  let bestand, gebiete, abgleich, analysen, schema, organisationen, komplexe, stuetzpunkte;
  try {
    [bestand, gebiete, abgleich, analysen, schema, organisationen, komplexe, stuetzpunkte] = await Promise.all([
      "bestand.geojson", "gebiete.json", "abgleich/index.json", "analysen/index.json", "schema.json",
      "organisationen.json", "sportkomplexe.json", "stuetzpunkte.json"].map(holeJson));
  } catch (fehler) {
    ladeFehler(fehler);
    throw fehler;
  }
  if (schema) setzeSchema(schema);
  setzeOrganisationen(organisationen && organisationen.eintraege);
  setzeSportkomplexe(komplexe && komplexe.eintraege, bestand && bestand.features);
  setzeStuetzpunkte(stuetzpunkte && stuetzpunkte.eintraege);
  const hash = new URLSearchParams(location.hash.slice(1));
  starteGebietswahl(gebiete);
  if (bestand && bestand.features.length) {
    setzeAnlagengruppen(bestand);
    setzeVersionen(bestand);
    const b = ANSICHTEN.bestand = ansichtBestand(bestand);
    ANSICHTEN.datenmodell = ansichtBereich({ ansicht: "datenmodell", titel: "Datenmodell", eintraege: DATENMODELL,
      namen: Object.keys(DATENMODELL), schluessel: "modell", gewuenscht: hash.get("modell"),
      wahl: document.getElementById("datenmodellwahl"), start: hash.get("ansicht") === "datenmodell" ? hash : null });
    ANSICHTEN.liste = ansichtListe(b, hash.get("ansicht") === "liste" ? hash : new URLSearchParams());
    ANSICHTEN.uebersicht = ansichtUebersicht(b);
  }
  // alte Adressen: der ALKIS-Abgleich stand bis Ende 2026 unter „Analysen“
  if (hash.get("ansicht") === "analysen" && ABGLEICH[hash.get("analyse")]) {
    hash.set("ansicht", "abgleich"); hash.set("quelle", hash.get("analyse")); hash.delete("analyse");
  }
  // Reiter mit Unterreitern: nur mit Ergebnissen, die die Seite auch darstellen kann
  const bereiche = [
    ["abgleich", "Datenabgleich", ABGLEICH, abgleich, "quelle"],
    ["analysen", "Analysen", ANALYSEN, analysen, "analyse"],
  ];
  for (const [ansicht, titel, eintraege, index, schluessel] of bereiche) {
    const vorhanden = new Set((index && index[ansicht] || []).map(a => a.name));
    const namen = Object.keys(eintraege).filter(n => vorhanden.has(n));  // der erste öffnet sich zuerst
    if (namen.length) {
      ANSICHTEN[ansicht] = ansichtBereich({ ansicht, titel, eintraege, namen, schluessel,
        gewuenscht: hash.get(schluessel), wahl: document.getElementById(ansicht + "wahl"),
        start: hash.get("ansicht") === ansicht ? hash : null });
    }
  }
  if (bestand && bestand.features.length) ANSICHTEN.vorschlag = ansichtVorschlag(ANSICHTEN.bestand);
  setzeStandard(Object.keys(ANSICHTEN)[0]);
  if (!STANDARD) { zeigeFehler("Keine Daten vorhanden (daten/bestand.geojson fehlt)."); return; }
  knoepfe();
  kopfzeile();
  fertig();
  const g = hash.get("gebiet");
  if (g && NACH_S[g]) setzeGebiet(NACH_S[g], false);
  const gewuenscht = hash.get("ansicht");
  // #id=<ID> auf der Karte: die Sportstätte heranzoomen und ihr Fenster öffnen
  const startId = ANSICHTEN.bestand && (gewuenscht || STANDARD) === "bestand" ? hash.get("id") : "";
  if (startId) ANSICHTEN.bestand.startId = startId;
  await zeige(ANSICHTEN[gewuenscht] ? gewuenscht : STANDARD);
  if (GEBIET && !startId) einpassen(grenzenVon(GEBIET));
})();
