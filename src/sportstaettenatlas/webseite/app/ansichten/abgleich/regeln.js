// Datenabgleich → Regelverstöße: die Liste aus daten/erzeugt/regelverstoesse.csv (bei jedem
// `seite` neu; Code: bestand/pruefung.py, fuer_webseite) mit einem Link je Zeile ins Formular,
// damit man das Objekt gleich per Vorschlag ändern kann, und einem Link in die Liste und auf die
// Karte. Gibt es keine Verstöße, stehen hier alle geprüften Regeln; sonst darunter zum
// Aufklappen. Nur eine Seite, keine eigene Karte.
// Liefert ein Objekt wie eine Ansicht (siehe bereich.js).
import { GEBIET, gebietName } from "../../karte/gebiete.js";
import { ladeCsv } from "../../lib/csv.js";
import { esc, suchtext, zahl } from "../../lib/text.js";
import { fertig, holeJson, zeigeLaden } from "../../seite.js";
import { unterseite } from "../karte_liste.js";
import { ANSICHTEN, merkeZustand, zeige } from "../umschalten.js";

const SCHRITT = 200;
const ARTEN = { sportstaette: "Sportstätte", sportanlage: "Sportanlage", sportkomplex: "Sportkomplex",
  stuetzpunkt: "Stützpunkt", organisation: "Organisation" };
