// Datenabgleich ALKIS: Sportflächen und -anlagen aus dem Liegenschaftskataster und wie der
// Bestand dazu passt (Code: src/sportstaettenatlas/abgleich/alkis/, Dateien in
// docs/daten/abgleich/alkis/). Liefert ein Objekt wie eine Ansicht (siehe bereich.js).
import { GEBIET, gebietName, imGebiet } from "../../karte/gebiete.js";
import {
  bboxVon, info, karte, koord, nSpan, panelDiv, punktGrenzen, setzeZahlen, svgRenderer,
} from "../../karte/karte.js";
import { esc, leer, suchtext, url, verbinde, wertText, zaehle, zahl } from "../../lib/text.js";
import { ATLAS as SCHEMA_ATLAS } from "../../daten/schema.js";
import { fertig, holeJson, zeigeLaden } from "../../seite.js";
import { balken } from "../uebersicht.js";
import { ANSICHTEN } from "../umschalten.js";
import { aendernLink } from "../vorschlag/links.js";
import { alkisListe, alkisZeilen, mitte } from "./alkis_liste.js";
import { summeImGebiet, umschalter, unterseite } from "../karte_liste.js";

// Sportstätten aus ALKIS, für „Als neue Sportstätte vorschlagen“ (vorschlag/links.js)
export let ALKIS_STAETTEN = {};

// ---------- ALKIS-Abgleich: Kataster und Atlas im Vergleich ------------------------------
// Zeigt Sportstätten und -anlagen aus ALKIS mit ihrer Verifikationsstufe und die
// Atlas-Einträge ohne passende ALKIS-Fläche. Code: abgleich/alkis/.
const FARBEN = {
  halle: "#534AB7", becken: "#185FA5", spielfeld: "#3B6D11", leichtathletik: "#993C1D",
  eis: "#0F6E56", spezial: "#854F0B", sportgelegenheit: "#888780", zubehoer: "#B4B2A9",
  unbestimmt: "#5F5E5A",  // ALKIS-Sammelbegriff "Sportanlage"
};
// Felder der Atlas-Einträge im Popup (Spalten aus abgleich/alkis/webdaten.py: ATLAS_SPALTEN)
const ATLAS_FELDER = {
  alt_name: "Name", alt_typ: "Typ", alt_anlagentypen: "Anlagen", alt_adresse: "Adresse",
  alkis_nutzung_vor_ort: "ALKIS-Nutzung hier", alkis_gebaeude_vor_ort: "ALKIS-Gebäude hier",
  naechste_sportstaette_id: "nächste ALKIS-Sportstätte",
  abstand_m: "Abstand m", alkis_typgruppen: "ALKIS dort", typ_passt: "Typ passt",
  alt_betriebsstatus: "Betriebsstatus", alt_datei: "Ordner in daten/", alt_atlas_id: "ID",
  alt_id: "Abgleich-ID",
};
const ZOOM_FLAECHEN = 15;
// Schraffur je Verifikationsstufe: Die Füllfarbe zeigt die Klasse (Typgruppe), die
// Schraffur darüber in Grautönen die Verifikation – dunkel = auch im bisherigen Atlas.
// Einträge, die nur im Sportstättenatlas RLP stehen, sind gegenläufig schraffiert (−45°).
const SCHRAFFUR = {
  "nur ALKIS – unbestimmt": { grau: "#F1EFE8", abstand: 6, breite: 1.2, winkel: 0 },
  "nur ALKIS":          { grau: "#F1EFE8", abstand: 10, breite: 1.5, winkel: 45 },
  "bestätigt":          { grau: "#5F5E5A", abstand: 7,  breite: 1.6, winkel: 45 },
  "bestätigt – aber nicht aktuell": { grau: "#5F5E5A", abstand: 4, breite: 1.2, winkel: 0 },
  "nicht in ALKIS":     { grau: "#F1EFE8", abstand: 3,  breite: 1.1, winkel: -45 },
  "nah":                { grau: "#5F5E5A", abstand: 3,  breite: 1.1, winkel: -45 },
};
// SVG-Muster für die Flächen anlegen; liefert { Stufe: id des Musters }
function schraffurMuster() {
  const ns = "http://www.w3.org/2000/svg", ids = {};
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("width", "0"); svg.setAttribute("height", "0");
  svg.style.position = "absolute";
  const defs = document.createElementNS(ns, "defs");
  Object.entries(SCHRAFFUR).forEach(([stufe, m], i) => {
    const id = ids[stufe] = "schraffur-" + i;
    const pat = document.createElementNS(ns, "pattern");
    pat.setAttribute("id", id);
    pat.setAttribute("patternUnits", "userSpaceOnUse");
    pat.setAttribute("width", m.abstand); pat.setAttribute("height", m.abstand);
    pat.setAttribute("patternTransform", `rotate(${m.winkel})`);
    const linie = document.createElementNS(ns, "line");
    linie.setAttribute("x1", 0); linie.setAttribute("y1", 0);
    linie.setAttribute("x2", 0); linie.setAttribute("y2", m.abstand);
    linie.setAttribute("stroke", m.grau); linie.setAttribute("stroke-width", m.breite);
    pat.appendChild(linie); defs.appendChild(pat);
  });
  svg.appendChild(defs);
  document.body.appendChild(svg);
  return ids;
}
// dieselbe Schraffur als CSS für die Legende
function schraffurCss(stufe) {
  const m = SCHRAFFUR[stufe];
  if (!m) return "";
  return `background-image: repeating-linear-gradient(${m.winkel}deg, ${m.grau} 0 ${m.breite}px, `
    + `transparent ${m.breite}px ${m.abstand * 0.7}px)`;
}
// Reihenfolge = CSS-Klasse stufe-<i>; LEGENDE = Reihenfolge in der Legende
// „bestätigt – aber nicht aktuell“: die Sportstätte des Atlas ist stillgelegt, ALKIS führt sie noch
const NICHT_AKTUELL = "bestätigt – aber nicht aktuell";
const STUFEN = ["nur ALKIS", "bestätigt", "nur ALKIS – unbestimmt", NICHT_AKTUELL];
const LEGENDE_STUFEN = ["nur ALKIS – unbestimmt", "nur ALKIS", "bestätigt", NICHT_AKTUELL];
// Befund aus daten/abgleich/alkis.csv (wie die Gruppen der Liste, alkis_liste.js): Filter neben
// der Stufe; „gehört zu Sportstätte“ zeigt schon die Stufe „bestätigt“
const BEFUNDE = [["", "ohne Befund"], ["unklar", "unklar (geprüft)"],
  ["fehler", "Fehler in ALKIS (geprüft)"]];

