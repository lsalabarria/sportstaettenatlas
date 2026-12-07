// Liste einer Quelle des Datenabgleichs (ALKIS, Schulen): je Gruppe die Einträge des gewählten
// Gebiets, mit Suche, Sortierung, CSV-Download und Aktionen je Zeile. Jede Quelle bekommt in
// #seite-abgleich ein eigenes Element (unterseite), damit sich ihre Klicks nicht kreuzen.
import { gebietName, imGebiet } from "../../karte/gebiete.js";
import { esc, suchtext, zahl } from "../../lib/text.js";
import { merkeZustand } from "../umschalten.js";

const SCHRITT = 200;  // so viele Zeilen auf einmal, „weitere zeigen“ lädt nach

export function unterseite(name) {
  const seite = document.getElementById("seite-abgleich");
  const el = document.createElement("div");
  el.dataset.quelle = name; el.hidden = true;
  seite.appendChild(el);
  return el;
}

// zeilen: [{ gruppe, ars, gemeinde, text (Suche), lat, lon, …Spalten }]
// o: { titel (Überschrift), gruppen [[schlüssel, Titel, Erklärung]], standard (Gruppe), spalten
// [[schlüssel, Titel]], csv [[Kopf, x => Wert]], datei (Name ohne .csv), modus (Wert von
// data-<modus>-modus für „Auf der Karte zeigen“), aktionen(x, i) → HTML, zurKarte(x), start }
export function abgleichListe(el, zeilen, o) {
  const { gruppen, standard, spalten, start } = o;
  const z = { gruppe: gruppen.some(g => g[0] === start.get("gruppe")) ? start.get("gruppe") : standard,
    q: start.get("q") || "", sort: start.get("sort") || "", ab: start.get("ab") === "1" };
  let zeigen = SCHRITT;
  const imGebietZ = () => zeilen.filter(x => imGebiet(x.ars));
  function auswahl() {
    const w = suchtext([z.q]);
    let l = imGebietZ().filter(x => x.gruppe === z.gruppe && (!w || x.text.includes(w) || suchtext([x.gemeinde]).includes(w)));
    if (z.sort) l = l.slice().sort((a, b) => String(a[z.sort] ?? "").localeCompare(String(b[z.sort] ?? ""), "de", { numeric: true }) * (z.ab ? -1 : 1));
    return l;
  }
  function zeichne() {
    const imG = imGebietZ(), n = Object.fromEntries(gruppen.map(([g]) => [g, imG.filter(x => x.gruppe === g).length]));
    const l = auswahl(), gruppe = gruppen.find(g => g[0] === z.gruppe);
    const pfeil = k => (z.sort === k ? (z.ab ? " ▼" : " ▲") : "");
    el.innerHTML = `<div class="inhalt liste-inhalt abgleich-liste"><h2>${esc(o.titel)}: ${esc(gebietName())}</h2>`
      + `<div class="reiter"><button type="button" data-liste-karte>Auf der Karte zeigen</button></div>`
      + `<div class="reiter teile">` + gruppen.map(([g, t, erkl]) => `<button type="button" data-gruppe="${g}" `
        + `aria-pressed="${z.gruppe === g}" title="${esc(erkl)}">${esc(t)} <span class="klein">${zahl(n[g])}</span></button>`).join("")
      + `</div><div class="reiter filter-zeile"><input type="search" data-f="q" value="${esc(z.q)}" `
      + `placeholder="Name, Gemeinde, ID suchen" aria-label="Suchen"><button type="button" data-csv>CSV herunterladen</button></div>`
      + `<p class="unter">${esc(gruppe[2])} · ${zahl(l.length)} ${l.length === 1 ? "Eintrag" : "Einträge"}</p>`
      + `<table class="tabelle liste"><thead><tr>` + spalten.map(([k, t]) => `<th data-sort="${k}">${t}${pfeil(k)}</th>`).join("")
      + `<th></th></tr></thead><tbody>`
      + (l.slice(0, zeigen).map(x => `<tr>` + spalten.map(([k], i) => `<td${i ? ' class="klein"' : ""}>${esc(x[k] ?? "")}</td>`).join("")
        + `<td class="klein">${[`<a href="#" data-liste-zeile="${zeilen.indexOf(x)}" title="Auf der Karte zeigen">Karte</a>`,
          ...o.aktionen(x)].join(" · ")}</td></tr>`).join("")
        || `<tr><td colspan="${spalten.length + 1}" class="klein">Keine Einträge.</td></tr>`)
      + `</tbody></table>`
      + (l.length > zeigen ? `<button type="button" class="knopf2" data-mehr>weitere ${zahl(Math.min(SCHRITT, l.length - zeigen))} `
        + `von ${zahl(l.length - zeigen)} zeigen</button>` : "") + `</div>`;
    merkeZustand();
  }
  function csv() {
    const feld = v => { const t = String(v ?? ""); return /[;"\n]/.test(t) ? `"${t.replace(/"/g, '""')}"` : t; };
    const text = [o.csv.map(([k]) => k).join(";"), ...auswahl().map(x => o.csv.map(([, f]) => feld(f(x))).join(";"))].join("\r\n");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob(["﻿" + text], { type: "text/csv;charset=utf-8" }));
    a.download = `${o.datei}_${z.gruppe}.csv`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  el.addEventListener("input", ev => {
    if (ev.target.dataset.f !== "q") return;
    z.q = ev.target.value; zeigen = SCHRITT;
    const pos = ev.target.selectionStart; zeichne();
    const neu = el.querySelector('[data-f="q"]'); neu.focus(); neu.setSelectionRange(pos, pos);
  });
  el.addEventListener("click", ev => {
    const t = ev.target;
    const g = t.closest("[data-gruppe]");
    if (g) { z.gruppe = g.dataset.gruppe; z.sort = ""; zeigen = SCHRITT; zeichne(); return; }
    const th = t.closest("th[data-sort]");
    if (th) { const k = th.dataset.sort; z.ab = z.sort === k ? !z.ab : false; z.sort = k; zeichne(); return; }
    if (t.closest("[data-mehr]")) { zeigen += SCHRITT; zeichne(); return; }
    if (t.closest("[data-csv]")) { csv(); return; }
    if (t.closest("[data-liste-karte]")) { o.zurKarte(null); return; }
    const k = t.closest("[data-liste-zeile]");
    if (k) { ev.preventDefault(); o.zurKarte(zeilen[Number(k.dataset.listeZeile)]); }
  });
  return {
    zeigen() { el.parentElement.hidden = false; el.hidden = false; zeichne(); },
    verbergen() { el.hidden = true; el.parentElement.hidden = true; },
    gebietGeaendert() { if (!el.hidden) { zeigen = SCHRITT; zeichne(); } },
    zustand: () => [["gruppe", z.gruppe !== standard ? z.gruppe : ""], ["q", z.q], ["sort", z.sort], ["ab", z.sort && z.ab ? "1" : ""]]
      .filter(([, v]) => v).map(([k, v]) => `${k}=${encodeURIComponent(v)}`).join("&"),
  };
}
