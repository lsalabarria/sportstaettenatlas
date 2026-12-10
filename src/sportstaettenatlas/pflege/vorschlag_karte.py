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
import urllib.request
from html import escape
from pathlib import Path

from ..hilfen import ERGEBNISSE
from .vorschlaege import Antwort

KARTE = ERGEBNISSE / "vorschlaege_karte.html"
LEAFLET = ERGEBNISSE / "cache" / "leaflet"
# Leaflet lokal einbinden (einmalig geladen), damit die Seite ohne Netz läuft; eigene, kleine
# Fassung statt aus webseite/ zu importieren (der Kern importiert nicht aus der Ausgabe-Schicht).
LEAFLET_URL = "https://unpkg.com/leaflet@1.9.4/dist"
LEAFLET_DATEIEN = ("leaflet.js", "leaflet.css")
SEITE_URL = "https://sportstaettenatlas-rlp.de"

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
    link = f"{seite_url.rstrip('/')}/#ansicht=liste&id={sid}" if (seite_url and sid) else ""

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
        extra = []
        if v.get("anlagen"):
            extra.append(f"{len(v['anlagen'])} Anlage(n) gesetzt")
        if v.get("entfernte_anlagen"):
            extra.append(f"{len(v['entfernte_anlagen'])} Anlage(n) entfernt")
        return basis(sid, "geaendert", name, lat, lon, zeilen + extra)

    if art == "anlagen":
        vorhanden = _meta(daten, sid)
        lat, lon = _lage(vorhanden)
        name = (vorhanden or {}).get("name") or ""
        zeilen = []
        if v.get("anlagen"):
            zeilen.append(f"{len(v['anlagen'])} Anlage(n) gesetzt")
        if v.get("entfernte_anlagen"):
            zeilen.append(f"{len(v['entfernte_anlagen'])} Anlage(n) entfernt")
        return basis(sid, "geaendert", name, lat, lon, zeilen)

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


def eintraege(antworten: list[Antwort], daten: Path, seite_url: str = SEITE_URL) -> list[dict]:
    """Alle Vorschläge als Karteneinträge, in der Reihenfolge des Exports."""
    return [_eintrag(a, Path(daten), seite_url) for a in antworten]


def _leaflet_bereit(ziel: Path) -> bool:
    """Leaflet (js und css) in `ziel` sicherstellen; True, wenn danach vorhanden. Lädt einmalig
    vom CDN; ohne Netz False, dann bindet die Seite Leaflet direkt vom CDN ein."""
    if all((ziel / d).exists() for d in LEAFLET_DATEIEN):
        return True
    try:
        ziel.mkdir(parents=True, exist_ok=True)
        for d in LEAFLET_DATEIEN:
            with urllib.request.urlopen(f"{LEAFLET_URL}/{d}", timeout=30) as r:
                (ziel / d).write_bytes(r.read())
        return True
    except OSError:
        return False


