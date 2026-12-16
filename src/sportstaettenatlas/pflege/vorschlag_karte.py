"""Eine Karte der Änderungen aus einem Vorschlags-Export: je Vorschlag ein Marker am
betroffenen Punkt (neu, geändert, gelöscht, Befund), farbig nach Art, daneben eine Liste
mit derselben Reihenfolge. Änderungen ohne eigenen Punkt (Organisation, Sportkomplex,
Stützpunkt) stehen in einer Liste unter der Karte.

Jeder Eintrag nennt die **Antwort** (die Zeile im Export) und die **ID** des Objekts, das
sich ändert, dazu bei „geändert“ im Popup, welche Felder sich ändern, und einen Link zur
Seite der Sportstätte. Rein lesend: liest daten/ nur, um Lage und Name vorhandener
Sportstätten zu holen, und schreibt allein die HTML-Datei.
"""

from __future__ import annotations

import json
import os
from collections import Counter
from html import escape
from pathlib import Path

from ..bestand.pruefung import PRUEFUNGEN
from ..hilfen import ERGEBNISSE, LEAFLET_URL, lade_einmal
from .vorschlaege import Antwort

KARTE = ERGEBNISSE / "vorschlaege_karte.html"
LEAFLET = ERGEBNISSE / "cache" / "leaflet"
# Leaflet lokal einbinden (einmalig geladen), damit die Seite ohne Netz läuft
LEAFLET_DATEIEN = ("leaflet.js", "leaflet.css")
SEITE_URL = "https://lsalabarria.github.io/sportstaettenatlas/"

BASEMAP = (
    "https://sgx.geodatenzentrum.de/wmts_basemapde/tile/1.0.0/"
    "de_basemapde_web_raster_farbe/default/GLOBAL_WEBMERCATOR/{z}/{y}/{x}.png"
)
BKG = "&copy; basemap.de / BKG (CC BY 4.0)"

# Art → (Beschriftung, Farbe). „aenderung“/„anlagen“ fallen unter „geändert“.
ARTEN = {
    "neu": ("neue Sportstätte", "#1a9850"),
    "geaendert": ("geändert", "#2c7fb8"),
    "geloescht": ("gelöscht", "#d73027"),
    "befund": ("Befund", "#f46d43"),
    "sonst": ("Änderung", "#756bb1"),
}


def _meta(daten: Path, sid: str) -> dict | None:
    """Die Sportstätte <sid> aus daten/<Land>/<Kreis>/<sid>/<sid>_meta.json (oder None)."""
    for p in daten.glob(f"*/*/{sid}/{sid}_meta.json"):
        try:
            return json.loads(p.read_text("utf-8"))
        except OSError:
            return None
    return None


def _lage(obj: dict | None) -> tuple[float | None, float | None]:
    lage = (obj or {}).get("lage") or {}
    return lage.get("lat"), lage.get("lon")


def _adresse(obj: dict | None) -> str:
    a = (obj or {}).get("adresse") or {}
    teile = [a.get("strasse"), a.get("hausnummer"), a.get("plz"), a.get("ort")]
    return " ".join(str(t) for t in teile if t)


def _wert(x: object) -> str:
    if isinstance(x, dict):
        return ", ".join(f"{k}: {_wert(v)}" for k, v in x.items() if v not in (None, "", []))
    if isinstance(x, list):
        return ", ".join(_wert(v) for v in x)
    return str(x)


