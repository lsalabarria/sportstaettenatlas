// Reiter „Datenmodell“: was die Daten bedeuten. Unterreiter Begriffe (Kategorien und Anlagentypen
// mit Definition), Diagramm (Klassendiagramm), Attribute (alle Merkmale je Klasse) – alles aus
// dem LinkML-Schema – und Vorschläge (das Format aus dem Formular, nicht Teil des Modells):
// daten/datenmodell.json und daten/vorschlagsformat.json (modell/doku.py), je geladen beim ersten Öffnen.
import { holeJson } from "../seite.js";
import { attribute } from "./datenmodell/attribute.js";
import { begriffe } from "./datenmodell/begriffe.js";
import { diagramm } from "./datenmodell/diagramm.js";
import { vorschlaege } from "./datenmodell/vorschlaege.js";

const geladen = {};
let sprung = "";  // sprung: Ziel in einem anderen Unterreiter, wenn er sich öffnet
const lade = datei => (geladen[datei] = geladen[datei] || holeJson(datei).then(d => {
  if (!d) { delete geladen[datei]; throw new Error(`${datei} fehlt`); }
  return d;
}));

// Ein Unterreiter: eigenes Element in #seite-datenmodell, gefüllt von baue(el, daten, start)
const unterseite = (baue, datei = "datenmodell.json") => start => {
  const seite = document.getElementById("seite-datenmodell");
  const el = document.createElement("div");
  el.className = "inhalt dm"; el.hidden = true;
  seite.append(el);
  el.addEventListener("dm-ziel", ev => {
    sprung = ev.detail;
    const unter = /^(typ|kategorie)-/.test(sprung) ? "begriffe" : "attribute";
    document.querySelector(`#datenmodellwahl [data-unter=${unter}]`).click();
  });
  let teil = {};
  return {
    async starte() { teil = baue(el, await lade(datei), start) || {}; },
    zeigen() {
      seite.hidden = false; el.hidden = false; seite.scrollTop = 0;
      if (teil.zeigen) teil.zeigen();
      if (sprung && teil.springe && teil.springe(sprung)) sprung = "";
    },
    verbergen() { seite.hidden = true; el.hidden = true; },
    gebietGeaendert() {},
    suchindex: () => [],
    zustand: () => (teil.zustand ? teil.zustand() : ""),
  };
};

export const DATENMODELL = {
  begriffe: { titel: "Begriffe", erzeuge: unterseite(begriffe) },
  diagramm: { titel: "Diagramm", erzeuge: unterseite(diagramm) },
  attribute: { titel: "Attribute", erzeuge: unterseite(attribute) },
  vorschlaege: { titel: "Vorschläge", erzeuge: unterseite(vorschlaege, "vorschlagsformat.json") },
};