def schreibe(
    antworten: list[Antwort],
    daten: Path,
    ziel: Path = KARTE,
    seite_url: str = SEITE_URL,
    leaflet: Path = LEAFLET,
) -> Path:
    """Die Karte als eigenständige HTML-Datei schreiben; gibt ihren Pfad zurück. Leaflet wird
    lokal eingebunden (einmalig geladen); fehlt es (kein Netz), lädt die Seite es vom CDN."""
    ziel = Path(ziel)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    daten = Path(daten)
    liste = eintraege(antworten, daten, seite_url)

    if _leaflet_bereit(Path(leaflet)):
        rel = os.path.relpath(Path(leaflet), ziel.parent)
        css = f"{rel}/leaflet.css"
        js = f"{rel}/leaflet.js"
    else:  # ohne Netz nicht lokal vorhanden: als Rückfall das CDN
        css = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"
        js = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"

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
  body {{ margin: 0; font: 15px/1.45 system-ui, sans-serif; color: #1a1a1a; }}
  header {{ padding: 10px 16px; border-bottom: 1px solid #ddd; }}
  header h1 {{ font-size: 18px; margin: 0 0 2px; }}
  header p {{ margin: 0; color: #555; font-size: 13px; }}
  #oben {{ display: flex; gap: 0; height: 70vh; min-height: 420px; }}
  #karte {{ flex: 1 1 60%; }}
  #liste {{ flex: 1 1 40%; max-width: 520px; overflow-y: auto; border-left: 1px solid #ddd;
            padding: 8px 12px; }}
  #unten {{ padding: 10px 16px 32px; }}
  .e {{ border: 1px solid #e3e3e3; border-left-width: 5px; border-radius: 6px; padding: 8px 10px;
        margin: 8px 0; cursor: pointer; }}
  .e:hover, .e.aktiv {{ background: #f4f8fb; }}
  .e .kopf {{ display: flex; justify-content: space-between; gap: 8px; align-items: baseline; }}
  .e .art {{ font-weight: 600; }}
  .e .name {{ font-weight: 600; }}
  .e .meta {{ color: #666; font-size: 12px; font-variant-numeric: tabular-nums; }}
  .e .id {{ font-family: ui-monospace, monospace; font-size: 12px; color: #555;
            word-break: break-all; }}
  .e ul {{ margin: 4px 0 0; padding-left: 18px; }}
  .e a {{ font-size: 13px; }}
  #unten .e {{ cursor: default; }}
  h2 {{ font-size: 15px; margin: 16px 0 4px; }}
  .leer {{ color: #777; }}
</style>
</head>
<body>
<header>
  <h1>Vorschläge auf der Karte</h1>
  <p>{anzahl} Vorschläge · {mit} mit Ort auf der Karte · {ohne} ohne Ort (unten)</p>
</header>
<div id="oben">
  <div id="karte"></div>
  <div id="liste"></div>
</div>
<div id="unten"></div>
<script src="{js}"></script>
<script>
const DATEN = {daten};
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
  if (e.link) h += `<div><a href="${{esc(e.link)}}" target="_blank" rel="noopener">Zur Seite der Sportstätte</a></div>`;
  return h;
}}

const liste = document.getElementById("liste");
const unten = document.getElementById("unten");
const marker = [], karten = [];
let aktiv = null;
function waehle(i) {{
  if (aktiv != null && karten[aktiv]) karten[aktiv].classList.remove("aktiv");
  aktiv = i;
  const el = karten[i];
  if (el) {{ el.classList.add("aktiv"); el.scrollIntoView({{ block: "nearest" }}); }}
  if (marker[i]) {{ karte.flyTo(marker[i].getLatLng(), Math.max(karte.getZoom(), 14)); marker[i].openPopup(); }}
}}

const punkte = [];
DATEN.forEach((e, i) => {{
  if (e.lat != null && e.lon != null) {{
    const el = document.createElement("div");
    el.className = "e"; el.style.borderLeftColor = e.farbe; el.innerHTML = inhalt(e);
    el.onclick = ev => {{ if (ev.target.tagName !== "A") waehle(i); }};
    liste.appendChild(el); karten[i] = el;
    const m = L.circleMarker([e.lat, e.lon], {{ radius: 8, weight: 2, color: "#fff",
      fillColor: e.farbe, fillOpacity: 0.9 }}).addTo(karte);
    m.bindPopup(inhalt(e), {{ maxWidth: 360 }});
    m.on("click", () => waehle(i));
    marker[i] = m; punkte.push([e.lat, e.lon]);
  }}
}});
if (punkte.length) karte.fitBounds(punkte, {{ padding: [40, 40], maxZoom: 15 }});
if (!liste.children.length) liste.innerHTML = '<p class="leer">Keine Änderung mit Ort.</p>';

const ohnePunkt = DATEN.filter(e => e.lat == null || e.lon == null);
let h = `<h2>Ohne Ort (${{ohnePunkt.length}})</h2>`;
if (!ohnePunkt.length) h += '<p class="leer">keine</p>';
h += ohnePunkt.map(e => {{
  const el = document.createElement("div"); el.className = "e"; el.style.borderLeftColor = e.farbe;
  el.innerHTML = inhalt(e); return el.outerHTML;
}}).join("");
unten.innerHTML = h;
</script>
</body>
</html>
"""