export function abgleichAlkis(start = new URLSearchParams()) {
  const ebene = L.layerGroup();
  let legende = null, aktualisiere = () => {}, zeigeZahlen = () => {}, startGrenzen = null;
  // Karte oder Liste (alkis_liste.js); die Liste zeigt dieselben Einträge nach Gruppen
  const seite = unterseite("abgleich", "alkis");
  let liste = null;
  const such = [];
  async function starte() {
    zeigeLaden("ALKIS-Daten werden geladen (einige MB) …");
    const [ANLAGEN, STAETTEN, ATLAS, ZUSAMMEN] = await Promise.all(["sportanlagen.geojson",
      "sportstaetten.geojson", "atlas_abgleich.geojson", "zusammenfassung.json"]
      .map(n => holeJson("abgleich/alkis/" + n)));
    fertig();
    if (!ANLAGEN || !STAETTEN) throw new Error("ALKIS-Daten fehlen (sportanlagen.geojson)");
    const atlas = ATLAS || { type: "FeatureCollection", features: [] };
    baue(ANLAGEN, STAETTEN, atlas, ZUSAMMEN);
    liste = alkisListe(seite, alkisZeilen(STAETTEN, atlas), { start, zurKarte: x => {
      modus.wechsle("karte");
      if (x && x.lat != null && x.lon != null) karte.setView([x.lat, x.lon], 17);
    } });
  }
  function zeigeKarte() {
    ebene.addTo(karte); legende.addTo(karte);
    if (erstmals && !GEBIET && startGrenzen && !ANSICHTEN.bestand) {
      karte.fitBounds(startGrenzen, { padding: [20, 20] });
    }
    erstmals = false;
    aktualisiere();
    zeigeZahlen();
  }
  function verbergeKarte() { karte.removeLayer(ebene); legende.remove(); }
  const modus = umschalter({ start, seite: "liste", karte: { zeigen: zeigeKarte, verbergen: verbergeKarte },
    liste: { zeigen: () => liste.zeigen(), verbergen: () => liste.verbergen() } });
  function baue(ANLAGEN, STAETTEN, ATLAS, ZUSAMMEN) {
    const farbe = gruppe => FARBEN[gruppe] || "#D85A30";
    // Rohspalten des Atlas (alt_*) erscheinen nicht im Tooltip; ihre Werte
    // stecken in den zusammengeführten Feldern, deren Herkunft in Klammern steht.
    const ROH = /^alt_|_quelle$|^verifikation|^befund|^(lon|lat|geometry|ars)$/;
    const LABEL = { flaeche_m2: "fläche m²", alkis_text: "ALKIS", alkis_oid: "ALKIS-OID",
      sportstaette_id: "Sportstätte", anlage_id: "Anlage", anzahl_anlagen: "Anlagen",
      pruefen: "zu prüfen", alkis_stand: "ALKIS-Stand", anlagen_laut_altbestand: "Anlagen (Atlas)" };
    const ZUERST = ["name", "typ", "typgruppe", "kategorie", "betreiber", "eigentuemer", "adresse", "sportarten",
      "website", "email", "betriebsstatus"];
    function zeilen(p, ohne = new Set()) {
      const keys = Object.keys(p).filter(k => !ROH.test(k) && !ohne.has(k) && !leer(p[k]));
      keys.sort((a, b) => {
        const ia = ZUERST.indexOf(a), ib = ZUERST.indexOf(b);
        return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib);
      });
      return keys.map(k => {
        const q = p[k + "_quelle"];
        let v = wertText(p[k]);
        if (k === "website") v = `<a href="${esc(url(p[k]))}" target="_blank" rel="noopener">${v}</a>`;
        return `<tr><td>${esc(LABEL[k] || k)}</td><td>${v}`
          + (q ? ` <span class="q">(${esc(q)})</span>` : "") + "</td></tr>";
      }).join("");
    }
    function verifikation(p) {
      if (leer(p.verifikation)) return "";
      const i = Math.max(0, STUFEN.indexOf(p.verifikation_stufe));
      const bezug = leer(p.alt_bezug) ? ""
        : ` <span class="q">(Atlas: ${esc(p.alt_bezug)})</span>`;
      return `<tr><td>Verifikation</td><td><span class="verif stufe-${i}">`
        + `${esc(p.verifikation_stufe || "")}</span> ${esc(p.verifikation)}${bezug}</td></tr>`;
    }
    const STAETTE = {};
    for (const f of STAETTEN.features) {
      const p = f.properties;
      if (p.lat == null || p.lon == null) [p.lat, p.lon] = mitte(f);  // für Links und Befunde
      STAETTE[p.sportstaette_id] = p;
    }
    ALKIS_STAETTEN = STAETTE;
    // Befund aus daten/abgleich/alkis.csv (abgleich/alkis/befunde.py)
    function befund(s) {
      if (leer(s.befund)) return "";
      const q = SCHEMA_ATLAS().quellen.alkis;
      const text = s.befund === q.zuordnung ? `von Hand zugeordnet${leer(s.alt_name) ? "" : ` zu „${esc(s.alt_name)}“`}`
        : s.befund === q.offen ? "unklar, ob es eine Sportstätte ist (geprüft)" : `Fehler in ALKIS: ${esc(s.befund)}`;
      return `<tr><td>Befund</td><td>${text}${s.befund_datum ? ` <span class="q">(${esc(s.befund_datum)})</span>` : ""}</td></tr>`;
    }
    function tipStaette(s) {
      const offen = ANSICHTEN.vorschlag && !["bestätigt", NICHT_AKTUELL].includes(s.verifikation_stufe)
        && (leer(s.befund) || s.befund === SCHEMA_ATLAS().quellen.alkis.offen);  // „unklar“ bleibt meldbar
      return `<table class="meta">${verifikation(s)}${befund(s)}${zeilen(s)}${koord(s.lat, s.lon)}`
        + (offen ? `<tr><td>Vorschlag</td><td><a href="#" data-vorschlag-alkis=`
          + `"${esc(s.sportstaette_id)}">Als neue Sportstätte vorschlagen</a> · <a href="#" data-alkis-befund=`
          + `"${esc(s.sportstaette_id)}">Befund zu ALKIS melden</a></td></tr>` : "")
        + `</table>`;
    }
    function tipAnlage(p) {
      const s = STAETTE[p.sportstaette_id];
      let h = `<div class="tip"><h3>Sportanlage: ${esc(p.typ || "")}</h3>`
        + `<table class="meta">${verifikation(p)}${zeilen(p, new Set(["sportstaette_id"]))}`
        + `${koord(p.lat, p.lon)}</table>`;
      if (s) {
        h += `<h4>Sportstätte ${esc(s.sportstaette_id)} – gilt für alle ihre Anlagen</h4>`
          + tipStaette(s);
      }
      return h + "</div>";
    }

    // Sportstätten (Flächen) als gestrichelter Umriss
    const staetten = L.geoJSON(STAETTEN, {
      style: { color: "#444", weight: 1, dashArray: "4 3", fillOpacity: 0.04 },
      onEachFeature: (f, l) => info(l,
        `<div class="tip"><h3>Sportstätte</h3>${tipStaette(f.properties)}</div>`)
    });

    const SCHRAFFUR_ID = schraffurMuster();

    // Sportanlagen: je Typgruppe zwei Ebenen – Punkt (weit) und Umriss (nah)
    const gruppen = {};
    const stufeAn = { "nur ALKIS – unbestimmt": true, "nur ALKIS": true, "bestätigt": true, [NICHT_AKTUELL]: true, "": true };
    const befundAn = { "": true, unklar: true, fehler: true };
    function befundVon(p) {
      const s = STAETTE[p.sportstaette_id], b = s && s.befund, q = SCHEMA_ATLAS().quellen.alkis;
      return leer(b) || b === q.zuordnung ? "" : b === q.offen ? "unklar" : "fehler";
    }
    const gruppe = name => gruppen[name] ??= { punkte: [], flaechen: [], n: 0, an: true };
    const anlagenZahl = [];  // { g, stufe, ars } je Anlage, für die Zahlen der Legende
    function stufeVon(p) {
      const s = STAETTE[p.sportstaette_id];
      return (s && s.verifikation_stufe) || p.verifikation_stufe || "";
    }
    for (const f of ANLAGEN.features) {
      const p = f.properties;
      const name = p.typgruppe || "unbekannt", g = gruppe(name);
      g.n++;
      const stil = { color: farbe(p.typgruppe), weight: 1.5, fillColor: farbe(p.typgruppe),
                     fillOpacity: 0.45, dashArray: p.pruefen ? "3 3" : null };
      const tip = () => tipAnlage(p);  // erst beim Anzeigen bauen
      const stufe = stufeVon(p), befund = befundVon(p);
      anlagenZahl.push({ g: name, stufe, befund, ars: p.ars });
      if (p.lat != null && p.lon != null) {
        g.punkte.push({ stufe, befund, ars: p.ars, layer: info(L.circleMarker([p.lat, p.lon], { ...stil,
          weight: 1, radius: p.rolle === "zubehoer" ? 2 : 3.5, fillOpacity: 0.85 }), tip) });
      }
      if (f.geometry) {
        const basis = info(L.geoJSON(f, { style: { ...stil, renderer: svgRenderer },
          pointToLayer: (_, ll) => L.circleMarker(ll, stil) }), tip);
        const schicht = [basis];
        if (SCHRAFFUR_ID[stufe] && f.geometry.type !== "Point") {
          schicht.push(L.geoJSON(f, { style: { renderer: svgRenderer, stroke: false,
            fill: true, fillColor: `url(#${SCHRAFFUR_ID[stufe]})`, fillOpacity: 1,
            interactive: false } }));
        }
        g.flaechen.push({ stufe, befund, ars: p.ars, bbox: bboxVon(f.geometry), layer: L.layerGroup(schicht) });
      }
    }
    const sichtbar = L.layerGroup().addTo(ebene);

    // Was nur im bisherigen Sportstättenatlas RLP steht (aus dem Abgleich mit ALKIS)
    const ATLAS_STIL = {
      "nicht in ALKIS": { color: "#A32D2D", fillColor: "#F09595", kurz: "nur Atlas",
        label: "nur im Sportstättenatlas RLP – keine ALKIS-Sportstätte im Umkreis von 200 m" },
      "nah": { color: "#854F0B", fillColor: "#FAC775", kurz: "nur Atlas, ALKIS in der Nähe",
        label: "im Sportstättenatlas RLP – nächste ALKIS-Sportstätte 100–200 m entfernt" },
    };
    const atlasAn = { "nicht in ALKIS": true, "nah": true };

    // Pfeil vom Atlas-Eintrag zur nächsten ALKIS-Sportstätte (bei Status "nah")
    const pfeilEbene = L.layerGroup().addTo(ebene);
    function zeigePfeil(von, s) {
      pfeilEbene.clearLayers();
      if (s.lat == null || s.lon == null) return;
      const nach = [s.lat, s.lon];
      L.polyline([von, nach], { color: "#854F0B", weight: 3, dashArray: "6 4",
        interactive: false }).addTo(pfeilEbene);
      // Pfeilspitze: Richtung aus projizierten Koordinaten (in Web-Mercator winkeltreu)
      const a = karte.project(von, 0), b = karte.project(nach, 0);
      const winkel = Math.atan2(b.y - a.y, b.x - a.x) * 180 / Math.PI;
      L.marker(nach, { interactive: false, icon: L.divIcon({ className: "", iconSize: [22, 22],
        iconAnchor: [11, 11], html: `<div class="pfeil" style="transform:rotate(${winkel}deg)">➤</div>` })
      }).addTo(pfeilEbene);
      const f = STAETTEN.features.find(x => x.properties.sportstaette_id === s.sportstaette_id);
      if (f) {
        L.geoJSON(f, { style: { color: "#854F0B", weight: 3, fillOpacity: 0.1, renderer: svgRenderer },
          interactive: false }).addTo(pfeilEbene);
      }
      L.circleMarker(nach, { radius: 4, color: "#854F0B", fillOpacity: 1, interactive: false })
        .bindTooltip(`ALKIS: ${esc(s.name || s.sportstaette_id)}`, { permanent: true,
          direction: "right", offset: [8, 0] }).addTo(pfeilEbene);
      karte.fitBounds(L.latLngBounds([von, nach]).pad(0.6), { maxZoom: 17 });
    }
    karte.on("popupclose", () => pfeilEbene.clearLayers());
    const atlasPunkte = [];
    for (const f of ATLAS.features) {
      const p = f.properties, st = ATLAS_STIL[p.status] || ATLAS_STIL["nicht in ALKIS"];
      const [lon, lat] = f.geometry.coordinates;
      const zeilenA = Object.entries(ATLAS_FELDER).filter(([k]) => !leer(p[k])).map(([k, l]) =>
        `<tr><td>${esc(l)}</td><td>${wertText(p[k])}</td></tr>`).join("");
      const tip = `<div class="tip"><h3>Sportstättenatlas RLP: ${esc(p.alt_name || "")}</h3>`
        + `<table class="meta"><tr><td>Verifikation</td><td><span class="verif" `
        + `style="background:${st.fillColor};color:${st.color}">${esc(st.kurz)}</span> `
        + `${esc(st.label)}</td></tr>${zeilenA}${koord(lat, lon)}`
        + `${leer(p.alt_atlas_id) ? "" : aendernLink(String(p.alt_atlas_id).toLowerCase())}</table></div>`;
      const kreis = { radius: 5, renderer: svgRenderer };
      const ziel = STAETTE[p.naechste_sportstaette_id];
      // ALKIS führt hier eine Sportfläche, für deren Bezeichnung es keine Regel gibt
      const ohneRegel = String(p.alkis_nutzung_vor_ort || "").startsWith("Sport-, Freizeit- und Erholungsfläche")
        ? `<div class="hinweis">Für diese Bezeichnung der Sport-, Freizeit- und Erholungsfläche gibt `
          + `es keine Regel (regeln.toml), deshalb zählt sie nicht als Sportstätte.</div>` : "";
      const pfeilHinweis = p.status === "nah" && ziel
        ? `<div class="hinweis">Klicken zeigt einen Pfeil zur nächsten ALKIS-Sportstätte</div>` : "";
      const basis = info(L.circleMarker([lat, lon], { ...kreis, color: st.color, weight: 1.5,
        fillColor: st.fillColor, fillOpacity: 0.85, dashArray: p.status === "nah" ? "2 2" : null }),
        tip.replace(/<\/div>$/, ohneRegel + pfeilHinweis + "</div>"));
      if (p.status === "nah" && ziel) basis.on("click", () => zeigePfeil([lat, lon], ziel));
      const muster = L.circleMarker([lat, lon], { ...kreis, stroke: false, fill: true,
        fillColor: `url(#${SCHRAFFUR_ID[p.status] || SCHRAFFUR_ID["nicht in ALKIS"]})`,
        fillOpacity: 1, interactive: false });
      atlasPunkte.push({ status: p.status, ars: p.ars, layer: L.layerGroup([basis, muster]) });
    }

    // Nur Ebenen hinzufügen/entfernen, die sich ändern. Ein Neuaufbau würde offene Popups
    // schließen, z. B. wenn die Karte nach einem Klick zum Pfeil schwenkt.
    let aktuell = new Set();
    aktualisiere = () => {
      const nah = karte.getZoom() >= ZOOM_FLAECHEN;
      if (nah) staetten.addTo(ebene); else ebene.removeLayer(staetten);
      const b = karte.getBounds().pad(0.3);
      const [bw, bs, bo, bn] = [b.getWest(), b.getSouth(), b.getEast(), b.getNorth()];
      const imBild = e => !e.bbox || (e.bbox[0] <= bo && e.bbox[2] >= bw
                                      && e.bbox[1] <= bn && e.bbox[3] >= bs);
      const soll = new Set();
      for (const g of Object.values(gruppen)) {
        if (!g.an) continue;
        for (const e of (nah ? g.flaechen : g.punkte)) {
          if (stufeAn[e.stufe] !== false && befundAn[e.befund] !== false && imGebiet(e.ars)
            && (!nah || imBild(e))) soll.add(e.layer);
        }
      }
      for (const e of atlasPunkte) if (atlasAn[e.status] && imGebiet(e.ars)) soll.add(e.layer);
      for (const l of aktuell) if (!soll.has(l)) sichtbar.removeLayer(l);
      for (const l of soll) if (!aktuell.has(l)) sichtbar.addLayer(l);
      aktuell = soll;
    };

    // Legende: Typgruppen und – falls angereichert – Verifikationsstufen
    legende = L.control({ position: "topright" });
    legende.onAdd = () => {
      const div = panelDiv("filter");
      // Reihenfolge und Auswahl der Zeilen nach den Zahlen für das ganze Land;
      // die Zahlen selbst gelten für das gewählte Gebiet (zeigeZahlen)
      const namen = Object.keys(gruppen).sort((a, b) => gruppen[b].n - gruppen[a].n);
      const zaehl = zaehle(anlagenZahl.map(e => e.stufe).filter(Boolean));
      const za = zaehle(atlasPunkte.map(e => e.status));
      let h = `<h1>ALKIS-Abgleich</h1>`
        + `<button type="button" class="knopf2" data-alkis-modus="liste">Als Liste zeigen</button>`
        + `<div class="zusammenfassung"></div>`
        + `<h2 class="alkis-zahlen"></h2>`
        + namen.map(g => `<label><input type="checkbox" data-g="${esc(g)}" checked>`
          + `<span class="swatch" style="border-radius:3px;background:${farbe(g)}"></span>`
          + `${esc(g)}${nSpan("g:" + g)}</label>`).join("");
      if (Object.keys(zaehl).length || atlasPunkte.length) {
        h += `<h2>Verifikation</h2>` + LEGENDE_STUFEN.filter(s => zaehl[s]).map(s =>
          `<label><input type="checkbox" data-s="${esc(s)}" checked>`
          + `<span class="schraffur" style="${schraffurCss(s)}"></span>`
          + `<span class="verif stufe-${STUFEN.indexOf(s)}">${esc(s)}</span>`
          + `${nSpan("s:" + s)}</label>`).join("")
          + Object.entries(ATLAS_STIL).filter(([k]) => za[k]).map(([k, st]) =>
            `<label title="${esc(st.label)}"><input type="checkbox" data-a="${esc(k)}" checked>`
            + `<span class="swatch" style="background-color:${st.fillColor};`
            + `${schraffurCss(k)};width:14px;height:14px;border:2px solid ${st.color};`
            + `box-sizing:border-box"></span>`
            + `<span class="verif" style="background:${st.fillColor};`
            + `color:${st.color}">${esc(st.kurz)}</span>`
            + `${nSpan("a:" + k)}</label>`).join("");
      }
      if (anlagenZahl.some(e => e.befund)) {
        h += `<h2>Befund</h2>` + BEFUNDE.map(([k, text]) =>
          `<label><input type="checkbox" data-b="${k}" checked>${esc(text)}${nSpan("b:" + k)}</label>`).join("");
      }
      h += `<hr><span style="color:#666">Füllfarbe = Klasse, Schraffur = Verifikation `
        + `(ab Zoom ${ZOOM_FLAECHEN})<br>gestrichelt = zu prüfen`
        + (atlasPunkte.length ? `<br>rote/orange Kreise = nur im Sportstättenatlas RLP` : "")
        + `<br>ab Zoom ${ZOOM_FLAECHEN}: Umrisse und Sportstätten-Flächen</span>`;
      div.innerHTML = h;
      // das Panel lässt Klicks nicht bis zum Dokument durch (Karte): Umschalter hier
      div.querySelector("[data-alkis-modus]").addEventListener("click", () => modus.wechsle("liste"));
      div.addEventListener("change", ev => {
        const d = ev.target.dataset;
        if (d.g) gruppen[d.g].an = ev.target.checked;
        if (d.s) stufeAn[d.s] = ev.target.checked;
        if ("b" in d) befundAn[d.b] = ev.target.checked;
        if (d.a) atlasAn[d.a] = ev.target.checked;
        aktualisiere();
      });
      return div;
    };

    for (const f of STAETTEN.features) {
      const p = f.properties;
      const titel = !leer(p.name) ? p.name : (p.typ || "Sportstätte");
      such.push({ titel, sub: verbinde([p.sportstaette_id, p.typ, p.adresse]), ars: p.ars,
        text: suchtext([p.name, p.adresse, p.sportstaette_id, p.typ, p.anlagentypen, p.betreiber,
          p.alt_name, p.alt_adresse, p.alt_typ, p.alt_atlas_id]),
        grenzen: () => L.geoJSON(f).getBounds() });
    }
    for (const f of ATLAS.features) {
      const p = f.properties, [lon, lat] = f.geometry.coordinates;
      such.push({ titel: p.alt_name || "Atlas-Eintrag", ars: p.ars,
        sub: verbinde(["Sportstättenatlas RLP", p.alt_typ, p.alt_adresse]),
        text: suchtext([p.alt_name, p.alt_adresse, p.alt_typ, p.alt_atlas_id, p.alt_id]),
        grenzen: () => punktGrenzen(lat, lon) });
    }
    if (STAETTEN.features.length) startGrenzen = staetten.getBounds();

    // Zahlen der Legende und Zusammenfassung für das gewählte Gebiet
    zeigeZahlen = () => {
      const div = legende && legende.getContainer && legende.getContainer();
      if (!div) return;
      const zaehler = {};
      const plus = k => { zaehler[k] = (zaehler[k] || 0) + 1; };
      let anlagen = 0;
      for (const e of anlagenZahl) {
        if (!imGebiet(e.ars)) continue;
        anlagen++; plus("g:" + e.g);
        if (e.stufe) plus("s:" + e.stufe);
        plus("b:" + e.befund);
      }
      for (const e of atlasPunkte) if (imGebiet(e.ars)) plus("a:" + e.status);
      const staettenN = STAETTEN.features.filter(f => imGebiet(f.properties.ars)).length;
      div.querySelector(".alkis-zahlen").textContent = `ALKIS${GEBIET ? " · " + gebietName() : ""}: `
        + `${zahl(staettenN)} Sportstätten · ${zahl(anlagen)} Anlagen`;
      setzeZahlen(div, zaehler);
      zeigeZusammenfassung(div.querySelector(".zusammenfassung"));
    };
    // Wie viele Atlas-Einträge findet das Kataster? (für das gewählte Gebiet)
    function zeigeZusammenfassung(el) {
      if (!el || !ZUSAMMEN) return;
      const [summe, n] = summeImGebiet(ZUSAMMEN);
      el.innerHTML = `<h2>Atlas-Einträge im Kataster · ${esc(gebietName())}</h2>`
        + balken(ZUSAMMEN.status.map((s, i) => [s, summe[i]]), n, true)
        + `<div class="hinweis">${zahl(n)} Einträge des Atlas; „in der Nähe“ = nächste `
        + `ALKIS-Sportstätte 100–200 m entfernt</div>`;
    }
  }
  let erstmals = true;
  return {
    starte,
    zeigen: modus.zeigen,
    verbergen: modus.verbergen,
    aktualisiere: () => { if (modus.modus() === "karte") aktualisiere(); },
    gebietGeaendert: () => { aktualisiere(); zeigeZahlen(); liste.gebietGeaendert(); },
    suchindex: () => such,
    zustand: () => modus.zustand(liste && liste.zustand()),
  };
}