def _eintrag(a: Antwort, daten: Path, seite_url: str) -> dict:
    """Ein Vorschlag als Karteneintrag: Art, Objekt-ID, Name, Lage, Zeilen, Link."""
    v = a.vorschlag
    art = v.get("art", "?")
    sid = v.get("sportstaette_id") or ""
    st = v.get("sportstaette") or {}
    seite = seite_url.rstrip("/")
    link = f"{seite}/#ansicht=liste&id={sid}" if (seite_url and sid) else ""  # alle Angaben
    link_karte = f"{seite}/#id={sid}" if (seite_url and sid) else ""  # Karte mit offenem Fenster

    def basis(objekt_id: str, anzeige: str, name: str, lat, lon, zeilen: list[str]) -> dict:
        return {
            "antwort": a.id,
            "art": anzeige,
            "label": ARTEN[anzeige][0],
            "farbe": ARTEN[anzeige][1],
            "objekt_id": objekt_id,
            "name": name,
            "lat": lat,
            "lon": lon,
            "zeilen": zeilen,
            "link": link,
            "link_karte": link_karte,
        }

    if art == "aenderung" and v.get("loeschen"):
        vorhanden = _meta(daten, sid)
        lat, lon = _lage(vorhanden)
        name = (vorhanden or {}).get("name") or st.get("name") or ""
        grund = v.get("loeschgrund") or ""
        return basis(sid, "geloescht", name, lat, lon, [f"Grund: {grund}"] if grund else [])

    if art == "neu":
        lat, lon = _lage(st)
        zeilen = [f"Kategorie: {st['kategorie']}"] if st.get("kategorie") else []
        if adr := _adresse(st):
            zeilen.append(f"Adresse: {adr}")
        if st.get("sportarten"):
            zeilen.append(f"Sportarten: {_wert(st['sportarten'])}")
        return basis(
            sid or "(wird beim Übernehmen vergeben)", "neu", st.get("name") or "", lat, lon, zeilen
        )

    if art == "aenderung":
        vorhanden = _meta(daten, sid)
        lat, lon = _lage(vorhanden)
        name = (vorhanden or {}).get("name") or ""
        felder = v.get("geaendert") or [k for k in st if k != "id"]
        from ..modell.werte import hole  # Wert eines Feldpfads (z. B. adresse.plz); None, wenn weg

        zeilen = []
        for feld in felder:
            w = hole(st, feld)
            zeilen.append(
                f"{feld}: {_wert(w)}" if w not in (None, "", []) else f"{feld}: (geleert)"
            )
        return basis(sid, "geaendert", name, lat, lon, zeilen + _anlagen_zeilen(v))

    if art == "anlagen":
        vorhanden = _meta(daten, sid)
        lat, lon = _lage(vorhanden)
        name = (vorhanden or {}).get("name") or ""
        return basis(sid, "geaendert", name, lat, lon, _anlagen_zeilen(v))

    if art == "quelle":
        p = v.get("bezugspunkt") or {}
        name = v.get("quelle", "")
        return basis(
            sid or "(ohne Sportstätte)",
            "befund",
            name,
            p.get("lat"),
            p.get("lon"),
            [f"Befund: {v.get('befund', '')}"],
        )

    # Organisation, Sportkomplex, Stützpunkt: kein eigener Punkt → Liste unter der Karte
    objekt_id = v.get("id") or sid or "(neu)"
    name = st.get("name") or v.get("name") or ""
    return basis(objekt_id, "sonst", f"{art}: {name}".strip(": "), None, None, [])


def _anlagen_zeilen(v: dict) -> list[str]:
    """Was ein Vorschlag an den Anlagen ändert: Anzahl, je vorhandener Anlage die Felder."""
    zeilen = []
    if v.get("anlagen"):
        zeilen.append(f"{len(v['anlagen'])} Anlage(n) gesetzt")
    for kurz, felder in (v.get("anlagen_geaendert") or {}).items():
        zeilen.append(f"Anlage {kurz}: {', '.join(felder)}")
    if v.get("entfernte_anlagen"):
        zeilen.append(f"{len(v['entfernte_anlagen'])} Anlage(n) entfernt")
    return zeilen


_REIHE = {p: i for i, p in enumerate(PRUEFUNGEN)}  # Reihenfolge der Prüfungen


