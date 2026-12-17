// Seite: Einstellungen aus konfig.js, Kopfzeile, Laden und Fehler, Dateien aus daten/.
import { ATLAS } from "./daten/schema.js";
import { esc } from "./lib/text.js";

export const KONFIG = window.KONFIG || {};

// Kopf- und Fußzeile: oben nur der Titel (Vorschläge über den Reiter „Vorschlag“), die Links
// aus konfig.js unten rechts, damit die Unterreiter in der zweiten Zeile Platz haben. „Bug
// melden“ öffnet ein neues Ticket auf GitHub (konfig.js: fehler_url).
export function kopfzeile() {
  const k = KONFIG, fuss = document.getElementById("fusslinks");
  const link = (u, text, extra = "") => u ? `<a href="${esc(u)}"${extra}`
    + `${/^https?:/.test(u) ? ' target="_blank" rel="noopener"' : ""}>${text}</a>` : "";
  if (k.titel) { document.querySelector("#kopf h1").textContent = k.titel; document.title = k.titel; }
  // oben rechts: Tag des letzten Datenupdates (daten/datenstand.txt, beim Bauen ins Schema)
  const stand = ATLAS().datenstand, standEl = document.getElementById("datenstand");
  if (stand && standEl) {
    standEl.textContent = `Letztes Datenupdate: ${stand.split("-").reverse().join(".")}`;
    standEl.hidden = false;
  }
  fuss.innerHTML = link("handbuch.html", "Handbuch") + link("daten/", "Daten herunterladen")
    + link(k.fehler_url, "Bug melden", " data-fehler")
    + link(k.impressum_url, "Impressum") + link(k.datenschutz_url, "Datenschutz");
  // Adresse der Seite und Browser in die Ticket-Vorlage übernehmen (Felder in
  // .github/ISSUE_TEMPLATE/fehler.yml); erst beim Klick, damit Ansicht und Gebiet stimmen
  const bug = fuss.querySelector("[data-fehler]");
  if (bug) bug.addEventListener("click", () => {
    const u = new URL(k.fehler_url, location.href);
    u.searchParams.set("seite", location.href);
    u.searchParams.set("browser", navigator.userAgent);
    bug.href = u.toString();
  });
}

const ladenEl = document.getElementById("laden");
export function zeigeLaden(text) {
  ladenEl.className = ""; ladenEl.hidden = false;
  ladenEl.innerHTML = `<span class="kreisel"></span><span>${esc(text)}</span>`;
}
export function fertig() { ladenEl.hidden = true; }
export function zeigeFehler(text) {
  ladenEl.hidden = false; ladenEl.className = "fehler"; ladenEl.textContent = text;
}
export function ladeFehler(fehler) {
  zeigeFehler(`Die Daten konnten nicht geladen werden (${fehler.message}).`);
}

// Datei aus daten/ laden; fehlt sie → null. Immer beim Server nachfragen (no-cache: ist sie
// unverändert, kommt nur „304“), sonst passen nach dem Neubauen alte Daten aus dem Zwischen-
// speicher des Browsers nicht zu den neuen Skripten (die tragen ?v=… und laden neu).
export async function holeJson(name) {
  const r = await fetch("daten/" + name, { cache: "no-cache" });
  if (r.status === 404) return null;
  if (!r.ok) throw new Error(`${name}: HTTP ${r.status}`);
  return r.json();
}
