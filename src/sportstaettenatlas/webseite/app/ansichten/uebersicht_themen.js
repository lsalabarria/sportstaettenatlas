// Übersicht, Teil „Bestand“: Diagramme zu Themen des Bestands – nur Zählungen und Verteilungen
// von Feldern, wie sie in den Daten stehen (keine Kennziffern, keine Bewertung). Unter jedem
// Diagramm steht, auf wie vielen Einträgen es beruht („Basis“), weil viele Felder nur zum Teil
// befüllt sind. Alle folgen der Auswahl der Übersicht (Gebiet, Sportart).
import { anlagenGruppe } from "../daten/anlagen.js";
import { feldText, modellFelder } from "../daten/schema.js";
import { komplexName } from "../daten/sportkomplexe.js";
import { STP_EBENEN } from "../daten/stuetzpunkte.js";
import { esc, leer, prozent, zaehle, zahl } from "../lib/text.js";
import { ARTEN, artText, artVon } from "./bestand.js";
import { balken } from "./uebersicht.js";

// Farben je Bedeutung (stil.css: --serie-1 … ; geprüft mit dem Palettenprüfer der Diagramm-
// Regeln: die ersten drei unterscheidbar auch bei Farbsehschwäche). Unbekannt und ohne Angabe
// sind grau – sie sind keine eigene Gruppe.
const FARBE_ART = { Verein: "s1", Kommune: "s2", sonstige: "s3", unbekannt: "s-unbekannt", "ohne Angabe": "s-leer" };
const OHNE = "ohne Angabe";

const basis = (n, gesamt, was, womit) => `<div class="hinweis basis">Basis: ${zahl(n)} von ${zahl(gesamt)} ${was}`
  + `${womit ? ` mit ${womit}` : ""}</div>`;
const sortiert = z => Object.entries(z).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], "de"));
const angabe = k => `Angabe „${((modellFelder("Sportanlage").find(([x]) => x === k) || [])[1] || {}).title || k}“`;
// Wert eines Feldes einer Sportanlage als Text (Auswahl, ja/nein)
const wertText = (k, w) => {
  const f = modellFelder("Sportanlage").find(([x]) => x === k);
  return f ? feldText(f[1], f[3], w) : String(w);
};

// Säulen (z. B. je Jahrzehnt), eine Reihe: zeilen [[label, wert]]
function saeulen(zeilen, einheit) {
  const max = Math.max(1, ...zeilen.map(z => z[1]));
  return `<div class="saeulen" role="img" aria-label="${esc(zeilen.map(([l, w]) => `${l}: ${w}`).join(", "))}">`
    + zeilen.map(([l, w]) => `<div class="saeule" title="${esc(l)}: ${zahl(w)} ${esc(einheit)}">`
      + `<div class="w">${w ? zahl(w) : ""}</div><div class="spur"><div class="fuell" style="height:${(100 * w / max).toFixed(1)}%"></div></div>`
      + `<div class="l">${esc(l)}</div></div>`).join("") + `</div>`;
}
// Gestapelte Balken: zeilen [[label, { reihe: wert }]], reihen [[schlüssel, text, farbklasse]];
// jede Zeile auf 100 %, rechts die Summe; die Legende nennt die Summen je Reihe (oder `summe`,
// wenn ein Eintrag in mehreren Zeilen steht)
function gestapelt(zeilen, reihen, einheit, summe = null) {
  summe ??= Object.fromEntries(reihen.map(([k]) => [k, zeilen.reduce((s, [, w]) => s + (w[k] || 0), 0)]));
  const alle = Object.values(summe).reduce((a, b) => a + b, 0);
  const legende = `<div class="legende">` + reihen.filter(([k]) => summe[k]).map(([k, t, f]) =>
    `<span><i class="${f}"></i>${esc(t)} ${zahl(summe[k])} (${prozent(summe[k], alle)} %)</span>`).join("") + `</div>`;
  return legende + `<table class="balken gestapelt">` + zeilen.map(([l, w]) => {
    const n = reihen.reduce((s, [k]) => s + (w[k] || 0), 0);
    return `<tr><td class="l">${esc(l)}</td><td><div class="stapel">` + reihen.filter(([k]) => w[k]).map(([k, t, f]) =>
      `<div class="${f}" style="flex-grow:${w[k]}" title="${esc(l)} – ${esc(t)}: ${zahl(w[k])} von ${zahl(n)} (${prozent(w[k], n)} %)"></div>`).join("")
      + `</div></td><td class="w">${zahl(n)}</td></tr>`;
  }).join("") + `</table><div class="hinweis">Zahl rechts: ${esc(einheit)}; Anteile beim Darüberfahren</div>`;
}
const block = (titel_, inhalt) => `<div class="thema"><h3>${esc(titel_)}</h3>${inhalt}</div>`;
const jahrzehnt = j => j < 1950 ? "vor 1950" : `${Math.floor(j / 10) * 10}er`;
function jahrzehnte(jahre) {
  if (!jahre.length) return [];
  const z = zaehle(jahre.map(jahrzehnt)), bis = Math.max(...jahre);
  const reihe = ["vor 1950"];
  for (let d = 1950; d <= bis; d += 10) reihe.push(`${d}er`);
  return reihe.map(r => [r, z[r] || 0]);
}