def _regelfolgen(folgen) -> dict[str, dict]:
    """Antwort → ihre Regelfolgen aus regelfolgen.py: neue und geänderte Regelverstöße (auch
    „vermutlich“ zugeordnete) und welche sie behebt (Namen der Prüfungen)."""
    out: dict[str, dict] = {}
    for x in folgen.liste if folgen else []:
        for a in dict.fromkeys([*x.antworten, *x.vermutlich]):
            f = out.setdefault(a, {"verstoesse": [], "behoben": []})
            if x.art == "behoben":
                if a in x.antworten:
                    f["behoben"].append(x.pruefung)
            else:
                f["verstoesse"].append(
                    {
                        "art": x.art,
                        "pruefung": x.pruefung,
                        "meldung": x.meldung,
                        "vermutlich": a not in x.antworten,
                    }
                )
    return out


def eintraege(
    antworten: list[Antwort],
    daten: Path,
    seite_url: str = SEITE_URL,
    folgen=None,
    konflikte: dict[str, set[str]] | None = None,
) -> list[dict]:
    """Alle Vorschläge als Karteneinträge, in der Reihenfolge des Exports; mit `folgen`
    (regelfolgen.Folgen) je Eintrag auch die Regelverstöße, die er neu erzeugt oder behebt;
    mit `konflikte` (Ergebnis.konflikte, Vorgabe: aus `folgen`) die Antworten, die demselben
    Feld einen anderen Wert geben."""
    rf = _regelfolgen(folgen)
    if konflikte is None:
        konflikte = folgen.ergebnis.konflikte if folgen and folgen.ergebnis else {}
    out = []
    for a in antworten:
        e = _eintrag(a, Path(daten), seite_url)
        f = rf.get(a.id, {})
        e["verstoesse"] = f.get("verstoesse", [])
        behoben = Counter(f.get("behoben", []))
        e["behoben"] = sum(behoben.values())
        # welche: „Ort, 2× Fläche“ (in der Reihenfolge der Prüfungen)
        e["behoben_welche"] = ", ".join(
            f"{n}× {p}" if n > 1 else p
            for p, n in sorted(behoben.items(), key=lambda x: _REIHE.get(x[0], len(_REIHE)))
        )
        e["widerspricht"] = sorted(konflikte.get(a.id, ()), key=lambda x: (len(x), x))
        out.append(e)
    return out


def _leaflet_bereit(ziel: Path) -> bool:
    """Leaflet (js und css) in `ziel` sicherstellen; True, wenn danach vorhanden. Lädt einmalig
    vom CDN; ohne Netz False, dann bindet die Seite Leaflet direkt vom CDN ein."""
    return lade_einmal(ziel, LEAFLET_URL, LEAFLET_DATEIEN)


def schreibe(
    antworten: list[Antwort],
    daten: Path,
    ziel: Path = KARTE,
    seite_url: str = SEITE_URL,
    leaflet: Path = LEAFLET,
    export: str = "",
    folgen=None,
    konflikte: dict[str, set[str]] | None = None,
) -> Path:
    """Die Karte als eigenständige HTML-Datei schreiben; gibt ihren Pfad zurück. Leaflet wird
    lokal eingebunden (einmalig geladen); fehlt es (kein Netz), lädt die Seite es vom CDN.
    `export` ist der Pfad des Exports für den Befehl, den die Seite zum Übernehmen/Ablehnen baut;
    `folgen` (regelfolgen.Folgen): je Vorschlag die Regelverstöße, die er neu erzeugt;
    `konflikte`: Antworten, die sich widersprechen (siehe eintraege)."""
    ziel = Path(ziel)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    daten = Path(daten)
    liste = eintraege(antworten, daten, seite_url, folgen, konflikte)

    if _leaflet_bereit(Path(leaflet)):
        rel = os.path.relpath(Path(leaflet), ziel.parent)
        css = f"{rel}/leaflet.css"
        js = f"{rel}/leaflet.js"
    else:  # ohne Netz nicht lokal vorhanden: als Rückfall das CDN
        css = f"{LEAFLET_URL}/leaflet.css"
        js = f"{LEAFLET_URL}/leaflet.js"

    daten_json = json.dumps(liste, ensure_ascii=False).replace("</", "<\\/")
    mit_punkt = sum(1 for e in liste if e["lat"] is not None and e["lon"] is not None)
    ohne = len(liste) - mit_punkt
    html = _VORLAGE.format(
        css=escape(css, quote=True),
        js=escape(js, quote=True),
        basemap=BASEMAP,
        bkg=escape(BKG),
        anzahl=len(liste),
        mit=mit_punkt,
        ohne=ohne,
        daten=daten_json,
        export=json.dumps(export).replace("</", "<\\/"),
    )
    ziel.write_text(html, encoding="utf-8")
    return ziel


