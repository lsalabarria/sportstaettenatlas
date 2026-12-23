// Gemeinsames der Unterreiter von „Datenmodell“: Navigation links, klebende Suche, Sprünge.
import { esc } from "../../lib/text.js";

// ziele: [[ID des Elements, Titel, Unterpunkt?]]. Links als Liste, schmal als Auswahlfeld.
export const navigation = ziele => `<nav class="dm-nav" aria-label="Inhalt">` + ziele.map(([id, titel, unter]) =>
  `<button type="button" data-ziel="${esc(id)}"${unter ? ' class="unterpunkt"' : ""}>${esc(titel)}`
  + `<span class="anz" data-zaehlt="${esc(id)}"></span></button>`).join("") + `</nav>`;

export const suchleiste = (ziele, platzhalter) => `<div class="dm-leiste">`
  + `<input type="search" placeholder="${esc(platzhalter)}" aria-label="Datenmodell durchsuchen">`
  + `<span class="klein" data-treffer role="status"></span>`
  + `<select aria-label="Springen zu"><option value="">Springen zu …</option>`
  + ziele.map(([id, titel, unter]) => `<option value="${esc(id)}">${unter ? "– " : ""}${esc(titel)}</option>`).join("")
  + `</select></div>`;

// Springt zum Ziel und hebt es hervor: Weit unten auf der Seite rückt es nicht bis nach oben.
export function springeZu(el, id) {
  const ziel = el.querySelector(`[id="${CSS.escape(id)}"]`);
  if (!ziel) return false;
  for (const alt of el.querySelectorAll(".ziel")) alt.classList.remove("ziel");
  ziel.classList.add("ziel");
  const seite = el.closest(".seite"), leiste = el.querySelector(".dm-leiste");
  seite.scrollTop += ziel.getBoundingClientRect().top - seite.getBoundingClientRect().top - leiste.offsetHeight - 8;
  return true;
}

// Suche über alle [data-such] in el; leere Abschnitte ([data-abschnitt]) verschwinden mit.
export function verdrahte(el) {
  const feld = el.querySelector(".dm-leiste input"), wahl = el.querySelector(".dm-leiste select");
  const eintraege = [...el.querySelectorAll("[data-such]")];
  const filtern = () => {
    const worte = feld.value.toLowerCase().split(/\s+/).filter(Boolean);
    let n = 0;
    for (const e of eintraege) {
      e.hidden = !worte.every(w => e.dataset.such.includes(w));
      if (!e.hidden) n++;
    }
    for (const a of el.querySelectorAll("[data-abschnitt]")) a.hidden = !a.querySelector("[data-such]:not([hidden])");
    el.querySelector("[data-treffer]").textContent = worte.length ? `${n} Treffer` : "";
    for (const z of el.querySelectorAll("[data-zaehlt]")) {
      const bereich = el.querySelector(`[id="${CSS.escape(z.dataset.zaehlt)}"]`);
      const alle = bereich ? bereich.querySelectorAll("[data-such]").length : 0;
      const da = bereich ? bereich.querySelectorAll("[data-such]:not([hidden])").length : 0;
      z.textContent = !alle ? "" : da === alle ? alle : `${da}/${alle}`;
      z.parentElement.classList.toggle("leer", alle > 0 && !da);
    }
  };
  const springe = id => {
    if (feld.value) { feld.value = ""; filtern(); }  // das Ziel könnte gerade ausgeblendet sein
    return springeZu(el, id);
  };
  feld.addEventListener("input", filtern);
  wahl.addEventListener("change", () => { if (wahl.value) springeZu(el, wahl.value); wahl.value = ""; });
  el.addEventListener("click", ev => {
    const b = ev.target.closest("[data-ziel]");
    if (!b) return;
    ev.preventDefault();
    // steht das Ziel in einem anderen Unterreiter (z. B. Vorschläge → Attribute), wechselt datenmodell.js dorthin
    if (!springe(b.dataset.ziel)) el.dispatchEvent(new CustomEvent("dm-ziel", { bubbles: true, detail: b.dataset.ziel }));
  });
  filtern();
  return { springe };
}
