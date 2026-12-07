// Datenabgleich Schulen: Schulen der Schuldatenbank und die Sportstätten des Atlas in ihrem
// Umkreis (Code: src/sportstaettenatlas/abgleich/schulen/, Dateien in docs/daten/abgleich/schulen/).
// Auf der Karte: Farbe = Status (Sportstätte im Umkreis, keine, Ausnahmen), dunkler Rand = eine
// Halle im Umkreis; als Liste nach Status. „Ausnahme melden“ führt ins Formular (Vorschlag
// „quelle“, vorschlag/quelle.js). Liefert ein Objekt wie eine Ansicht (siehe bereich.js).
import { GEBIET, gebietName, gemeindeName, imGebiet } from "../../karte/gebiete.js";
import { info, karte, koord, nSpan, panelDiv, punktGrenzen, setzeZahlen, svgRenderer } from "../../karte/karte.js";
import { esc, leer, suchtext, url, verbinde, zahl } from "../../lib/text.js";
import { fertig, holeJson, zeigeLaden } from "../../seite.js";
import { balken } from "../uebersicht.js";
import { ANSICHTEN, merkeZustand } from "../umschalten.js";
import { abgleichListe, unterseite } from "./liste.js";

// Schulen nach Schulnummer, für „Ausnahme melden“ (vorschlag/links.js)
export let SCHULEN = {};

// Status (abgleich/schulen/abgleich.py: STATUS) → Farbe und Text in Legende und Liste
const STATUS = {
  fehlt: { farbe: "#A32D2D", text: "keine Sportstätte im Umkreis" },
  nah: { farbe: "#3B6D11", text: "Sportstätte im Umkreis" },
  nutzt: { farbe: "#185FA5", text: "nutzt eine weiter entfernte (Ausnahme)" },
  ausnahme: { farbe: "#888780", text: "keine eigene Sportstätte (Ausnahme)" },
  ohne_lage: { farbe: "#5F5E5A", text: "ohne Lage (nur in der Liste)" },
};
const GRUPPEN = [
  ["fehlt", "Keine im Umkreis", "Schulen ohne Sportstätte des Atlas im Umkreis"],
  ["nah", "Mit Sportstätte", "Schulen mit mindestens einer Sportstätte im Umkreis"],
  ["nutzt", "Nutzt weiter entfernte", "Ausnahme: die Schule nutzt eine weiter entfernte Sportstätte"],
  ["ausnahme", "Keine eigene", "Ausnahme: die Schule hat keine eigene Sportstätte"],
  ["ohne_lage", "Ohne Lage", "Für die Adresse fand sich keine Lage – als Ausnahme „Lage korrigiert“ nachtragen"],
];
const meter = m => (m < 1000 ? `${zahl(m)} m` : `${(m / 1000).toFixed(1).replace(".", ",")} km`);
const staette = s => `${esc(s.name)} <span class="q">${esc(verbinde([s.kategorie, meter(s.m)]))}${s.halle ? " · Halle" : ""}</span>`;