_VORLAGE = """<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Vorschläge auf der Karte</title>
<link rel="stylesheet" href="{css}">
<style>
  :root {{ color-scheme: light; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0 0 120px; font: 15px/1.45 system-ui, sans-serif; color: #1a1a1a; }}
  header {{ padding: 10px 16px; border-bottom: 1px solid #ddd; }}
  header h1 {{ font-size: 18px; margin: 0 0 2px; }}
  header p {{ margin: 0; color: #555; font-size: 13px; }}
  #oben {{ display: flex; gap: 0; height: 70vh; min-height: 420px; }}
  #karte {{ flex: 1 1 60%; }}
  #liste {{ flex: 1 1 40%; max-width: 560px; overflow-y: auto; border-left: 1px solid #ddd;
            padding: 8px 12px; }}
  #unten {{ padding: 10px 16px 24px; }}
  .e {{ border: 1px solid #e3e3e3; border-left-width: 5px; border-radius: 6px; padding: 8px 10px;
        margin: 8px 0; }}
  .e.anklickbar {{ cursor: pointer; }}
  .e.anklickbar:hover, .e.aktiv {{ background: #f4f8fb; }}
  .e.ja {{ background: #eef8ef; border-color: #1a9850; }}
  .e.nein {{ background: #fdeeee; border-color: #d73027; }}
  .e .kopf {{ display: flex; justify-content: space-between; gap: 8px; align-items: baseline; }}
  .e .art {{ font-weight: 600; }}
  .e .name {{ font-weight: 600; }}
  .e .meta {{ color: #666; font-size: 12px; font-variant-numeric: tabular-nums; }}
  .e .regeln {{ margin-top: 6px; padding: 6px 8px; border-radius: 4px; background: #fff4e5;
                border: 1px solid #f0c27b; font-size: 13px; }}
  .e .regeln ul {{ margin: 2px 0 0; }}
  .e .regeln .verm {{ color: #777; }}
  .e .ok {{ margin-top: 6px; color: #1a9850; font-size: 13px; }}
  .e .warn {{ color: #b35806; font-weight: 600; margin-left: 6px; }}
  .e .id {{ font-family: ui-monospace, monospace; font-size: 12px; color: #555;
            word-break: break-all; }}
  .e ul {{ margin: 4px 0 0; padding-left: 18px; }}
  .e a {{ font-size: 13px; }}
  .wahl {{ margin-top: 6px; display: flex; gap: 6px; }}
  .wahl button {{ font: inherit; font-size: 13px; padding: 3px 12px; border: 1px solid #bbb;
                  border-radius: 999px; background: #fff; cursor: pointer; }}
  .wahl button.an.ja {{ background: #1a9850; border-color: #1a9850; color: #fff; }}
  .wahl button.an.nein {{ background: #d73027; border-color: #d73027; color: #fff; }}
  h2 {{ font-size: 15px; margin: 16px 0 4px; }}
  .leer {{ color: #777; }}
  #befehlbar {{ position: fixed; left: 0; right: 0; bottom: 0; background: #1a1a1a; color: #eee;
                padding: 10px 16px; font-size: 13px; }}
  #befehlbar .zeile {{ display: flex; gap: 10px; align-items: center; }}
  #befehl {{ flex: 1; font-family: ui-monospace, monospace; white-space: pre-wrap;
             word-break: break-all; }}
  #kopieren {{ font: inherit; padding: 5px 14px; border: 0; border-radius: 6px; cursor: pointer;
               background: #2c7fb8; color: #fff; }}
  #befehlbar p {{ margin: 6px 0 0; color: #aaa; }}
</style>
</head>
<body>
<header>
  <h1>Vorschläge auf der Karte</h1>
  <p>{anzahl} Vorschläge · {mit} mit Ort auf der Karte · {ohne} ohne Ort (unten). Je Vorschlag
     „Annehmen“ oder „Ablehnen“ wählen; unten steht der Befehl dazu.</p>
</header>
<div id="oben">
  <div id="karte"></div>
  <div id="liste"></div>
</div>
<div id="unten"></div>
<footer id="befehlbar">
  <div class="zeile">
    <code id="befehl"></code>
    <button id="kopieren" type="button">Kopieren</button>
  </div>
  <p>Angenommene werden übernommen (<code>--nur</code>), Abgelehnte kommen nach
     vorschlaege_abgelehnt.txt (<code>--ablehnen</code>) und tauchen nicht wieder auf. Offen
     gelassene bleiben. Danach committen.</p>
</footer>
<script src="{js}"></script>
<script>
const DATEN = {daten};
const EXPORT = {export};
const WAHL = {{}};  // Antwort-ID → "ja" | "nein"
const karte = L.map("karte", {{ preferCanvas: true }});
L.tileLayer("{basemap}", {{ maxNativeZoom: 18, maxZoom: 19, attribution: "{bkg}" }}).addTo(karte);
karte.setView([49.95, 7.45], 8);
const esc = s => String(s == null ? "" : s).replace(/[&<>"]/g, c =>
  ({{ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }}[c]));

function inhalt(e) {{
  let h = `<div class="kopf"><span class="art" style="color:${{e.farbe}}">${{esc(e.label)}}</span>`
    + `<span class="meta">Antwort ${{esc(e.antwort)}}</span></div>`;
  if (e.name) h += `<div class="name">${{esc(e.name)}}</div>`;
  h += `<div class="id">ID: ${{esc(e.objekt_id)}}</div>`;
  if (e.zeilen && e.zeilen.length)
    h += "<ul>" + e.zeilen.map(z => `<li>${{esc(z)}}</li>`).join("") + "</ul>";
  const v = e.verstoesse || [];
  if (v.length)
    h += `<div class="regeln"><b>${{v.length === 1 ? "1 neuer Regelverstoß" : v.length + " neue Regelverstöße"}}</b><ul>` + v.map(r =>
      `<li${{r.vermutlich ? ' class="verm"' : ""}}>${{r.art === "geaendert" ? "geändert – " : ""}}`
      + `<b>${{esc(r.pruefung)}}:</b> ${{esc(r.meldung.replace(/^[A-Za-z_.]+: /, ""))}}${{r.vermutlich ? " (vermutlich)" : ""}}</li>`).join("")
      + "</ul></div>";
  if (e.widerspricht && e.widerspricht.length)
    h += `<div class="regeln"><b>Widerspricht Antwort ${{e.widerspricht.map(esc).join(", ")}}</b> – `
      + "setzt dasselbe Feld anders; nur einen der Vorschläge übernehmen</div>";
  if (e.behoben) h += `<div class="ok">behebt ${{e.behoben === 1 ? "1 Regelverstoß" : e.behoben + " Regelverstöße"}}`
    + `${{e.behoben_welche ? ` (${{esc(e.behoben_welche)}})` : ""}}</div>`;
  if (e.link) h += `<div><a href="${{esc(e.link_karte)}}" target="_blank" rel="noopener">Auf der Karte</a> · `
    + `<a href="${{esc(e.link)}}" target="_blank" rel="noopener">Alle Angaben</a></div>`;
  return h;
}}

const marker = [], karten = [];
let aktiv = null;
function waehle(i) {{
  if (aktiv != null && karten[aktiv]) karten[aktiv].classList.remove("aktiv");
  aktiv = i;
  const el = karten[i];
  if (el) {{ el.classList.add("aktiv"); el.scrollIntoView({{ block: "nearest" }}); }}
  if (marker[i]) {{ karte.flyTo(marker[i].getLatLng(), Math.max(karte.getZoom(), 14)); marker[i].openPopup(); }}
}}

function karteEl(e, i, anklickbar) {{
  const el = document.createElement("div");
  el.className = "e" + (anklickbar ? " anklickbar" : "");
  el.style.borderLeftColor = e.farbe;
  el.innerHTML = inhalt(e);
  const w = document.createElement("div"); w.className = "wahl";
  for (const [wert, text] of [["ja", "Annehmen"], ["nein", "Ablehnen"]]) {{
    const b = document.createElement("button"); b.textContent = text; b.className = wert;
    b.onclick = ev => {{ ev.stopPropagation(); WAHL[e.antwort] = (WAHL[e.antwort] === wert ? undefined : wert); aktualisiere(); }};
    w.appendChild(b);
  }}
  el.appendChild(w);
  if (anklickbar) el.onclick = ev => {{ if (ev.target.tagName !== "A" && ev.target.tagName !== "BUTTON") waehle(i); }};
  karten[i] = el;
  return el;
}}

function aktualisiere() {{
  karten.forEach((el, i) => {{
    const w = WAHL[DATEN[i].antwort];
    el.classList.toggle("ja", w === "ja");
    el.classList.toggle("nein", w === "nein");
    el.querySelectorAll(".wahl button").forEach(b =>
      b.classList.toggle("an", w === b.className.split(" ")[0]));
  }});
  const ja = DATEN.filter(e => WAHL[e.antwort] === "ja").map(e => e.antwort);
  const nein = DATEN.filter(e => WAHL[e.antwort] === "nein").map(e => e.antwort);
  let cmd = "uv run sportstaettenatlas vorschlaege " + EXPORT + " --schreiben --nur " + ja.join(" ");
  if (nein.length) cmd += " --ablehnen " + nein.join(" ");
  const el = document.getElementById("befehl");
  el.textContent = (ja.length || nein.length) ? cmd
    : "Noch nichts gewählt – oben je Vorschlag Annehmen oder Ablehnen.";
}}

const liste = document.getElementById("liste");
const punkte = [];
DATEN.forEach((e, i) => {{
  if (e.lat == null || e.lon == null) return;
  liste.appendChild(karteEl(e, i, true));
  const m = L.circleMarker([e.lat, e.lon], {{ radius: 8, weight: 2, color: "#fff",
    fillColor: e.farbe, fillOpacity: 0.9 }}).addTo(karte);
  m.bindPopup(inhalt(e), {{ maxWidth: 360 }});
  m.on("click", () => waehle(i));
  marker[i] = m; punkte.push([e.lat, e.lon]);
}});
if (punkte.length) karte.fitBounds(punkte, {{ padding: [40, 40], maxZoom: 15 }});
if (!liste.children.length) liste.innerHTML = '<p class="leer">Keine Änderung mit Ort.</p>';

const unten = document.getElementById("unten");
const ohne = DATEN.map((e, i) => [e, i]).filter(([e]) => e.lat == null || e.lon == null);
const h2 = document.createElement("h2"); h2.textContent = `Ohne Ort (${{ohne.length}})`;
unten.appendChild(h2);
if (!ohne.length) {{ const p = document.createElement("p"); p.className = "leer"; p.textContent = "keine"; unten.appendChild(p); }}
ohne.forEach(([e, i]) => unten.appendChild(karteEl(e, i, false)));

document.getElementById("kopieren").onclick = () => navigator.clipboard &&
  navigator.clipboard.writeText(document.getElementById("befehl").textContent);
aktualisiere();
</script>
</body>
</html>
"""
