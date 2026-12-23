// Reiter „Datenmodell“: was die Daten bedeuten. Unterreiter Begriffe (Kategorien und Anlagentypen
// mit Definition, aufgebaut wie die Seite von dsa-definition auf openCode), Diagramm
// (Klassendiagramm) und Attribute (alle Merkmale je Klasse). Alles kommt aus dem LinkML-Schema:
// daten/datenmodell.json (modell/doku.py), geladen beim ersten Öffnen.
import { holeJson } from "../seite.js";
import { attribute } from "./datenmodell/attribute.js";
import { begriffe } from "./datenmodell/begriffe.js";
import { diagramm } from "./datenmodell/diagramm.js";

let geladen = null;
const lade = () => (geladen = geladen || holeJson("datenmodell.json").then(d => {
  if (!d) { geladen = null; throw new Error("datenmodell.json fehlt"); }
  return d;
}));

// Ein Unterreiter: eigenes Element in #seite-datenmodell, gefüllt von baue(el, daten, start)
const unterseite = baue => start => {
  const seite = document.getElementById("seite-datenmodell");
  const el = document.createElement("div");
  el.className = "inhalt dm"; el.hidden = true;
  seite.append(el);
  let teil = {};
  return {
    async starte() { teil = baue(el, await lade(), start) || {}; },
    zeigen() { seite.hidden = false; el.hidden = false; seite.scrollTop = 0; if (teil.zeigen) teil.zeigen(); },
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
};
