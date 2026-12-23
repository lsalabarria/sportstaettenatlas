// Datenmodell → Attribute: alle Merkmale je Klasse als Tabelle, dazu die Felder je Anlagentyp
// und die Auswahllisten.
import { esc } from "../../lib/text.js";
import { navigation, suchleiste, verdrahte } from "./gemeinsam.js";

export function attribute(el, d) {
  const listen = new Set(d.listen.map(l => l.name));
  const klassen = [...d.klassen.filter(k => !k.vorschlag), ...d.klassen.filter(k => k.vorschlag)];
  const zielVon = name => (listen.has(name) ? `dm-liste-${name}` : `dm-klasse-${name}`);
  const link = (ziel, text, titel = "") => `<a href="#" data-ziel="${esc(ziel)}"${titel ? ` title="${esc(titel)}"` : ""}>${esc(text)}</a>`;
  const ziele = [...klassen.map(k => [`dm-klasse-${k.name}`, k.titel]),
    ["dm-merkmale", "Felder je Anlagentyp"], ["dm-listen", "Auswahllisten"]];
  const zeile = (k, f) => {
    const regeln = f.regeln.map(esc);
    if (f.nur_typen) regeln.push(link("dm-merkmale", "nur für bestimmte Typen", f.nur_typen));
    if (f.nur_kategorien) regeln.push(`nur bei ${esc(f.nur_kategorien)}`);
    const such = [k.titel, f.name, f.titel, f.typ, f.beschreibung, ...f.regeln].join(" ").toLowerCase();
    return `<tr data-such="${esc(such)}"><td><code>${esc(f.name)}</code></td><td>${esc(f.titel)}</td>`
      + `<td>${f.ziel ? link(zielVon(f.ziel), f.typ) : esc(f.typ)}</td><td>${f.pflicht ? "ja" : ""}</td>`
      + `<td>${regeln.join("; ")}</td><td>${esc(f.beschreibung)}</td></tr>`;
  };
  const tabelle = (kopf, zeilen) => `<div class="dm-tabelle"><table class="tabelle"><thead><tr>`
    + `${kopf.map(t => `<th>${t}</th>`).join("")}</tr></thead><tbody>${zeilen}</tbody></table></div>`;
  el.innerHTML = `<h2>Attribute</h2><p class="dm-text">Alle Merkmale mit Typ und Regeln. „Pflicht“ heißt: Ohne den Wert ist der `
    + `Datensatz unvollständig. „Hinweis“ nennt Prüfungen, die nur auf Auffälliges aufmerksam machen; „nur für bestimmte Typen“ `
    + `heißt: Das Formular zeigt das Feld nur dort. Leere Angaben werden weggelassen.</p>`
    + `<div class="dm-rahmen">${navigation(ziele)}<div>${suchleiste(ziele, "Suchen: Feld, Bezeichnung, Beschreibung …")}`
    + klassen.map(k => `<section id="dm-klasse-${esc(k.name)}" data-abschnitt><h3>${esc(k.titel)}</h3>`
      + (k.beschreibung ? `<p class="dm-text">${esc(k.beschreibung)}</p>` : "")
      + (k.ablage ? `<p class="dm-text klein">${esc(k.ablage)}</p>` : "")
      + tabelle(["Feld", "Bezeichnung", "Typ", "Pflicht", "Regeln", "Beschreibung"], k.felder.map(f => zeile(k, f)).join(""))
      + (k.beispiel ? `<details><summary>Beispiel</summary><pre>${esc(JSON.stringify(k.beispiel, null, 2))}</pre></details>` : "")
      + `</section>`).join("")
    + `<section id="dm-merkmale" data-abschnitt><h3>Felder je Anlagentyp</h3><p class="dm-text">Felder, die hier nicht stehen, gelten für alle Typen.</p>`
    + tabelle(["Anlagentypen", "Felder"], d.merkmale.map(m => `<tr data-such="${esc(`${m.typen} ${m.felder.join(" ")}`.toLowerCase())}">`
      + `<td>${esc(m.typen)}</td><td>${esc(m.felder.join(", ")) || "–"}</td></tr>`).join(""))
    + (d.ohne_merkmale.length ? `<p class="dm-text">Ohne eigene Liste – hier sind alle Felder möglich: ${esc(d.ohne_merkmale.join(", "))}.</p>` : "")
    + `</section><section id="dm-listen" data-abschnitt><h3>Auswahllisten</h3>`
    + tabelle(["Liste", "Werte"], d.listen.map(l => `<tr id="dm-liste-${esc(l.name)}" data-such="${esc(`${l.titel} ${l.werte.join(" ")}`.toLowerCase())}">`
      + `<td>${esc(l.titel)}</td><td>${l.werte.map(w => esc(w)).join(" · ")}</td></tr>`).join(""))
    + `</section></div></div>`;
  verdrahte(el);
}