// B: Baujahr und letzte Sanierung der Sportanlagen nach Jahrzehnt
function baujahre(anlagen) {
  const teil = (k, was) => {
    const jahre = anlagen.map(a => a[k]).filter(Number.isInteger);
    return `<h4>${esc(was)}</h4>` + (jahre.length ? saeulen(jahrzehnte(jahre), "Sportanlagen")
      : `<div class="hinweis">Keine Angaben.</div>`) + basis(jahre.length, anlagen.length, "Sportanlagen", angabe(k));
  };
  return block("Baujahr und Sanierung", `<div class="spalten eng"><div>${teil("baujahr", "Baujahr")}</div>`
    + `<div>${teil("letzte_sanierung", "Letzte Sanierung")}</div></div>`);
}
// C: Sporthallen nach Typ
function hallen(anlagen) {
  const h = anlagen.filter(a => anlagenGruppe(a.typ) === "halle");
  if (!h.length) return "";
  return block("Sporthallen und Räume", `<h4>Nach Typ</h4>` + balken(sortiert(zaehle(h.map(a => a.typ))), 0, false, "Sportanlagen")
    + basis(h.length, h.length, "Hallen und Räumen", ""));
}
// Zählung eines Feldes: [[Wert, Zahl]] (häufigste zuerst), dahinter „ohne Angabe“
function nachFeld(liste, k) {
  const mit = liste.filter(a => !leer(a[k]));
  const z = sortiert(zaehle(mit.map(a => wertText(k, a[k]))));
  return { zeilen: mit.length < liste.length ? [...z, [OHNE, liste.length - mit.length]] : z, n: mit.length };
}
// D: Spielfelder – Belag, Flutlicht, Beleuchtungsstärke
function spielfelder(anlagen) {
  const sf = anlagen.filter(a => anlagenGruppe(a.typ) === "spielfeld");
  if (!sf.length) return "";
  const belag = nachFeld(sf, "bodenbelag");
  const typen = sortiert(zaehle(sf.map(a => a.typ))).map(([t]) => t);
  const licht = typen.map(t => {
    const l = sf.filter(a => a.typ === t), w = {};
    for (const a of l) { const k = a.flutlicht === "ja" || a.flutlicht === "nein" ? a.flutlicht : OHNE; w[k] = (w[k] || 0) + 1; }
    return [t, w];
  });
  const lux = sf.map(a => a.lux).filter(x => typeof x === "number");
  const luxZeilen = [...new Set(lux)].sort((a, b) => a - b).map(x => [`${zahl(x)} lx`, lux.filter(y => y === x).length]);
  return block("Spielfelder", `<div class="spalten eng"><div><h4>Belag</h4>`
    + balken(belag.zeilen, sf.length, true) + basis(belag.n, sf.length, "Spielfeldern", angabe("bodenbelag"))
    + `</div><div><h4>Flutlicht</h4>`
    + gestapelt(licht, [["ja", "mit Flutlicht", "s1"], ["nein", "ohne Flutlicht", "s2"], [OHNE, OHNE, "s-leer"]], "Spielfelder")
    + (lux.length ? `<h4>Beleuchtungsstärke</h4>` + balken(luxZeilen, 0, false, "Spielfelder")
      + basis(lux.length, sf.length, "Spielfeldern", angabe("lux")) : "")
    + `</div></div>`);
}
// E: Bäder – Typ, Becken, Wasserfläche (Summe, wo angegeben)
function baeder(anlagen) {
  const b = anlagen.filter(a => anlagenGruppe(a.typ) === "bad");
  if (!b.length) return "";
  const becken = modellFelder("Sportanlage").filter(([k, p]) => p.gruppe === "Becken" && /becken/.test(k) && !/wasserflaeche/.test(k));
  const beckenZeilen = becken.map(([k, p]) => [p.title, b.reduce((s, a) => s + (Number.isInteger(a[k]) ? a[k] : 0), 0)]).filter(z => z[1]);
  const mitBecken = b.filter(a => becken.some(([k]) => Number.isInteger(a[k]))).length;
  const wf = b.filter(a => typeof a.wasserflaeche === "number");
  const summe = wf.reduce((s, a) => s + a.wasserflaeche, 0);
  return block("Bäder", `<div class="spalten eng"><div><h4>Nach Typ</h4>`
    + balken(sortiert(zaehle(b.map(a => a.typ))), 0, false, "Bäder")
    + `<div class="kacheln klein"><div class="kachel"><div class="label">Wasserfläche, Summe</div>`
    + `<div class="wert">${wf.length ? `${zahl(Math.round(summe))} m²` : "–"}</div>`
    + `<div class="zusatz">angegeben bei ${zahl(wf.length)} von ${zahl(b.length)} Bädern</div></div></div>`
    + `</div><div><h4>Becken</h4>` + (beckenZeilen.length ? balken(beckenZeilen, 0, false, "Becken")
      : `<div class="hinweis">Keine Angaben.</div>`) + basis(mitBecken, b.length, "Bädern", "Angaben zu Becken")
    + `</div></div>`);
}
// F: Art von Betreiber und Eigentümer je Kategorie; Organisationen mit den meisten Sportstätten
function traeger(liste) {
  const reihen = ARTEN.map(a => [a, artText(a), FARBE_ART[a]]);
  const kategorien = sortiert(zaehle(liste.map(e => e.kat))).map(([k]) => k);
  const je = rolle => kategorien.map(k => {
    const w = {};
    for (const e of liste) if (e.kat === k) { const a = artVon(e.p, rolle); w[a] = (w[a] || 0) + 1; }
    return [k, w];
  });
  const nennungen = {};
  for (const e of liste) {
    for (const n of new Set([e.p.betreiber, e.p.eigentuemer, ...(e.p.nutzer || [])].filter(x => !leer(x)))) {
      nennungen[n] = (nennungen[n] || 0) + 1;
    }
  }
  const top = sortiert(nennungen).slice(0, 10);
  return block("Betreiber und Eigentümer", `<div class="spalten eng"><div><h4>Art des Betreibers je Kategorie</h4>`
    + gestapelt(je("betreiber"), reihen, "Sportstätten")
    + `</div><div><h4>Art des Eigentümers je Kategorie</h4>` + gestapelt(je("eigentuemer"), reihen, "Sportstätten")
    + `</div></div>` + (top.length ? `<h4>Organisationen mit den meisten Sportstätten</h4>`
      + balken(top, 0, false, "Sportstätten")
      + `<div class="hinweis">als Betreiber, Eigentümer oder Nutzer; Schreibweise wie bei der Sportstätte</div>` : ""));
}
// G: häufigste Sportarten (an Sportstätten oder ihren Anlagen angegeben)
function sportarten(liste) {
  const mit = liste.filter(e => e.sp.size);
  if (!mit.length) return "";
  return block("Sportarten", `<h4>Häufigste Sportarten</h4>`
    + balken(sortiert(zaehle(mit.flatMap(e => [...e.sp]))).slice(0, 15), 0, false, "Sportstätten")
    + basis(mit.length, liste.length, "Sportstätten", "Sportarten (bei der Sportstätte oder einer Anlage)"));
}
// I: Sportkomplexe und Stützpunkte
function komplexeUndStuetzpunkte(liste, stp) {
  const imKomplex = liste.filter(e => e.p.sportkomplex);
  const jeKomplex = sortiert(zaehle(imKomplex.map(e => komplexName(e.p.sportkomplex))));
  const arten = [...new Set(stp.flatMap(x => (x.sportarten || []).length ? x.sportarten : ["ohne Sportart"]))];
  const zeilen = arten.map(s => {
    const w = {};
    for (const x of stp) if ((x.sportarten || []).includes(s) || (s === "ohne Sportart" && !(x.sportarten || []).length)) w[x.ebene] = (w[x.ebene] || 0) + 1;
    return [s, w];
  }).sort((a, b) => Object.values(b[1]).reduce((x, y) => x + y, 0) - Object.values(a[1]).reduce((x, y) => x + y, 0));
  if (!jeKomplex.length && !stp.length) return "";
  return block("Sportkomplexe und Stützpunkte", `<div class="spalten eng"><div>`
    + (jeKomplex.length ? `<h4>Größte Sportkomplexe</h4>` + balken(jeKomplex.slice(0, 10), 0, false)
      + `<div class="hinweis">Zahl der Sportstätten der Auswahl im Sportkomplex</div>` : `<div class="hinweis">Keine Sportkomplexe.</div>`)
    + `</div><div>` + (stp.length ? `<h4>Stützpunkte nach Sportart</h4>`
      + gestapelt(zeilen, STP_EBENEN.map(([e, t], i) => [e, t, `s${i + 1}`]), "Stützpunkte",
        zaehle(stp.map(x => x.ebene)))
      + `<div class="hinweis">Ein Stützpunkt mit mehreren Sportarten steht bei jeder; die Legende zählt ihn einmal.</div>`
      : `<div class="hinweis">Keine Stützpunkte.</div>`)
    + `</div></div>`);
}

// Alle Themen für die Sportstätten der Auswahl (liste) und ihre Stützpunkte (stp)
export function themenHtml(liste, stp) {
  const anlagen = liste.flatMap(e => e.anlagen);
  return `<div class="themen">` + [baujahre(anlagen), hallen(anlagen), spielfelder(anlagen), baeder(anlagen),
    traeger(liste), sportarten(liste), komplexeUndStuetzpunkte(liste, stp)].join("") + `</div>`;
}
