// Datenmodell → Begriffe: Kategorien und Anlagentypen (nach Oberbegriffen) als Karten mit
// Definition, Abgrenzung und Quelle.
import { esc, zahl } from "../../lib/text.js";
import { merkmale } from "./tabellen.js";
import { navigation, springeZu, suchleiste, verdrahte } from "./gemeinsam.js";

const LIZENZEN = { "https://creativecommons.org/licenses/by/4.0/": "CC BY 4.0" };

export function begriffe(el, d, start) {
  // Zuordnung in beide Richtungen: am Typ, wofür er typisch ist; an der Kategorie ihre Typen
  const kategorien = Object.fromEntries(d.kategorien.map(k => [k.schluessel, k]));
  const verweise = (titel, art, liste) => (liste.length ? `<p class="klein">${titel}: ${liste.map(x =>
    `<a href="#" data-ziel="${art}-${esc(x.schluessel)}">${esc(x.titel)}</a>`).join(", ")}</p>` : "");
  // Merkmale des Typs; die allgemeinen stehen einmal über den Karten
  const m = merkmale(d);
  const felder = w => `<p class="klein">Merkmale: ${!w.felder ? "noch nicht festgelegt, alle möglich"
    : w.felder.length ? m.links(w.felder) : "nur die allgemeinen"}</p>`;
  const karte = (art, w, gruppe = "") => {
    const id = `${art}-${w.schluessel}`;
    const such = [w.titel, w.schluessel, w.beschreibung, ...w.synonyme, ...w.grenzfaelle, gruppe, ...(w.felder || []).map(f => m.titel[f])].join(" ").toLowerCase();
    return `<article class="dm-karte" id="${esc(id)}" data-such="${esc(such)}"><h4>${esc(w.titel)}</h4>`
      + `<code title="Schlüssel">${esc(w.schluessel)}</code>`
      + `<p>${esc(w.beschreibung)}</p>`
      + (w.grenzfaelle.length ? `<ul>${w.grenzfaelle.map(g => `<li>${esc(g)}</li>`).join("")}</ul>` : "")
      + (w.synonyme.length ? `<p class="klein">auch: ${esc(w.synonyme.join(", "))}</p>` : "")
      + verweise("Typisch für", "kategorie", w.kategorien.map(k => kategorien[k]).filter(Boolean))
      + (art === "kategorie" ? verweise("Typische Anlagentypen", "typ", d.typen.filter(t => t.kategorien.includes(w.schluessel))) : "")
      + (art === "typ" ? felder(w) : "")
      + (w.quelle ? `<p class="klein">Quelle: ${esc(w.quelle)}</p>` : "")
      + `<div class="aktionen"><button type="button" data-kopiere="${esc(id)}" title="Link zu diesem Begriff kopieren">Link</button></div></article>`;
  };
  const typenVon = g => d.typen.filter(t => t.oberbegriff === g.schluessel);
  const ziele = [["dm-kategorien", "Sportstättenkategorien"], ["dm-typen", "Anlagentypen"],
    ...d.gruppen.map(g => [`dm-gruppe-${g.schluessel}`, g.titel, true])];
  const kachel = (wert, text) => `<div class="kachel"><div class="wert">${wert}</div><div class="label">${text}</div></div>`;
  el.innerHTML = `<h2>${esc(d.titel)}</h2>`
    + `<p class="klein dm-meta"><span>Version ${esc(d.version)}</span><span>Lizenz: <a href="${esc(d.lizenz)}" target="_blank" rel="noopener">`
    + `${esc(LIZENZEN[d.lizenz] || d.lizenz)}</a></span><a href="daten/sportstaetten.yaml" download>LinkML-Schema (YAML)</a></p>`
    + `<p class="dm-text">${esc(d.beschreibung)}</p>`
    + `<div class="kacheln">${kachel(zahl(d.kategorien.length), "Sportstättenkategorien")}${kachel(zahl(d.typen.length), "Anlagentypen")}`
    + `${kachel(zahl(d.gruppen.length), "Oberbegriffe")}</div>`
    + `<div class="dm-rahmen">${navigation(ziele)}<div>${suchleiste(ziele, "Suchen: Name, Definition, Merkmal …")}`
    + `<section id="dm-kategorien" data-abschnitt><h3>Sportstättenkategorien</h3><p class="dm-text">${esc(d.kategorie_text)}</p>`
    + `<div class="dm-gitter">${d.kategorien.map(w => karte("kategorie", w)).join("")}</div></section>`
    + `<section id="dm-typen" data-abschnitt><h3>Anlagentypen</h3><p class="dm-text">Typ einer einzelnen Sportanlage, nach Oberbegriffen geordnet. „Merkmale“ nennt, `
    + `was es nur bei bestimmten Typen gibt. Bei allen Typen gibt es: ${m.links(m.allgemein)}.</p>`
    + d.gruppen.map(g => `<div id="dm-gruppe-${esc(g.schluessel)}" data-abschnitt><h4 class="dm-gruppe">${esc(g.titel)}`
      + ` <code>${esc(g.schluessel)}</code></h4>${g.beschreibung ? `<p class="dm-text">${esc(g.beschreibung)}</p>` : ""}`
      + `<div class="dm-gitter">${typenVon(g).map(t => karte("typ", t, g.titel)).join("")}</div></div>`).join("")
    + `</section></div></div>`;
  const { springe } = verdrahte(el);
  el.addEventListener("click", ev => {
    const b = ev.target.closest("[data-kopiere]");
    if (!b) return;
    const url = `${location.href.split("#")[0]}#ansicht=datenmodell&modell=begriffe&begriff=${b.dataset.kopiere}`;
    const sage = text => { b.textContent = text; setTimeout(() => { b.textContent = "Link"; }, 1500); };
    (navigator.clipboard ? navigator.clipboard.writeText(url) : Promise.reject()).then(
      () => sage("Kopiert"), () => sage("Nicht möglich"));
  });
  // Adresse mit begriff=<ID>: einmal dorthin springen und hervorheben
  let begriff = start.get("begriff");
  return {
    springe,
    zeigen() {
      if (begriff && springeZu(el, begriff)) el.querySelector(`[id="${CSS.escape(begriff)}"]`).classList.add("ziel");
      begriff = null;
    },
  };
}
