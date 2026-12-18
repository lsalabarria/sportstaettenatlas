// Ansicht „Karte“: der Datenbestand des Atlas (daten/) als Punkte mit Filtern und Popups.
import { ANLAGEN_GRUPPEN, anlagenGruppe, gruppenText } from "../daten/anlagen.js";
import { radiusFuerZoom, symbol, symbolFuerGruppe, symbolFuerKategorie, symbolFuerTyp, symbolPunkt } from "../karte/symbole.js";
import { feldText, modellFelder, nurEinheit } from "../daten/schema.js";
import {
  IN_KOMPLEX, SPORTKOMPLEXE, komplexName, komplexZeile, komplexeNachName,
} from "../daten/sportkomplexe.js";
import {
  STP_EBENEN, STP_JE_STAETTE, STUETZPUNKTE, stpPasst, stpZeile, stuetzpunkteNachName,
} from "../daten/stuetzpunkte.js";
import {
  GEBIET, NACH_S, gebietTitel, gemeindeName, grenzenVon, grenzlinienZeigen, imGebiet, setzeGebiet,
  umrissZeigen,
} from "../karte/gebiete.js";
import { haufen } from "../karte/haufen.js";
import {
  einpassen, hervorheben, info, karte, koord, nSpan, panelDiv, punktGrenzen, setzeZahlen, svgRenderer,
} from "../karte/karte.js";
import { esc, leer, schluesselName, suchtext, url, verbinde, zaehle, zahl } from "../lib/text.js";
import { sucheLeeren } from "./suche.js";
import { AKTIV, merkeZustand, zeige } from "./umschalten.js";
import { aendernLink } from "./vorschlag/links.js";

// Alle Sportstätten in einer Farbe: was man sucht, zeigen die Filter (viele Farben auf
// tausenden Punkten lassen sich nicht auseinanderhalten).
const PUNKT_FARBE = "#871D33";

// ---------- Ansicht „Karte“: der Datenbestand -------------------------------------------
// Art von Betreiber bzw. Eigentümer: aus der Angabe bei der Sportstätte oder dem Verzeichnis der
// Organisationen (webseite/bauen.py, betreiber_art); ohne Art "unbekannt", ohne Namen "ohne Angabe"
export const ARTEN = ["Verein", "Kommune", "sonstige", "unbekannt", "ohne Angabe"];
const ART_MEHRZAHL = { Verein: "Vereine", Kommune: "Kommunen", unbekannt: "Art unbekannt" };
export function artText(a) { return ART_MEHRZAHL[a] || a; }
export function artVon(p, rolle = "betreiber") {
  return p[rolle + "_art"] || (leer(p[rolle]) ? "ohne Angabe" : "unbekannt");
}

// Weitere Angaben einer Sportanlage als kurzer Text: alle Felder des Modells außer Typ, Name,
// IDs; Listen ohne, Einzelwerte mit Beschriftung („Baujahr 1998“)
function anlageDetails(a) {
  const einheiten = nurEinheit("Sportanlage");
  return modellFelder("Sportanlage")
    .filter(([k, p, , t]) => p.formular !== false && k !== "typ" && k !== "bezeichnung"
      && !einheiten.has(k) && feldText(p, t, a[k]))
    .map(([k, p, , t]) => (t.type === "array" && k !== "wettkampf" ? "" : p.title + " ")
      + feldText(p, t, a[k], a))
    .join(" · ");
}
// Anlagen einer Sportstätte nach Gruppe: [[Gruppe, [[Text, Anzahl, Typ, Angaben], …]], …]
function anlagenNachGruppe(liste) {
  const z = new Map();
  for (const a of liste) {
    const text = a.bezeichnung ? `${a.typ} (${a.bezeichnung})` : a.typ, details = anlageDetails(a);
    // Anlagen mit eigenen Angaben einzeln, sonst gleiche Typen zusammengefasst
    const k = text + (details ? `\u0000${a.id}` : "");
    const x = z.get(k) || { typ: a.typ, n: 0, text, details };
    x.n++; z.set(k, x);
  }
  const g = new Map();
  for (const { typ, n, text, details } of z.values()) {
    const k = anlagenGruppe(typ);
    if (!g.has(k)) g.set(k, []);
    g.get(k).push([text, n, typ, details]);
  }
  const reihe = ANLAGEN_GRUPPEN.map(x => x[0]);
  return [...g].sort((a, b) => reihe.indexOf(a[0]) - reihe.indexOf(b[0]));
}

// Umriss um eine Gruppe von Punkten [lat, lon]: konvexe Hülle von Kreisen (radiusM) um jeden
// Punkt – auch für einen oder zwei Punkte eine Fläche, die alle mit etwas Abstand umschließt.
export function gruppenUmriss(punkte, radiusM = 40) {
  const ecken = [];
  for (const [lat, lon] of punkte) {
    const dLat = radiusM / 111320, dLon = radiusM / (111320 * Math.cos(lat * Math.PI / 180));
    for (let i = 0; i < 16; i++) {
      const w = i * Math.PI / 8;
      ecken.push([lat + dLat * Math.sin(w), lon + dLon * Math.cos(w)]);
    }
  }
  ecken.sort((a, b) => a[1] - b[1] || a[0] - b[0]);
  const kreuz = (o, a, b) => (a[1] - o[1]) * (b[0] - o[0]) - (a[0] - o[0]) * (b[1] - o[1]);
  const haelfte = liste => {
    const h = [];
    for (const q of liste) {
      while (h.length >= 2 && kreuz(h[h.length - 2], h[h.length - 1], q) <= 0) h.pop();
      h.push(q);
    }
    h.pop();
    return h;
  };
  return [...haelfte(ecken), ...haelfte(ecken.slice().reverse())];
}

