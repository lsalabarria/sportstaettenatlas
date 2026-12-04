// Änderungen im Formular selbst zeigen: geänderte Felder farbig mit dem bisherigen Wert und
// „zurücksetzen“; Sportanlagen grün (neu), gelb (geändert, die geänderten Angaben einzeln) oder
// rot durchgestrichen (wird entfernt). Nur beim Ändern von etwas Vorhandenem – bei einer neuen
// Sportstätte ist alles neu. Dazu: zu einem Feld oder einer Sportanlage springen (aus der
// Änderungsliste).
import { z } from "./zustand.js";
import { anlageGeaendert, zeileWerte } from "./anlagen.js";
import { F, zeigeChips } from "./formular.js";
import { setzeLage } from "./karte.js";
import { aenderungen } from "./pruefung.js";
import { ausEintrag, setzeFeld } from "./werte.js";
import { text } from "./aenderungsliste.js";
import { NEUER_KOMPLEX } from "./hilfen.js";
import { komplexName } from "../../daten/sportkomplexe.js";
import { esc } from "../../lib/text.js";
import { hole } from "../../lib/vergleich.js";

// Das Element um ein Feld (für Rahmen und den bisherigen Wert)
export function huelle(pfad) {
  const f = z.FELDER.find(x => x.pfad === pfad) || z.SP_FELDER.find(x => x.pfad === pfad);
  const w = f && f.p.widget;
  if (w === "karte") return z.el.querySelector(".lage");
  if (w === "chips" || w === "organisationen") return z.el.querySelector(`[data-chips="${CSS.escape(pfad)}"]`);
  const e = z.form.querySelector(`[name="${CSS.escape(pfad)}"]`);
  return e && (e.closest(".feld, .zeile-feld") || e);
}
const anzeige = (f, w) => f.p.widget === "sportkomplex" ? (w && w !== NEUER_KOMPLEX ? komplexName(w) : "") : w;

// Was im Formular anders ist als im Original: [{ pfad, alt (Text), zurueck() }]
function markierungen(v) {
  const m = [];
  if (z.unter) return m;
  if ((v.art === "aenderung" || v.art === "anlagen") && z.original) {
    const alt = ausEintrag(z.original);
    for (const [pfad, a] of aenderungen(v)) {
      const f = z.FELDER.find(x => x.pfad === pfad);
      if (!f) continue;
      const w = hole(alt, pfad);
      m.push(f.p.widget === "karte"
        ? { pfad, alt: `${w.lat.toFixed(5)}, ${w.lon.toFixed(5)}`, zurueck: () => setzeLage(w.lat, w.lon, true) }
        : { pfad, alt: anzeige(f, a), zurueck: () => setzeFeld(f, w) });
    }
  }
  const einfach = (felder, orig, wert) => {
    for (const f of felder) {
      const e = F(f.pfad), chips = f.p.widget === "chips";
      const a = text(wert(orig, f)), b = chips ? text([...z.chips[f.pfad]]) : String((e && e.value) || "").trim();
      if (a === b) continue;
      m.push({ pfad: f.pfad, alt: a, zurueck: () => {
        if (chips) { z.chips[f.pfad] = new Set(wert(orig, f) || []); zeigeChips(f.pfad); } else e.value = a;
      } });
    }
  };
  if (v.art === "sportkomplex" && z.koOriginal) einfach(z.KO_FELDER, z.koOriginal, (o, f) => hole(o, f.k));
  if (v.art === "stuetzpunkt" && z.spOriginal) einfach(z.SP_FELDER, z.spOriginal, (o, f) => o[f.k]);
  if (v.art === "organisation" && z.orgOriginal && z.orgOriginal.imVerzeichnis) einfach(z.ORG_FELDER, z.orgOriginal.o, (o, f) => o[f.k]);
  return m;
}
export function markiere(v) {
  z.el.querySelectorAll(".vorher").forEach(x => x.remove());
  z.el.querySelectorAll(".geaendert-feld").forEach(x => x.classList.remove("geaendert-feld"));
  z.markierungen = markierungen(v);
  z.markierungen.forEach((m, i) => {
    const box = huelle(m.pfad);
    if (!box) return;
    box.classList.add("geaendert-feld");
    box.insertAdjacentHTML("beforeend", `<span class="vorher">bisher: ${m.alt ? esc(m.alt) : "<i>leer</i>"} `
      + `<button type="button" class="link" data-zuruecksetzen="${i}">zurücksetzen</button></span>`);
  });
  markiereAnlagen();
}
// Zeilen der Sportanlagen: neu, geändert (dazu die einzelnen Angaben), entfernt
export function markiereAnlagen() {
  const aendern = !!z.original && !z.unter;
  z.el.querySelectorAll("#v-anlagen tr.anlage").forEach(tr => {
    const a = zeileWerte(tr), mehr = tr.nextElementSibling;
    const neu = aendern && !a.id && !!a.typ, geaendert = aendern && !!a.id && !a.entfernt && anlageGeaendert(a);
    tr.classList.toggle("neu", neu);
    tr.classList.toggle("geaendert", geaendert);
    tr.title = neu ? "neue Sportanlage" : geaendert ? "geänderte Sportanlage" : a.entfernt ? "wird entfernt" : "";
    for (const i of [...tr.querySelectorAll("[data-f]"), ...mehr.querySelectorAll("[data-f]")]) {
      const k = i.dataset.f, anders = geaendert && k !== "anzahl" && (a[k] || "") !== (a.alt[k] || "");
      i.classList.toggle("geaendert-wert", anders);
      i.title = anders ? `bisher: ${a.alt[k] || "leer"}` : "";
    }
    const knopf = tr.querySelector(".mehr");
    knopf.classList.toggle("geaendert", geaendert && [...mehr.querySelectorAll(".geaendert-wert")].length > 0);
  });
}
// --- Springen (aus der Änderungsliste) ---
export function fokussiere(pfad) {
  const box = huelle(pfad) || z.form.querySelector(`[name="${CSS.escape(pfad)}"]`);
  if (!box) return;
  box.scrollIntoView({ behavior: "smooth", block: "center" });
  const e = box.matches("input, select, textarea") ? box : box.querySelector("input:not([type=hidden]), select, textarea");
  if (e) e.focus({ preventScroll: true });
  blinke(box);
}
export function zeigeAnlage(nr) {
  const tr = z.el.querySelectorAll("#v-anlagen tr.anlage")[nr];
  if (!tr) return;
  tr.scrollIntoView({ behavior: "smooth", block: "center" });
  const e = tr.querySelector('[data-f="typ"]');
  if (e && !e.disabled) e.focus({ preventScroll: true });
  blinke(tr);
}
function blinke(el) {
  el.classList.remove("blinkt");
  void el.offsetWidth;  // Animation neu starten
  el.classList.add("blinkt");
}
