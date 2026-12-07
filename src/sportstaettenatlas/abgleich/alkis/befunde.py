"""Befunde (daten/abgleich/alkis.csv) auf die Dateien der Webseite anwenden – ohne Geo-Bibliotheken.

Ein Befund gilt für die ALKIS-Sportstätte, die am nächsten an seinem Bezugspunkt liegt, wenn
sie höchstens `modell.PRUEFUNG["quelle_m"]` Meter entfernt ist; ALKIS-IDs werden nicht
gespeichert, weil sie sich bei jeder Lieferung ändern können. Liegt keine Sportstätte so nah,
wirkt der Befund nicht (Warnung im Log), und die Fläche erscheint wieder wie vorher.

- „keine Sportstätte“, „gibt es nicht mehr“: die Sportstätte bekommt `befund` und
  `befund_datum` (Liste: Gruppe „Fehler in ALKIS“).
- „gehört zu Sportstätte“: dazu `verifikation_stufe` „bestätigt“ und `alt_atlas_id`/`alt_name`
  der Sportstätte des Atlas; deren Punkt verschwindet aus atlas_abgleich.geojson, und die
  Zusammenfassung zählt sie als „in ALKIS“.

`neu_seit` vergleicht mit dem vorigen Ergebnis (webseite/abgleich/alkis/): welche Flächen
neu sind und wie viele verschwunden – nur über die Lage, denn die IDs der ALKIS-Sportstätten
sind fortlaufend nummeriert (pipeline.py) und verschieben sich, wenn eine Fläche dazukommt.
"""

from __future__ import annotations

from ... import modell
from ..raum import Raster
from .stufen import STUFE_BESTAETIGT
from .webdaten import STATUS

ZUORDNUNG = modell.QUELLEN["alkis"]["zuordnung"]


def _punkt(f: dict) -> tuple[float, float] | None:
    """(lat, lon) einer Sportstätte: die Spalten lat/lon, sonst die Mitte der Geometrie."""
    p = f.get("properties") or {}
    if p.get("lat") is not None and p.get("lon") is not None:
        return float(p["lat"]), float(p["lon"])
    koordinaten: list = []

    def sammle(x):
        if x and isinstance(x[0], (int, float)):
            koordinaten.append(x)
        else:
            for y in x or ():
                sammle(y)

    sammle((f.get("geometry") or {}).get("coordinates"))
    if not koordinaten:
        return None
    lons, lats = [k[0] for k in koordinaten], [k[1] for k in koordinaten]
    return (min(lats) + max(lats)) / 2, (min(lons) + max(lons)) / 2


def _raster(features: list[dict]) -> Raster:
    """Raster der Flächen; jeder Eintrag kennt seinen Index in `features`."""
    eintraege = []
    for i, f in enumerate(features):
        if (p := _punkt(f)) is not None:
            eintraege.append({"lat": p[0], "lon": p[1], "i": i})
    return Raster(eintraege)


def _ort(z: dict) -> str:
    return f"{z['lat']:.5f}, {z['lon']:.5f}"


def wende_an(dateien: dict, befunde: list[dict], namen: dict[str, str] | None = None) -> list[str]:
    """Befunde in die Dateien von webdaten.webdaten eintragen (ändert `dateien`).
    `namen`: ID → Name der Sportstätten des Atlas. Liefert Warnungen fürs Log."""
    staetten = dateien.get("sportstaetten.geojson", {}).get("features", [])
    raster = _raster(staetten)
    max_m = modell.PRUEFUNG["quelle_m"]
    warnungen = []
    treffer: dict[int, dict] = {}  # Sportstätte → Befund (spätere Zeilen gelten)
    for z in befunde:
        n = raster.naechste(z["lat"], z["lon"], max_m)
        if n is None:
            warnungen.append(
                f"Befund „{z['befund']}“ vom {z['datum']} bei {_ort(z)}: keine ALKIS-Sportstätte "
                f"im Umkreis von {max_m} m – er wirkt nicht mehr (prüfen, ob ALKIS das korrigiert hat)"
            )
            continue
        treffer[n[1]["i"]] = z
    zugeordnet: dict[str, str] = {}  # ALKIS-ID → Atlas-ID
    for i, z in treffer.items():
        p = staetten[i]["properties"]
        p["befund"], p["befund_datum"] = z["befund"], z["datum"]
        if z["befund"] == ZUORDNUNG:
            sid = z["sportstaette_id"]
            p["verifikation_stufe"] = STUFE_BESTAETIGT
            p["alt_atlas_id"] = sid
            if name := (namen or {}).get(sid):
                p["alt_name"] = name
            zugeordnet[str(p.get("sportstaette_id"))] = sid
    if zugeordnet:  # Anlagen übernehmen die Stufe ihrer Sportstätte
        for f in dateien.get("sportanlagen.geojson", {}).get("features", []):
            if str(f["properties"].get("sportstaette_id")) in zugeordnet:
                f["properties"]["verifikation_stufe"] = STUFE_BESTAETIGT
        _atlas_zuordnen(dateien, set(zugeordnet.values()))
    return warnungen


def _atlas_zuordnen(dateien: dict, ids: set[str]) -> None:
    """Zugeordnete Atlas-Einträge aus atlas_abgleich nehmen und als „in ALKIS“ zählen."""
    atlas = dateien.get("atlas_abgleich.geojson")
    if not atlas:
        return
    z = dateien.get("zusammenfassung.json")
    status = list(STATUS)
    bleiben = []
    for f in atlas["features"]:
        p = f["properties"]
        if str(p.get("alt_atlas_id")) not in ids:
            bleiben.append(f)
            continue
        if z and p.get("status") in status:
            ars = p.get("ars")
            zaehler = z["je_gemeinde"].get(ars) if ars else z["ohne_gemeinde"]
            if zaehler:
                zaehler[status.index(p["status"])] -= 1
                zaehler[0] += 1
    atlas["features"] = bleiben


def neu_seit(vorher: dict | None, jetzt: dict) -> tuple[list[dict], int]:
    """Sportstätten in `jetzt` ohne Fläche des vorigen Ergebnisses im Umkreis von quelle_m, und
    die Zahl der vorigen ohne Fläche in `jetzt` im Umkreis. Ohne vorheriges Ergebnis: nichts."""
    if not vorher:
        return [], 0
    max_m = modell.PRUEFUNG["quelle_m"]
    alt, neu = vorher.get("features", []), jetzt.get("features", [])
    r_alt, r_neu = _raster(alt), _raster(neu)

    def fehlt(f: dict, raster: Raster) -> bool:
        p = _punkt(f)
        return p is not None and raster.naechste(p[0], p[1], max_m) is None

    return [f for f in neu if fehlt(f, r_alt)], sum(fehlt(f, r_neu) for f in alt)


def nahe_befunden(flaechen: list[dict], befunde: list[dict]) -> list[str]:
    """Warnungen für neue Flächen, die nah an einem Befund liegen (er gilt dann vielleicht
    für die neue Fläche)."""
    max_m = modell.PRUEFUNG["quelle_m"]
    raster = Raster(befunde)
    out = []
    for f in flaechen:
        p = _punkt(f)
        if p is None or (n := raster.naechste(p[0], p[1], max_m)) is None:
            continue
        z = n[1]
        name = f["properties"].get("name") or f["properties"].get("typ") or "ohne Namen"
        out.append(
            f"neue ALKIS-Fläche „{name}“ bei {p[0]:.5f}, {p[1]:.5f} liegt nah am Befund "
            f"„{z['befund']}“ vom {z['datum']} – prüfen, ob er noch passt"
        )
    return out