export function ansichtBestand(fc) {
  const arsVon = new Map();  // Punkt → Regionalschlüssel seiner Gemeinde
  const ebene = haufen({
    ars: layer => arsVon.get(layer) || null,
    name: (_, k) => (NACH_S[k] ? gebietTitel(NACH_S[k]) : ""),
    grenzen: (_, k) => (NACH_S[k] ? grenzenVon(NACH_S[k]) : null),
    umriss: umrissZeigen,
    grenzlinien: grenzlinienZeigen,
  });
  const eintraege = [];
  let offenId = "";  // ID der Sportstätte, deren Fenster offen ist
  for (const f of fc.features) {
    const p = f.properties, [lon, lat] = f.geometry.coordinates;
    // Anlagen: [Typ, Kurz-ID, Name?, {Angaben}?] → Objekte; p.anlagen bleibt die Liste der Typen
    const anlagen = (p.anlagen || []).map(a => ({ typ: a[0], id: a[1] || "", bezeichnung: a[2] || "", ...a[3] }));
    p.anlagen = anlagen.map(a => a.typ);
    const kat = p.kategorie || "ohne Kategorie";
    const e = { p, lat, lon, kat, art: artVon(p), an: false, typen: new Set(p.anlagen), anlagen,
      // Sportarten: die der Sportstätte und die ihrer Anlagen
      sp: new Set([...(p.sportarten || []), ...anlagen.flatMap(a => a.sportarten || [])]),
      betreiber: schluesselName(p.betreiber), eigentuemer: schluesselName(p.eigentuemer) };
    e.text = suchtext([p.name, p.adresse, p.kategorie, p.betreiber, p.eigentuemer, p.id,
      p.sportkomplex ? komplexName(p.sportkomplex) : "", ...(p.nutzer || []), ...e.sp, ...e.typen]);
    e.layer = info(hervorheben(symbolPunkt([lat, lon], symbolFuerKategorie(kat), { radius: 4, weight: 1,
      color: "#fff", fillColor: PUNKT_FARBE, fillOpacity: 0.95 })), () => tipBestand(e),
      () => tipBestand(e, true));
    if (p.ars) arsVon.set(e.layer, p.ars);
    // Punkt unter der Maus: derselbe Eintrag in der Trefferliste wird markiert
    e.layer.on("mouseover mouseout", ev => {
      const li = panelEl && panelEl.querySelector(`#b-treffer li[data-id="${CSS.escape(p.id)}"]`);
      if (li) li.classList.toggle("aktiv", ev.type === "mouseover");
    });
    // offenes Fenster einer Sportstätte steht in der Adresse (#id=…): Link darauf öffnet es wieder
    e.layer.on("popupopen", () => { offenId = p.id; merkeZustand(); });
    e.layer.on("popupclose", () => { if (offenId === p.id) { offenId = ""; merkeZustand(); } });
    eintraege.push(e);
  }
  // Nah herangezoomt größere Punkte mit dem Symbol der Kategorie
  function setzeRadius() {
    const r = radiusFuerZoom(karte.getZoom());
    for (const e of eintraege) if (e.layer.options.basisRadius !== r) { e.layer.options.basisRadius = r; e.layer.setRadius(r); }
  }
  karte.on("zoomend", setzeRadius);
  setzeRadius();
  // Zahl der Sportstätten je Kategorie, Sportart und Anlagentyp (ganzes Land)
  const katAlle = zaehle(eintraege.map(e => e.kat));
  const spAlle = zaehle(eintraege.flatMap(e => [...e.sp]));
  const anAlle = zaehle(eintraege.flatMap(e => [...e.typen]));
  const katAn = {}, artAn = {};
  for (const k of Object.keys(katAlle)) katAn[k] = true;
  for (const a of ARTEN) artAn[a] = true;
  const sportWahl = new Set(), anlagenWahl = new Set();
  let komplexWahl = "";  // "": alle, IN_KOMPLEX: in irgendeinem Sportkomplex, sonst dessen ID
  let stpWahl = "";  // Stützpunkte: "", "*", "e:<Ebene>" oder die ID (stpPasst)
  let betreiberWahl = null;  // { rolle, schluessel, name }
  let textWahl = "", textWorte = [];  // Suche mit Enter: nur Sportstätten mit allen Wörtern

  const mitEinem = (wahl, menge) => { for (const x of wahl) if (menge.has(x)) return true; return false; };
  // Die Filter je Gruppe (Schlüssel wie bei den Zahlen: k: Kategorie, a: Art des Betreibers,
  // s: Sportart, t: Sportanlagen, ko: Sportkomplex, sp: Stützpunkt; dazu Organisation und Suche)
  const FILTER = {
    k: e => katAn[e.kat],
    a: e => artAn[e.art],
    org: e => !betreiberWahl || (betreiberWahl.ids ? betreiberWahl.ids.has(e.p.id)
      : e[betreiberWahl.rolle] === betreiberWahl.schluessel),
    s: e => !sportWahl.size || mitEinem(sportWahl, e.sp),
    t: e => !anlagenWahl.size || mitEinem(anlagenWahl, e.typen),
    ko: e => !komplexWahl || !!(komplexWahl === IN_KOMPLEX ? e.p.sportkomplex
      : e.p.sportkomplex === komplexWahl),
    sp: e => !stpWahl || stpPasst(e.p.id, stpWahl),
    q: e => !textWorte.length || textWorte.every(w => e.text.includes(w)),
  };
  const FILTER_N = Object.entries(FILTER);
  function passt(e) {
    if (!imGebiet(e.p.ars)) return false;
    for (const [, f] of FILTER_N) if (!f(e)) return false;
    return true;
  }
  // Filter in der erweiterten Suche (nicht Suche, Gebiet, Organisation – die stehen sichtbar oben)
  const filterErweitert = () => !!(sportWahl.size || anlagenWahl.size || komplexWahl || stpWahl
    || Object.values(katAn).some(v => !v) || Object.values(artAn).some(v => !v));
  // Ist irgendein Filter gesetzt (auch ein Gebiet)? Dann steht unter dem Filter die Liste.
  const filterAktiv = () => !!(GEBIET || betreiberWahl || textWorte.length || sportWahl.size
    || anlagenWahl.size || komplexWahl || stpWahl || Object.values(katAn).some(v => !v)
    || Object.values(artAn).some(v => !v));
  // Sportkomplexe: ist einer (oder „nur in einem Sportkomplex“) gewählt, umrandet ein schwarzer
  // Umriss die Sportstätten jedes gezeigten Komplexes – so sieht man, was zusammengehört.
  // Neu gezeichnet in aktualisiere() (auch nach jedem Verschieben und Zoomen der Karte).
  const komplexEbene = L.layerGroup();
  const ringEbene = L.layerGroup().addTo(karte);  // Ring um den Treffer unter der Maus
  let erwZeigen = () => {};  // erweiterte Suche auf- oder zuklappen (steht, sobald das Panel da ist)
  function zeichneKomplexe() {
    komplexEbene.clearLayers();
    if (!komplexWahl) return;
    const gruppen = new Map();
    for (const e of eintraege) {
      if (!e.an || !e.p.sportkomplex) continue;
      if (!gruppen.has(e.p.sportkomplex)) gruppen.set(e.p.sportkomplex, []);
      gruppen.get(e.p.sportkomplex).push([e.lat, e.lon]);
    }
    // Abstand des Umrisses: mindestens 40 m, beim Herauszoomen etwa 14 Pixel
    const mitte = karte.getCenter().lat, mpp = 40075016 * Math.cos(mitte * Math.PI / 180) / (256 * 2 ** karte.getZoom());
    const radius = Math.max(40, 14 * mpp);
    for (const [id, punkte] of gruppen) {
      L.polygon(gruppenUmriss(punkte, radius), { renderer: svgRenderer, color: "#111", weight: 2.5, fillColor: "#111", fillOpacity: 0.05 })
        .bindTooltip(esc(komplexName(id)), { sticky: true }).addTo(komplexEbene);
    }
  }
  let zahlEl = null;
  function aktualisiere() {
    let n = 0, gebiet = 0;
    for (const e of eintraege) {
      const soll = passt(e);
      if (soll) n++;
      if (imGebiet(e.p.ars)) gebiet++;
      if (soll !== e.an) { e.an = soll; if (soll) ebene.addLayer(e.layer); else ebene.removeLayer(e.layer); }
    }
    if (zahlEl) zahlEl.textContent = n === gebiet ? `${zahl(n)} Sportstätten`
      : `${zahl(n)} von ${zahl(gebiet)} Sportstätten`;
    zeichneKomplexe();
    zaehleGebiet();
    zeigeErgebnis();
    // ein Filter, den man nicht sieht (z. B. über „alle auf der Karte“ gesetzt): aufklappen
    if (filterErweitert()) erwZeigen(true);
    return n;
  }
  // Liste der passenden Sportstätten unter dem Filter, wie im alten Atlas: erst nur die Namen,
  // mit „Mehr Details anzeigen“ auch Kategorie, Ort, Zahl der Sportanlagen und ID
  const ERWEITERT = "sportstaettenatlas.erweiterteSuche";
  let LISTE_SCHRITT = 100, mehrDetails = false, listeZeigen = LISTE_SCHRITT, listeTreffer = [];
  function zeigeErgebnis() {
    const el = panelEl && panelEl.querySelector("#b-ergebnis");
    if (!el) return;
    if (!filterAktiv()) { el.hidden = true; el.innerHTML = ""; return; }
    listeTreffer = eintraege.filter(e => e.an)
      .sort((a, b) => (a.p.name || a.kat).localeCompare(b.p.name || b.kat, "de"));
    const zeile = (e, i) => {
      const n = e.anlagen.length;
      return `<li data-id="${esc(e.p.id)}"><button type="button" data-treffer="${i}">`
        + `${esc(e.p.name || e.kat)}</button>` + (mehrDetails
        ? `<small>${esc(verbinde([e.p.kategorie, e.p.ort || e.p.adresse,
          n === 1 ? "1 Sportanlage" : `${zahl(n)} Sportanlagen`]))}</small>`
          + `<small class="koord">${esc(e.p.id)}</small>` : "") + "</li>";
    };
    const rest = listeTreffer.length - listeZeigen;
    el.hidden = false;
    el.innerHTML = `<div class="ergebnis-kopf"><h2>Suchergebnisse</h2>`
      + `<button type="button" data-details-umschalten aria-controls="b-treffer">`
      + `${mehrDetails ? "Weniger Details" : "Mehr Details anzeigen"}</button></div>`
      + (listeTreffer.length ? `<ul class="ergebnis${mehrDetails ? " mehr" : ""}" id="b-treffer">`
        + listeTreffer.slice(0, listeZeigen).map(zeile).join("") + `</ul>`
        : `<div class="hinweis">Keine Sportstätte passt zum Filter.</div>`)
      + (rest > 0 ? `<button type="button" data-weitere>weitere ${zahl(Math.min(rest, LISTE_SCHRITT))} `
        + `von ${zahl(rest)} anzeigen</button>` : "");
  }
  // Zahlen im Filter: Sportstätten im gewählten Gebiet, die zu Suche und allen übrigen Filtern
  // passen – je Gruppe ohne ihren eigenen Filter (sonst stünde bei nicht gewählten Kategorien 0).
  // Eine Sportstätte, die an genau einem Filter scheitert, zählt nur in dessen Gruppe.
  function zaehleGebiet() {
    if (!panelEl) return;
    const z = {};
    const plus = k => { z[k] = (z[k] || 0) + 1; };
    for (const e of eintraege) {
      if (!imGebiet(e.p.ars)) continue;
      let scheitert = null, mehr = false;
      for (const [g, f] of FILTER_N) {
        if (f(e)) continue;
        if (scheitert) { mehr = true; break; }
        scheitert = g;
      }
      if (mehr) continue;
      const zaehlt = g => !scheitert || scheitert === g;
      if (zaehlt("k")) plus("k:" + e.kat);
      if (zaehlt("a")) plus("a:" + e.art);
      if (zaehlt("ko") && e.p.sportkomplex) { plus("ko:" + IN_KOMPLEX); plus("ko:" + e.p.sportkomplex); }
      if (zaehlt("sp")) {
        const sp = STP_JE_STAETTE.get(e.p.id) || [];
        if (sp.length) plus("sp:*");
        for (const eb of new Set(sp.map(x => x.ebene))) plus("sp:e:" + eb);
        for (const x of sp) plus("sp:" + x.id);
      }
      if (zaehlt("s")) for (const s of e.sp) plus("s:" + s);
      if (zaehlt("t")) {
        const gruppen = new Set();
        for (const t of e.typen) { plus("t:" + t); gruppen.add(anlagenGruppe(t)); }
        for (const g of gruppen) plus("g:" + g);
      }
    }
    setzeZahlen(panelEl, z);
  }

  // Filter-Panel
  const panel = L.control({ position: "leiste" });
  let panelEl = null;
  function anlagenFilterHtml() {
    const typenJe = {};
    for (const t of Object.keys(anAlle)) (typenJe[anlagenGruppe(t)] ??= []).push(t);
    const gruppen = ANLAGEN_GRUPPEN.filter(([g]) => typenJe[g]);
    if (!gruppen.length) return "";
    return `<details class="anlagen-filter"><summary>Sportanlagen darin <span id="b-an-n"></span></summary>`
      + `<div class="hinweis">Eine Sportstätte enthält eine oder mehrere Sportanlagen. Auswahl: `
      + `Sportstätten mit mindestens einer davon. Zahl = Sportstätten.</div>`
      + `<input type="search" placeholder="Sportanlage suchen, z. B. Rundlaufbahn" aria-label="Sportanlage suchen">`
      + `<div class="an-liste">` + gruppen.map(([g, text]) => {
        const typen = typenJe[g].sort((a, b) => anAlle[b] - anAlle[a]);
        return `<div class="an-gruppe" data-gruppe="${esc(g)}"><div class="an-kopf">`
          + `<button type="button" class="auf" aria-expanded="false" title="Typen zeigen">▸</button>`
          + `<label><input type="checkbox" data-ag="${esc(g)}">${symbol(symbolFuerGruppe(g))}<b>${esc(text)}</b>${nSpan("g:" + g)}</label></div>`
          + `<div class="an-typen" hidden>` + typen.map(t => `<label data-text="${esc(t.toLowerCase())}">`
            + `<input type="checkbox" data-t="${esc(t)}">${symbol(symbolFuerTyp(t))}${esc(t)}${nSpan("t:" + t)}</label>`).join("")
          + `</div></div>`;
      }).join("") + `</div><div class="knoepfe"><button type="button" data-keine="an">Auswahl aufheben</button></div></details>`;
  }
  panel.onAdd = () => {
    const div = panelEl = panelDiv("filter");
    const kats = Object.keys(katAlle).sort((a, b) => katAlle[b] - katAlle[a]);
    const sps = Object.keys(spAlle).sort((a, b) => a.localeCompare(b, "de"));
    div.innerHTML = `<h1 id="b-zahl"></h1><div id="b-chip"></div>`
      + `<button type="button" class="erweitert" aria-expanded="false" aria-controls="b-erweitert">`
      + `Erweiterte Suche anzeigen</button>`
      + `<div class="erweiterte" id="b-erweitert" hidden>`
      + `<details><summary>Sportstätten nach Kategorie <span id="b-kat-n"></span></summary><div class="knoepfe">`
      + `<button type="button" data-alle="kat">alle</button><button type="button" data-keine="kat">keine</button></div>`
      + kats.map(k => `<label><input type="checkbox" data-k="${esc(k)}" checked>`
        + `${symbol(symbolFuerKategorie(k))}${esc(k)}${nSpan("k:" + k)}</label>`).join("")
      + `</details>`
      + anlagenFilterHtml()
      + `<details><summary>Betreiber</summary>`
      + ARTEN.filter(a => eintraege.some(e => e.art === a)).map(a => `<label><input type="checkbox" data-a="${a}" checked>`
        + `${artText(a)}${nSpan("a:" + a)}</label>`).join("")
      + `<div class="hinweis">Art bei der Sportstätte oder im Verzeichnis der Organisationen angegeben; sonst unbekannt</div></details>`
      + (sps.length ? `<details><summary>Sportarten <span id="b-sp-n"></span></summary>`
        + `<input type="search" placeholder="Sportart suchen" aria-label="Sportart suchen">`
        + `<div class="sp-liste">` + sps.map(s => `<label data-text="${esc(s.toLowerCase())}">`
          + `<input type="checkbox" data-s="${esc(s)}">${esc(s)}${nSpan("s:" + s)}</label>`).join("")
        + `</div><div class="knoepfe"><button type="button" data-keine="sp">Auswahl aufheben</button></div>`
        + `<div class="hinweis">Ohne Auswahl: alle. Mit Auswahl: Sportstätten mit mindestens einer davon.</div></details>`
        : "")
      + `<details><summary>Sportkomplexe <span id="b-ko-n"></span></summary>`
        + `<label><input type="radio" name="b-ko" data-ko="" checked>alle, mit und ohne Sportkomplex</label>`
        + `<label><input type="radio" name="b-ko" data-ko="${IN_KOMPLEX}">nur in einem Sportkomplex${nSpan("ko:" + IN_KOMPLEX)}</label>`
        + `<div class="hinweis">Gewählte Sportkomplexe sind auf der Karte schwarz umrandet.</div>`
        + `<input type="search" placeholder="Sportkomplex suchen" aria-label="Sportkomplex suchen">`
        + `<div class="ko-liste">` + komplexeNachName().map(k => `<label data-text="${esc(k.name.toLowerCase())}">`
          + `<input type="radio" name="b-ko" data-ko="${esc(k.id)}">${esc(k.name)}${nSpan("ko:" + k.id)}</label>`).join("")
          + (SPORTKOMPLEXE.size ? "" : `<div class="hinweis">Noch keine Sportkomplexe eingetragen.</div>`)
        + `</div><div class="hinweis">Mehrere Sportstätten an einem Ort, z. B. ein Sportzentrum</div></details>`
      + `<details><summary>Stützpunkte <span id="b-stp-n"></span></summary>`
        + `<label><input type="radio" name="b-sp" data-sp="" checked>alle, mit und ohne Stützpunkt</label>`
        + `<label><input type="radio" name="b-sp" data-sp="*">nur an einem Stützpunkt${nSpan("sp:*")}</label>`
        + STP_EBENEN.map(([eb, t]) => `<label><input type="radio" name="b-sp" data-sp="e:${eb}">nur ${t}${nSpan("sp:e:" + eb)}</label>`).join("")
        + `<input type="search" placeholder="Stützpunkt suchen" aria-label="Stützpunkt suchen">`
        + `<div class="ko-liste sp-liste-st">` + stuetzpunkteNachName().map(x => `<label data-text="${esc(x.name.toLowerCase())}">`
          + `<input type="radio" name="b-sp" data-sp="${esc(x.id)}">${esc(x.name)}${nSpan("sp:" + x.id)}</label>`).join("")
          + (STUETZPUNKTE.size ? "" : `<div class="hinweis">Noch keine Stützpunkte eingetragen.</div>`)
        + `</div><div class="hinweis">Olympia-, Bundes- und Landesstützpunkte des Leistungssports</div></details>`
      + `</div><div id="b-ergebnis" hidden></div>`
      + `<div class="hinweis">Klick auf einen Punkt: Angaben bleiben stehen · Rechtsklick: Koordinaten</div>`;
    zahlEl = div.querySelector("#b-zahl");
    // Erweiterte Suche (die Filter): zu Beginn zu; offen oder zu merkt sich der Browser
    const erw = div.querySelector(".erweitert");
    erwZeigen = auf => {
      div.querySelector(".erweiterte").hidden = !auf;
      erw.setAttribute("aria-expanded", auf);
      erw.textContent = auf ? "Erweiterte Suche ausblenden" : "Erweiterte Suche anzeigen";
    };
    try { erwZeigen(localStorage.getItem(ERWEITERT) === "1"); } catch { /* ohne Speicher: zu */ }
    erw.addEventListener("click", () => {
      const auf = div.querySelector(".erweiterte").hidden;
      erwZeigen(auf);
      try { localStorage.setItem(ERWEITERT, auf ? "1" : "0"); } catch { /* egal */ }
    });
    // Liste: Klick öffnet die Sportstätte auf der Karte; Details und „weitere“ umschalten
    div.querySelector("#b-ergebnis").addEventListener("click", ev => {
      const a = ev.target.closest("[data-treffer]");
      if (a) { zeigeImErgebnis(listeTreffer[+a.dataset.treffer]); return; }
      if (ev.target.closest("[data-details-umschalten]")) { mehrDetails = !mehrDetails; zeigeErgebnis(); }
      if (ev.target.closest("[data-weitere]")) { listeZeigen += LISTE_SCHRITT; zeigeErgebnis(); }
    });
    // Über einem Treffer: Ring um seinen Punkt (auch wenn er gerade in einem Haufen steckt)
    const ergebnisEl = div.querySelector("#b-ergebnis");
    const ring = (li, an) => {
      ringEbene.clearLayers();
      const e = li && listeTreffer[+li.querySelector("[data-treffer]").dataset.treffer];
      if (an && e) L.circleMarker([e.lat, e.lon], { radius: 13, color: "#185FA5", weight: 3,
        fill: false, interactive: false }).addTo(ringEbene);
    };
    ergebnisEl.addEventListener("mouseover", ev => ring(ev.target.closest("li[data-id]"), true));
    ergebnisEl.addEventListener("mouseleave", () => ring(null, false));
    ergebnisEl.addEventListener("focusin", ev => ring(ev.target.closest("li[data-id]"), true));
    // Mit der Tastatur: Enter schaltet Häkchen und Auswahlknöpfe wie ein Klick; in einem
    // Suchfeld des Filters wählt Enter den ersten sichtbaren Treffer
    div.addEventListener("keydown", ev => {
      if (ev.key !== "Enter") return;
      const t = ev.target;
      if (t.matches("input[type=checkbox], input[type=radio]")) { ev.preventDefault(); t.click(); return; }
      if (t.matches("input[type=search]")) {
        ev.preventDefault();
        const erster = [...t.parentElement.querySelectorAll("label")].find(l => !l.hidden
          && !l.closest("[hidden]") && l.querySelector("input:not(:checked)"));
        if (erster) erster.querySelector("input").click();
      }
    });
    // Häkchen: bei jeder Änderung `setze(Häkchen)` aufrufen, dann Karte und Zähler erneuern
    const beiAenderung = (auswahl, setze) => div.querySelectorAll(auswahl).forEach(cb =>
      cb.addEventListener("change", () => { setze(cb); zeigeWahl(); aktualisiere(); }));
    const schalte = (menge, wert, an) => { if (an) menge.add(wert); else menge.delete(wert); };
    beiAenderung("input[data-k]", cb => { katAn[cb.dataset.k] = cb.checked; });
    beiAenderung("input[data-a]", cb => { artAn[cb.dataset.a] = cb.checked; });
    beiAenderung("input[data-s]", cb => schalte(sportWahl, cb.dataset.s, cb.checked));
    beiAenderung("input[data-ko]", cb => { if (cb.checked) komplexWahl = cb.dataset.ko; });
    beiAenderung("input[data-sp]", cb => { if (cb.checked) stpWahl = cb.dataset.sp; });
    div.querySelectorAll(".ko-liste").forEach(liste => {
      const such = liste.previousElementSibling;
      such.addEventListener("input", () => {
        const q = such.value.trim().toLowerCase();
        liste.querySelectorAll("label").forEach(l => { l.hidden = q && !l.dataset.text.includes(q); });
      });
    });
    // Sportanlagen: Gruppe wählt alle ihre Typen, einzelne Typen nach Aufklappen
    beiAenderung("input[data-t]", cb => schalte(anlagenWahl, cb.dataset.t, cb.checked));
    beiAenderung("input[data-ag]", cb => cb.closest(".an-gruppe").querySelectorAll("input[data-t]")
      .forEach(t => schalte(anlagenWahl, t.dataset.t, cb.checked)));
    const klappe = (gruppe, auf) => {
      gruppe.querySelector(".an-typen").hidden = !auf;
      const b = gruppe.querySelector(".auf");
      b.textContent = auf ? "▾" : "▸"; b.setAttribute("aria-expanded", auf);
    };
    div.querySelectorAll(".an-gruppe .auf").forEach(b => b.addEventListener("click", () => {
      const g = b.closest(".an-gruppe"); klappe(g, g.querySelector(".an-typen").hidden); }));
    div.querySelectorAll("[data-alle],[data-keine]").forEach(b => b.addEventListener("click", () => {
      const an = !!b.dataset.alle, was = b.dataset.alle || b.dataset.keine;
      if (was === "kat") {
        div.querySelectorAll("input[data-k]").forEach(cb => { cb.checked = an; katAn[cb.dataset.k] = an; });
      } else if (was === "an") {
        anlagenWahl.clear();
      } else {
        sportWahl.clear();
      }
      zeigeWahl(); aktualisiere();
    }));
    const suchSp = div.querySelector(".sp-liste") && div.querySelector(".sp-liste").previousElementSibling;
    if (suchSp) suchSp.addEventListener("input", () => {
      const q = suchSp.value.trim().toLowerCase();
      div.querySelectorAll(".sp-liste label").forEach(l => { l.hidden = q && !l.dataset.text.includes(q); });
    });
    const suchAn = div.querySelector(".anlagen-filter input[type=search]");
    if (suchAn) suchAn.addEventListener("input", () => {
      const q = suchAn.value.trim().toLowerCase();
      div.querySelectorAll(".an-gruppe").forEach(g => {
        let treffer = 0;
        g.querySelectorAll(".an-typen label").forEach(l => {
          const ok = !q || l.dataset.text.includes(q);
          l.hidden = !ok; if (ok) treffer++;
        });
        g.hidden = q && !treffer;
        klappe(g, !!q && treffer > 0);
      });
    });
    zeigeChip();
    zeigeWahl();
    zaehleGebiet();
    aktualisiere();
    return div;
  };
  // Häkchen und Zähler passend zur Auswahl (auch nach Klick im Popup)
  function zeigeWahl() {
    if (!panelEl) return;
    panelEl.querySelectorAll("input[data-s]").forEach(c => { c.checked = sportWahl.has(c.dataset.s); });
    panelEl.querySelectorAll("input[data-t]").forEach(c => { c.checked = anlagenWahl.has(c.dataset.t); });
    panelEl.querySelectorAll("input[data-ko]").forEach(c => { c.checked = c.dataset.ko === komplexWahl; });
    panelEl.querySelectorAll("input[data-sp]").forEach(c => { c.checked = c.dataset.sp === stpWahl; });
    const stpN = panelEl.querySelector("#b-stp-n");
    if (stpN) stpN.textContent = !stpWahl ? "" : stpWahl === "*" ? "(nur an einem)"
      : stpWahl.startsWith("e:") ? `(${STP_EBENEN.find(x => "e:" + x[0] === stpWahl)[1]})`
      : `(${(STUETZPUNKTE.get(stpWahl) || {}).name || stpWahl})`;
    const koN = panelEl.querySelector("#b-ko-n");
    if (koN) koN.textContent = !komplexWahl ? "" : komplexWahl === IN_KOMPLEX ? "(nur in einem)"
      : `(${komplexName(komplexWahl)})`;
    panelEl.querySelectorAll("input[data-ag]").forEach(cb => {
      const typen = [...cb.closest(".an-gruppe").querySelectorAll("input[data-t]")];
      const n = typen.filter(t => t.checked).length;
      cb.checked = n > 0 && n === typen.length;
      cb.indeterminate = n > 0 && n < typen.length;
    });
    const spN = panelEl.querySelector("#b-sp-n"), anN = panelEl.querySelector("#b-an-n");
    const katN = panelEl.querySelector("#b-kat-n"), aus = Object.values(katAn).filter(v => !v).length;
    if (katN) katN.textContent = aus ? `(${zahl(aus)} ausgeblendet)` : "(alle)";
    if (spN) spN.textContent = sportWahl.size ? `(${sportWahl.size} gewählt)` : "";
    if (anN) anN.textContent = anlagenWahl.size ? `(${anlagenWahl.size} gewählt)` : "";
  }
  function zeigeChip() {
    const el = panelEl && panelEl.querySelector("#b-chip");
    if (!el) return;
    el.innerHTML = (betreiberWahl ? `<div class="chip">${{ betreiber: "Betreiber", eigentuemer: "Eigentümer",
      nutzer: "Nutzer" }[betreiberWahl.rolle]}: <b>${esc(betreiberWahl.name)}</b> `
      + `<button type="button" data-weg="betreiber" title="Filter aufheben">× aufheben</button></div>` : "")
      + (textWahl ? `<div class="chip">Suche: <b>${esc(textWahl)}</b> `
        + `<button type="button" data-weg="text" title="Suche aufheben">× aufheben</button></div>` : "");
    el.querySelectorAll("button[data-weg]").forEach(b => b.addEventListener("click", () => {
      if (b.dataset.weg === "text") { setzeText(""); sucheLeeren(); return; }
      betreiberWahl = null; zeigeChip(); aktualisiere();
    }));
  }
  // Suche setzen (Enter) oder aufheben (""): danach so zoomen, dass alle passenden bzw. wieder
  // alle Sportstätten zu sehen sind; das Aufheben einer leeren Suche lässt die Karte, wie sie ist.
  // Passt keine Sportstätte, bleibt alles beim Alten (die Suche fragt dann nach Orten): 0
  function setzeText(q) {
    const vorher = textWahl;
    const neu = (t) => {
      textWahl = t.trim(); textWorte = suchtext([textWahl]).split(/\s+/).filter(Boolean);
      listeZeigen = LISTE_SCHRITT;
      zeigeChip();
      return aktualisiere();
    };
    const n = neu(q);
    if (q.trim() && !n) { neu(vorher); return 0; }
    if (n && (textWahl || vorher)) {
      const pkte = eintraege.filter(e => e.an).map(e => [e.lat, e.lon]);
      const passen = () => einpassen(L.latLngBounds(pkte), { rand: 30, maxZoom: 16 });
      // läuft noch ein Zoom (z. B. der beim Öffnen), ignoriert Leaflet einen neuen: danach
      if (karte._animatingZoom) karte.once("zoomend", passen); else passen();
    }
    return n;
  }

  // Ein gesuchter Eintrag soll sichtbar werden, auch wenn Filter ihn gerade ausblenden
  function filterZurueck() {
    betreiberWahl = null; sportWahl.clear(); anlagenWahl.clear(); komplexWahl = ""; stpWahl = "";
    textWahl = ""; textWorte = [];
    for (const k in katAn) katAn[k] = true;
    for (const a in artAn) artAn[a] = true;
    if (panelEl) panelEl.querySelectorAll("input[data-k],input[data-a]").forEach(c => { c.checked = true; });
    zeigeChip(); zeigeWahl();
  }
  // aus der Liste: auf die Sportstätte zoomen und ihr Fenster öffnen
  function zeigeImErgebnis(e) {
    if (!e) return;
    karte.setView([e.lat, e.lon], Math.max(karte.getZoom(), 16), { animate: false });
    if (e.an) { ebene.einzeln(e.layer); e.layer.openPopup(); }
  }
  function oeffne(e) {
    if (!imGebiet(e.p.ars)) setzeGebiet(null, false);
    if (!passt(e)) filterZurueck();
    aktualisiere();
    if (e.an) { ebene.einzeln(e.layer); e.layer.openPopup(); }
  }
  // Klick auf eine Anlage im Popup: alle Sportstätten mit dieser Anlage zeigen
  function nurAnlage(typ) {
    karte.closePopup();
    anlagenWahl.clear(); anlagenWahl.add(typ);
    zeigeWahl(); aktualisiere();
  }
  // Klick auf „alle auf der Karte“ beim Sportkomplex: nur seine Sportstätten, auf sie zoomen
  document.addEventListener("click", ev => {
    const a = ev.target.closest("[data-nur-komplex]");
    if (!a || AKTIV !== "bestand") return;
    ev.preventDefault();
    karte.closePopup();
    komplexWahl = a.dataset.nurKomplex;
    zeigeWahl(); aktualisiere();
    const pkte = eintraege.filter(e => e.an).map(e => [e.lat, e.lon]);
    if (pkte.length) einpassen(L.latLngBounds(pkte).pad(0.3), { maxZoom: 18 });
  });
  document.addEventListener("click", ev => {
    const a = ev.target.closest("[data-nur-anlage]");
    if (!a || AKTIV !== "bestand") return;
    ev.preventDefault();
    nurAnlage(a.dataset.nurAnlage);
  });

  // Fenster (Klick) bzw. mit kurz die Vorschau beim Darüberfahren: dort nur zum Lesen, ohne
  // Links (klicken geht dort nicht), ohne ID, Koordinaten, „Angaben“ und „Vorschlag“
  function tipBestand(e, kurz = false) {
    const p = e.p, z = [];
    const zeile = (l, v) => { if (!leer(v)) z.push(`<tr><td>${esc(l)}</td><td>${v}</td></tr>`); };
    // Zeilen in der Reihenfolge des Datenmodells; der Name steht in der Überschrift
    for (const [k, f, , t] of modellFelder("Sportstaette")) {
      if (k === "name" || k === "id" || f.formular === false || t.ref === "Lage") continue;
      if (k === "kategorie") {
        zeile(f.title, leer(p.kategorie) ? "" : esc(p.kategorie));
      } else if (t.ref) {  // Adresse: als ein Text, dazu das Gebiet
        zeile(f.title, leer(p[k]) ? "" : esc(p[k]));
        zeile("Gebiet", esc(gemeindeName(p.ars)));
      } else if (f.widget === "sportkomplex") {
        zeile(f.title, leer(p[k]) ? "" : kurz ? esc(komplexName(p[k])) : komplexZeile(p[k], p.id));
      } else if (f.widget === "url" && kurz) {
        zeile(f.title, leer(p[k]) ? "" : esc(p[k]));
      } else if (f.widget === "url") {
        zeile(f.title, leer(p[k]) ? "" : `<a href="${esc(url(p[k]))}" target="_blank" `
          + `rel="noopener">${esc(p[k])}</a>`);
      } else {
        const text = esc(feldText(f, t, p[k]));
        zeile(f.title, text);
      }
    }
    zeile("Stützpunkte", stpZeile(p.id));
    if (!kurz) zeile("ID", leer(p.id) ? "" : `<span class="koord">${esc(p.id)}</span>`);
    const n = (p.anlagen || []).length;
    const anlagen = n ? `<div class="anlagen-tip"><h4>${n === 1 ? "1 Sportanlage" : `${n} Sportanlagen`}</h4>`
      + anlagenNachGruppe(e.anlagen).map(([g, typen]) => `<div>${symbol(symbolFuerGruppe(g))}<span class="gr">${esc(gruppenText(g))}</span> `
        + typen.map(([text, k, t, d]) => (kurz ? `<span>` : `<a href="#" data-nur-anlage="${esc(t)}" `
          + `title="Alle Sportstätten mit ${esc(t)} zeigen">`) + `${k > 1 ? `${k}× ` : ""}${esc(text)}`
          + (kurz ? `</span>` : `</a>`)
          + (d ? ` <span class="details">(${esc(d)})</span>` : "")).join(", ") + `</div>`).join("")
      + `</div>` : `<div class="anlagen-tip leer">Keine Sportanlagen eingetragen</div>`;
    const kopf = `<div class="tip"><h3>${symbol(symbolFuerKategorie(e.kat), e.kat)}`
      + `${esc(p.name || p.kategorie || "Sportstätte")}</h3>${anlagen}`;
    if (kurz) {
      return kopf + `<table class="meta">${z.join("")}</table>`
        + `<div class="hinweis">Klicken für alle Angaben, Links und Vorschläge</div></div>`;
    }
    const alle = `<tr><td>Angaben</td><td><a href="#" data-details="${esc(p.id)}">alle Angaben ansehen</a></td></tr>`;
    return kopf + `<table class="meta">${z.join("")}${koord(e.lat, e.lon)}${alle}${aendernLink(p.id)}</table></div>`;
  }

  const such = eintraege.map(e => ({
    titel: e.p.name || e.kat, sub: verbinde([e.p.kategorie, e.p.adresse, e.p.betreiber]),
    text: e.text,
    grenzen: () => punktGrenzen(e.lat, e.lon),
    oeffne: () => oeffne(e),
    ars: e.p.ars,
  }));
  let erstmals = true;
  return {
    titel: "Karte",
    eintraege,
    zeigen() {
      komplexEbene.addTo(karte); ebene.addTo(karte); panel.addTo(karte); aktualisiere();
      const start = erstmals && this.startId;  // #id=… beim Laden: gleich diese Sportstätte
      if (erstmals && !start && !GEBIET && eintraege.length) {
        einpassen(L.latLngBounds(eintraege.map(e => [e.lat, e.lon])));
      }
      erstmals = false;
      if (start && !this.oeffneId(start) && !GEBIET && eintraege.length) {  // unbekannte ID
        einpassen(L.latLngBounds(eintraege.map(e => [e.lat, e.lon])));
      }
    },
    verbergen() { ebene.remove(); komplexEbene.remove(); ringEbene.clearLayers(); panel.remove(); },
    zustand: () => (offenId ? `id=${encodeURIComponent(offenId)}` : ""),
    // Sportstätte über ihre ID (auch die ersten 8 Zeichen) auf der Karte öffnen (#id=… beim Laden)
    oeffneId(id) {
      const e = eintraege.find(x => x.p.id === id)
        || (id.length >= 8 ? eintraege.find(x => x.p.id.startsWith(id)) : null);
      if (e) this.zeigeEintrag(e);
      return !!e;
    },
    gebietGeaendert() { aktualisiere(); },
    // Suche mit Enter (Suchfeld oben in der Leiste): nur passende Sportstätten; Zahl der Treffer
    textFilter: q => setzeText(q),
    textWert: () => textWahl,
    listeSchritt(n) { LISTE_SCHRITT = listeZeigen = n; zeigeErgebnis(); },  // für Tests
    suchindex: () => such,
    // Sportstätten einer Organisation zeigen; ids: die Sportstätten (sonst über den Namen)
    zeigeBetreiber(rolle, schluessel, name, ids = null) {
      betreiberWahl = { rolle, schluessel, name, ids };
      zeige("bestand").then(() => {
        zeigeChip();
        aktualisiere();
        const pkte = eintraege.filter(e => e.an).map(e => [e.lat, e.lon]);
        if (pkte.length) einpassen(L.latLngBounds(pkte).pad(0.15), { maxZoom: 16 });
      });
    },
    // nur die Sportstätten eines Stützpunkts zeigen und auf sie zoomen
    zeigeStuetzpunkt(id) {
      zeige("bestand").then(() => {
        stpWahl = id;
        zeigeWahl(); aktualisiere();
        const pkte = eintraege.filter(e => e.an).map(e => [e.lat, e.lon]);
        if (pkte.length) einpassen(L.latLngBounds(pkte).pad(0.3), { maxZoom: 17 });
      });
    },
    // nur die Sportstätten eines Sportkomplexes zeigen und auf sie zoomen
    zeigeKomplex(id) {
      zeige("bestand").then(() => {
        komplexWahl = id;
        zeigeWahl(); aktualisiere();
        const pkte = eintraege.filter(e => e.an).map(e => [e.lat, e.lon]);
        if (pkte.length) einpassen(L.latLngBounds(pkte).pad(0.3), { maxZoom: 18 });
      });
    },
    zeigeEintrag(e) {
      zeige("bestand").then(() => {
        karte.setView([e.lat, e.lon], Math.max(karte.getZoom(), 16), { animate: false });
        oeffne(e);
      });
    },
  };
}