export function abgleichSchulen() {
  const ebene = L.layerGroup(), kreisEbene = L.layerGroup();
  const start = new URLSearchParams(location.hash.slice(1));
  const seite = unterseite("schulen");
  let modus = start.get("modus") === "liste" ? "liste" : "karte", liste = null, sichtbarJetzt = false;
  let legende = null, ZUSAMMEN = null, umkreis = 500;
  const punkte = [];  // { status, halle, ars, layer }
  const an = Object.fromEntries(Object.keys(STATUS).map(k => [k, true]));
  const halleAn = { ja: true, nein: true };
  const such = [];
  let erstmals = true;

  async function starte() {
    zeigeLaden("Schulen werden geladen …");
    const [SCH, ZUS] = await Promise.all(["schulen.geojson", "zusammenfassung.json"].map(n => holeJson("abgleich/schulen/" + n)));
    fertig();
    if (!SCH) throw new Error("Schulen fehlen (abgleich/schulen/schulen.geojson)");
    ZUSAMMEN = ZUS; umkreis = (ZUS && ZUS.umkreis_m) || 500;
    baue(SCH);
    liste = abgleichListe(seite, zeilen(SCH), {
      titel: "Schulen", gruppen: GRUPPEN, standard: "fehlt", start, datei: "schulen",
      spalten: [["name", "Name"], ["schulart", "Schulart"], ["gemeinde", "Gemeinde"], ["hinweis", "Hinweis"]],
      csv: [["status", x => STATUS[x.gruppe].text], ["schulnummer", x => x.schulnummer], ["name", x => x.name],
        ["schulart", x => x.schulart], ["adresse", x => x.adresse], ["gemeinde", x => x.gemeinde],
        ["hinweis", x => x.hinweis], ["lat", x => x.lat], ["lon", x => x.lon]],
      aktionen: x => (ANSICHTEN.vorschlag ? [`<a href="#" data-schule-ausnahme="${esc(x.schulnummer)}">Ausnahme melden</a>`] : []),
      zurKarte: x => {
        wechsle("karte");
        if (x && x.lat != null) karte.setView([x.lat, x.lon], 16);
      },
    });
  }
  function hinweis(p) {
    if (p.status === "nah") return `${zahl(p.anzahl_umkreis)} im Umkreis${p.halle_nah ? ", davon Halle" : ""}: ${p.naechste[0].name} (${meter(p.naechste[0].m)})`;
    if (p.status === "fehlt") return p.naechste_weiter ? `nächste: ${p.naechste_weiter.name} (${meter(p.naechste_weiter.m)})` : "keine in 5 km";
    if (p.status === "nutzt") return `nutzt ${p.nutzt.name} (${meter(p.nutzt.m)})`;
    if (p.status === "ausnahme") return `${p.befund}${p.befund_datum ? ` (${p.befund_datum})` : ""}`;
    return p.adresse || "";
  }
  function zeilen(SCH) {
    return SCH.features.map(f => {
      const p = f.properties, [lon, lat] = f.geometry ? f.geometry.coordinates : [null, null];
      return { gruppe: p.status, name: p.name, schulart: p.schulart_text, schulnummer: p.schulnummer,
        adresse: p.adresse, ars: p.ars, gemeinde: gemeindeName(p.ars), hinweis: hinweis(p), lat, lon,
        text: suchtext([p.name, p.schulnummer, p.adresse, p.schulart_text]) };
    });
  }
  function popup(p, lat, lon) {
    const st = STATUS[p.status] || STATUS.fehlt;
    const zeile = (t, h) => (leer(h) ? "" : `<tr><td>${t}</td><td>${h}</td></tr>`);
    const umk = (p.naechste || []).map(s => `<li>${staette(s)}</li>`).join("");
    const mehr = p.anzahl_umkreis > (p.naechste || []).length ? `<li class="q">… und ${zahl(p.anzahl_umkreis - p.naechste.length)} weitere</li>` : "";
    return `<div class="tip"><h3>${esc(p.name)}</h3><table class="meta">`
      + `<tr><td>Status</td><td><span class="verif" style="background:${st.farbe};color:#fff">${esc(st.text)}</span></td></tr>`
      + zeile("Schulart", esc(p.schulart_text)) + zeile("Schulnummer", esc(p.schulnummer)) + zeile("Adresse", esc(p.adresse))
      + zeile("Webseite", p.url ? `<a href="${esc(url(p.url))}" target="_blank" rel="noopener">${esc(p.url)}</a>` : "")
      + zeile(`Im Umkreis (${zahl(umkreis)} m)`, umk ? `<ul class="kurz">${umk}${mehr}</ul>` : "keine Sportstätte des Atlas")
      + zeile("Halle im Umkreis", p.status === "ohne_lage" ? "" : p.halle_nah ? "ja" : "nein")
      + zeile("Nächste", p.naechste_weiter ? staette(p.naechste_weiter) : "")
      + zeile("Ausnahme", p.befund ? `${esc(p.befund)}${p.nutzt ? ": " + staette(p.nutzt) : ""}`
        + (p.befund_datum ? ` <span class="q">(${esc(p.befund_datum)})</span>` : "") : "")
      + zeile("Lage", esc(p.lage_quelle === "Adresse" ? "aus der Adresse (OpenStreetMap)"
        : p.lage_quelle === "Name" ? "aus dem Namen (OpenStreetMap) – prüfen" : p.lage_quelle || ""))
      + koord(lat, lon)
      + (ANSICHTEN.vorschlag ? `<tr><td>Vorschlag</td><td><a href="#" data-schule-ausnahme="${esc(p.schulnummer)}">Ausnahme melden</a></td></tr>` : "")
      + `</table></div>`;
  }
  function baue(SCH) {
    SCHULEN = {};
    for (const f of SCH.features) {
      const p = f.properties, [lon, lat] = f.geometry ? f.geometry.coordinates : [null, null];
      SCHULEN[p.schulnummer] = { ...p, lat, lon };
      such.push({ titel: p.name, sub: verbinde(["Schule", p.schulart_text, p.adresse]), ars: p.ars,
        text: suchtext([p.name, p.schulnummer, p.adresse]), grenzen: () => punktGrenzen(lat ?? 49.95, lon ?? 7.45) });
      if (lat == null) { punkte.push({ status: p.status, halle: false, ars: p.ars, layer: null }); continue; }
      const st = STATUS[p.status] || STATUS.fehlt;
      const m = info(L.circleMarker([lat, lon], { radius: 6, renderer: svgRenderer, fillColor: st.farbe,
        fillOpacity: 0.9, color: p.halle_nah ? "#1a1a1a" : "#fff", weight: p.halle_nah ? 2.5 : 1.5 }), () => popup(p, lat, lon));
      m.on("popupopen", () => { kreisEbene.clearLayers(); L.circle([lat, lon], { radius: umkreis, color: st.farbe,
        weight: 1.5, fillOpacity: 0.05, interactive: false }).addTo(kreisEbene); });
      m.on("popupclose", () => kreisEbene.clearLayers());
      punkte.push({ status: p.status, halle: !!p.halle_nah, ars: p.ars, layer: m });
    }
    legende = L.control({ position: "topright" });
    legende.onAdd = () => {
      const div = panelDiv("filter");
      div.innerHTML = `<h1>Schulen</h1>`
        + `<button type="button" class="knopf2" data-schulen-modus="liste">Als Liste zeigen</button>`
        + `<div class="zusammenfassung"></div><h2>Sportstätte im Umkreis von ${zahl(umkreis)} m</h2>`
        + Object.entries(STATUS).filter(([k]) => k !== "ohne_lage").map(([k, s]) => `<label><input type="checkbox" data-st="${k}" checked>`
          + `<span class="swatch" style="border-radius:50%;background:${s.farbe}"></span>${esc(s.text)}${nSpan("s:" + k)}</label>`).join("")
        + `<h2>Halle im Umkreis</h2>`
        + `<label><input type="checkbox" data-halle="ja" checked><span class="swatch" style="border-radius:50%;background:#ccc;`
        + `border:2.5px solid #1a1a1a;box-sizing:border-box"></span>ja (dunkler Rand)${nSpan("h:ja")}</label>`
        + `<label><input type="checkbox" data-halle="nein" checked><span class="swatch" style="border-radius:50%;background:#ccc;`
        + `border:1.5px solid #fff;box-sizing:border-box"></span>nein${nSpan("h:nein")}</label>`
        + `<hr><span style="color:#666">Klick auf eine Schule zeigt den Umkreis und die Sportstätten darin.`
        + ` Lage der Schulen: OpenStreetMap (Nominatim).</span>`;
      div.querySelector("[data-schulen-modus]").addEventListener("click", () => wechsle("liste"));
      div.addEventListener("change", ev => {
        const d = ev.target.dataset;
        if (d.st) an[d.st] = ev.target.checked;
        if (d.halle) halleAn[d.halle] = ev.target.checked;
        aktualisiere();
      });
      return div;
    };
  }
  function aktualisiere() {
    ebene.clearLayers();
    for (const e of punkte) {
      if (e.layer && an[e.status] && halleAn[e.halle ? "ja" : "nein"] && imGebiet(e.ars)) ebene.addLayer(e.layer);
    }
    zeigeZahlen();
  }
  function zeigeZahlen() {
    const div = legende && legende.getContainer && legende.getContainer();
    if (!div) return;
    const zaehler = {};
    for (const e of punkte) {
      if (!imGebiet(e.ars)) continue;
      zaehler["s:" + e.status] = (zaehler["s:" + e.status] || 0) + 1;
      if (e.layer) zaehler["h:" + (e.halle ? "ja" : "nein")] = (zaehler["h:" + (e.halle ? "ja" : "nein")] || 0) + 1;
    }
    setzeZahlen(div, zaehler);
    const el = div.querySelector(".zusammenfassung");
    if (!ZUSAMMEN || !el) return;
    const summe = ZUSAMMEN.status.map(() => 0);
    for (const [ars, w] of Object.entries(ZUSAMMEN.je_gemeinde)) if (imGebiet(ars)) w.forEach((x, i) => { summe[i] += x; });
    if (!GEBIET) ZUSAMMEN.ohne_gemeinde.forEach((x, i) => { summe[i] += x; });
    const n = summe.reduce((a, b) => a + b, 0);
    el.innerHTML = `<h2>${zahl(n)} Schulen · ${esc(gebietName())}</h2>`
      + balken(ZUSAMMEN.status.map((s, i) => [s, summe[i]]), n, true);
  }
  function zeigeKarte() {
    ebene.addTo(karte); kreisEbene.addTo(karte); legende.addTo(karte);
    if (erstmals && !GEBIET && !ANSICHTEN.bestand && punkte.some(e => e.layer)) {
      karte.fitBounds(L.featureGroup(punkte.filter(e => e.layer).map(e => e.layer)).getBounds(), { padding: [20, 20] });
    }
    erstmals = false;
    aktualisiere();
  }
  function verbergeKarte() { karte.removeLayer(ebene); karte.removeLayer(kreisEbene); legende.remove(); }
  function wechsle(neu) {
    if (neu === modus) return;
    if (sichtbarJetzt) { if (modus === "liste") liste.verbergen(); else verbergeKarte(); }
    modus = neu;
    if (sichtbarJetzt) { if (modus === "liste") liste.zeigen(); else zeigeKarte(); }
    merkeZustand();
  }
  return {
    starte,
    zeigen() { sichtbarJetzt = true; if (modus === "liste") liste.zeigen(); else zeigeKarte(); },
    verbergen() { sichtbarJetzt = false; if (modus === "liste") liste.verbergen(); else verbergeKarte(); },
    aktualisiere: () => {},
    gebietGeaendert: () => { aktualisiere(); liste.gebietGeaendert(); },
    suchindex: () => such,
    zustand: () => (modus === "liste" ? ["modus=liste", liste.zustand()].filter(Boolean).join("&") : ""),
  };
}