// `code` in den Beschreibungen (wie in der README) als <code>
const mitCode = t => esc(t).replace(/`([^`]+)`/g, "<code>$1</code>");
// Kreis aus dem Ordner (daten/RP/07111-koblenz/…); Einträge außerhalb des Landes sind schon
// beim Bauen weggelassen
const kreisVon = datei => ((/\/(\d{5})[^/]*\//.exec(datei) || [])[1]) || "";

// Spalten zum Sortieren: [Schlüssel, Titel, Wert]; bei gleichem Wert entscheiden die nächsten
const SPALTEN = [["pruefung", "Prüfung", v => v.pruefung], ["name", "Objekt", v => v.name || ""],
  ["meldung", "Meldung", v => v.meldung]];
const vergleiche = new Intl.Collator("de", { numeric: true }).compare;

export function abgleichRegeln(start = new URLSearchParams()) {
  const seite = unterseite("abgleich", "regeln"), el = seite.el;
  let D = null, sichtbar = false, zeigen = SCHRITT;
  const z = { pruefung: start.get("pruefung") || "", q: start.get("rq") || "",
    sort: SPALTEN.some(([k]) => k === start.get("rsort")) ? start.get("rsort") : "", ab: start.get("rab") === "1" };
  const nurPruefung = p => { z.pruefung = p; zeigen = SCHRITT; zeichne(); };

  async function starte() {
    zeigeLaden("Regelverstöße werden geladen …");
    D = await holeJson("abgleich/regeln/regelverstoesse.json");
    fertig();
    if (!D) throw new Error("Regelverstöße fehlen (abgleich/regeln/regelverstoesse.json)");
    for (const v of D.verstoesse) {
      v.kreis = kreisVon(v.datei);
      v.text = suchtext([v.name, v.meldung, v.pruefung, v.datei]);
    }
    el.addEventListener("change", ev => {
      if (ev.target.dataset.f === "pruefung") nurPruefung(ev.target.value);
    });
    el.addEventListener("input", ev => {
      if (ev.target.dataset.f !== "q") return;
      z.q = ev.target.value; zeigen = SCHRITT;
      const pos = ev.target.selectionStart; zeichne();
      const neu = el.querySelector('[data-f="q"]'); neu.focus(); neu.setSelectionRange(pos, pos);
    });
    el.addEventListener("click", ev => {
      if (ev.target.closest("[data-mehr]")) { zeigen += SCHRITT; zeichne(); }
      if (ev.target.closest("[data-csv]")) csv();
      const p = ev.target.closest("[data-pruefung]");
      if (p) { nurPruefung(p.dataset.pruefung); seite.el.scrollTop = 0; }
      const th = ev.target.closest("th[data-sort]");
      if (th) {  // noch einmal: absteigend
        const k = th.dataset.sort;
        z.ab = z.sort === k ? !z.ab : false; z.sort = k; zeigen = SCHRITT; zeichne();
        el.querySelector(`th[data-sort="${k}"] button`).focus();
      }
      const a = ev.target.closest("[data-zur-liste],[data-zur-karte]");
      if (a) { ev.preventDefault(); ansehen(a.dataset.zurListe ? "liste" : "karte", a.dataset.zurListe || a.dataset.zurKarte); }
    });
  }
  // im gewählten Gebiet: nach dem Kreis-Ordner; Organisationen und Stützpunkte gehören zu keinem
  const imGebiet = v => !GEBIET || !v.kreis || GEBIET.s.startsWith(v.kreis) || v.kreis.startsWith(GEBIET.s);
  const imGebietL = () => D.verstoesse.filter(imGebiet);
  function auswahl() {
    const w = suchtext([z.q]);
    const l = imGebietL().filter(v => (!z.pruefung || v.pruefung === z.pruefung) && (!w || v.text.includes(w)));
    if (!z.sort) return l;
    const nach = [...SPALTEN].sort((a, b) => (b[0] === z.sort) - (a[0] === z.sort)), r = z.ab ? -1 : 1;
    return l.sort((a, b) => r * vergleiche(nach[0][2](a), nach[0][2](b))
      || vergleiche(nach[1][2](a), nach[1][2](b)) || vergleiche(nach[2][2](a), nach[2][2](b)));
  }
  function link(v) {
    const ve = ANSICHTEN.vorschlag, ziel = v.ziel;
    if (!ve || !ziel) return "";
    switch (ziel.art) {
      case "sportstaette": return ve.hat(ziel.id) ? `<a href="#" data-bearbeiten="${esc(ziel.id)}">ändern</a>` : "";
      case "sportanlage": return ve.hat(ziel.id) ? `<a href="#" data-bearbeiten="${esc(ziel.id)}" data-teil="anlagen">Sportanlagen ändern</a>` : "";
      case "sportkomplex": return `<a href="#" data-komplex-aendern="${esc(ziel.id)}">Sportkomplex ändern</a>`;
      case "stuetzpunkt": return `<a href="#" data-stp-aendern="${esc(ziel.id)}">Stützpunkt ändern</a>`;
      case "organisation": return v.name ? `<a href="#" data-org-aendern="${esc(v.name)}">Organisation ändern</a>` : "";
      default: return "";
    }
  }
  // Links „Liste“ und „Karte“: die Sportstätte (bei einer Anlage mit ihr geöffnet), beim
  // Sportkomplex und Stützpunkt nur ihre Sportstätten; nicht für Organisationen
  function ansehenLinks(v) {
    const ziel = v.ziel, ve = ANSICHTEN.vorschlag;
    if (!ziel || !["sportstaette", "sportanlage", "sportkomplex", "stuetzpunkt"].includes(ziel.art)) return "";
    if ((ziel.art === "sportstaette" || ziel.art === "sportanlage") && ve && !ve.hat(ziel.id)) return "";
    const wert = esc(JSON.stringify(ziel));
    return (ANSICHTEN.liste ? `<a href="#" data-zur-liste="${wert}">Liste</a>` : "")
      + (ANSICHTEN.liste && ANSICHTEN.bestand ? " · " : "")
      + (ANSICHTEN.bestand ? `<a href="#" data-zur-karte="${wert}">Karte</a>` : "");
  }
  function ansehen(wo, wert) {
    const ziel = JSON.parse(wert), liste = ANSICHTEN.liste, karte = ANSICHTEN.bestand;
    if (wo === "liste") {
      if (ziel.art === "sportkomplex") liste.nur("komplex", ziel.id);
      else if (ziel.art === "stuetzpunkt") liste.nur("stp", ziel.id);
      else liste.details(ziel.id, (ziel.anlage || "").slice(0, 8));
    } else if (ziel.art === "sportkomplex") karte.zeigeKomplex(ziel.id);
    else if (ziel.art === "stuetzpunkt") karte.zeigeStuetzpunkt(ziel.id);
    else zeige("bestand").then(() => karte.oeffneId(ziel.id));
  }
  function regelnHtml() {
    return `<table class="tabelle liste regeln"><thead><tr><th>Prüfung</th><th>Regel</th><th>auch im Formular</th></tr></thead><tbody>`
      + D.regeln.map(r => `<tr><td>${esc(r.name)}</td><td>${mitCode(r.beschreibung)}</td><td>${r.modell ? "ja" : ""}</td></tr>`).join("")
      + `</tbody></table>`;
  }
  function zeichne() {
    const titel = `<h2>Regelverstöße: ${esc(gebietName())}</h2>`;
    const alle = imGebietL();
    if (!alle.length) {
      el.innerHTML = `<div class="inhalt liste-inhalt">${titel}<p class="unter">Keine Regelverstöße${D.verstoesse.length ? " im gewählten Gebiet" : ""}`
        + ` (Stand ${esc(D.stand)}). Geprüft werden diese ${zahl(D.regeln.length)} Regeln:</p>${regelnHtml()}</div>`;
      merkeZustand();
      return;
    }
    const je = {};
    for (const v of alle) je[v.pruefung] = (je[v.pruefung] || 0) + 1;
    if (z.pruefung && !je[z.pruefung]) z.pruefung = "";
    const l = auswahl(), regel = D.regeln.find(r => r.name === z.pruefung);
    el.innerHTML = `<div class="inhalt liste-inhalt abgleich-liste">${titel}`
      + `<p class="unter">${zahl(alle.length)} Auffälligkeiten (Stand ${esc(D.stand)}). Ein Vorschlag mit der Korrektur `
      + `lässt die Meldung beim nächsten Lauf verschwinden.</p>`
      + `<div class="reiter filter-zeile"><label>Prüfung <select data-f="pruefung"><option value="">alle (${zahl(alle.length)})</option>`
      + Object.entries(je).sort((a, b) => b[1] - a[1]).map(([p, n]) => `<option value="${esc(p)}"${p === z.pruefung ? " selected" : ""}>`
        + `${esc(p)} (${zahl(n)})</option>`).join("") + `</select></label>`
      + (z.pruefung ? `<button type="button" data-pruefung="">× alle Prüfungen zeigen</button>` : "")
      + `<input type="search" data-f="q" value="${esc(z.q)}" placeholder="Name, Meldung, Datei suchen" aria-label="Suchen">`
      + `<button type="button" data-csv>CSV herunterladen</button></div>`
      + (regel ? `<p class="unter"><b>${esc(regel.name)}:</b> ${mitCode(regel.beschreibung)}</p>` : "")
      + `<table class="tabelle liste regelverstoesse"><thead><tr>`
      + SPALTEN.map(([k, t]) => `<th data-sort="${k}" aria-sort="${z.sort !== k ? "none" : z.ab ? "descending" : "ascending"}">`
        + `<button type="button" title="Nach ${t} sortieren">${t}${z.sort === k ? (z.ab ? " ▼" : " ▲") : ""}</button></th>`).join("")
      + `<th>Ansehen</th><th></th></tr></thead><tbody>`
      + (l.slice(0, zeigen).map(v => `<tr><td class="klein">${z.pruefung ? esc(v.pruefung)
        : `<button type="button" class="wie-link" data-pruefung="${esc(v.pruefung)}" title="Nur diese Prüfung zeigen">${esc(v.pruefung)}</button>`}</td>`
        + `<td title="${esc(v.datei)}">${esc(v.name || "–")}<br><span class="q">${esc(ARTEN[(v.ziel || {}).art] || "Datei")}</span></td>`
        + `<td class="klein">${esc(v.meldung)}</td><td class="klein ansehen">${ansehenLinks(v)}</td>`
        + `<td class="klein">${link(v)}</td></tr>`).join("")
        || `<tr><td colspan="5" class="klein">Keine Einträge.</td></tr>`)
      + `</tbody></table>`
      + (l.length > zeigen ? `<button type="button" class="knopf2" data-mehr>weitere ${zahl(Math.min(SCHRITT, l.length - zeigen))} `
        + `von ${zahl(l.length - zeigen)} zeigen</button>` : "")
      + `<details class="regeln-alle"><summary>Geprüfte Regeln (${zahl(D.regeln.length)})</summary>${regelnHtml()}</details></div>`;
    merkeZustand();
  }
  function csv() {
    ladeCsv(`regelverstoesse${z.pruefung ? "_" + z.pruefung.replace(/\W+/g, "_") : ""}.csv`,
      [["datei", "name", "pruefung", "meldung"], ...auswahl().map(v => [v.datei, v.name, v.pruefung, v.meldung])]);
  }
  return {
    starte,
    zeigen() { sichtbar = true; seite.zeigen(); zeichne(); },
    verbergen() { sichtbar = false; seite.verbergen(); },
    aktualisiere: () => {},
    gebietGeaendert: () => { if (sichtbar) { zeigen = SCHRITT; zeichne(); } },
    suchindex: () => [],
    zustand: () => [z.pruefung ? `pruefung=${encodeURIComponent(z.pruefung)}` : "", z.q ? `rq=${encodeURIComponent(z.q)}` : "",
      z.sort ? `rsort=${z.sort}` : "", z.sort && z.ab ? "rab=1" : ""]
      .filter(Boolean).join("&"),
  };
}
