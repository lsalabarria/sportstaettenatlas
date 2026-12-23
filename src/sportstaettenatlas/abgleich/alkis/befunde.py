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

`stillgelegte` behandelt die stillgelegten Sportstätten des Atlas (daten/stillgelegt/): eine
ALKIS-Sportstätte, die nur zu solchen passt, ist „bestätigt – aber nicht aktuell“ (ALKIS führt
sie noch); ihre Atlas-Punkte verschwinden, und die Zusammenfassung zählt sie nicht mehr.

`neu_seit` vergleicht mit dem vorigen Ergebnis (webseite/abgleich/alkis/): welche Flächen
neu sind und wie viele verschwunden – nur über die Lage, denn die IDs der ALKIS-Sportstätten
sind fortlaufend nummeriert (pipeline.py) und verschieben sich, wenn eine Fläche dazukommt.
"""

from __future__ import annotations

from ... import modell
from ..raum import Raster
from .stufen import STUFE_BESTAETIGT, STUFE_NICHT_AKTUELL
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


def _ids(w) -> list[str]:
    """IDs des Atlas an einer ALKIS-Sportstätte (mehrere mit „ | “ verkettet)."""
    if isinstance(w, list):
        return [str(x) for x in w if x]
    return [x.strip() for x in str(w or "").split("|") if x.strip()]


def veraltet(dateien: dict, bestand: set[str], stillgelegt: set[str]) -> tuple[int, int]:
    """Wie weit das gespeicherte Ergebnis hinter dem Bestand liegt: (Sportstätten, die darin noch
    fehlen; IDs darin, die es weder im Bestand noch stillgelegt gibt). Die Zuordnung Atlas ↔ ALKIS
    rechnet nur der Befehl `alkis`."""
    drin: set[str] = set()
    for datei in ("sportstaetten.geojson", "atlas_abgleich.geojson"):
        for f in dateien.get(datei, {}).get("features", []):
            p = f["properties"]
            drin.update(_ids(p.get("alt_atlas_id")) or _ids(p.get("alt_id")))
    return len(bestand - drin), len(drin - bestand - stillgelegt)


def stillgelegte(
    dateien: dict,
    stillgelegt: dict[str, tuple[float, float] | None],
    im_bestand: set[str],
    ars_von=None,
) -> int:
    """Stillgelegte Sportstätten (ID → (lon, lat)) in den Dateien von webdaten.webdaten
    berücksichtigen (ändert `dateien`): Eine bestätigte ALKIS-Sportstätte, deren Atlas-Einträge
    alle stillgelegt sind (und keiner mehr im Bestand), wird „bestätigt – aber nicht aktuell“,
    ihre Sportanlagen auch; Atlas-Punkte stillgelegter fallen weg; die Zusammenfassung zählt sie
    nicht mehr (Gemeinde über `ars_von`, wie beim Abgleich die Lage des Atlas-Eintrags).
    Liefert die Zahl der ALKIS-Sportstätten, die „nicht aktuell“ wurden."""
    if not stillgelegt:
        return 0
    z = dateien.get("zusammenfassung.json")
    status = list(STATUS)

    def weniger(ars, i):
        if not z:
            return
        zaehler = z["je_gemeinde"].get(ars) if ars else z["ohne_gemeinde"]
        if zaehler and zaehler[i] > 0:
            zaehler[i] -= 1

    nicht_aktuell, gezaehlt = set(), set()
    for f in dateien.get("sportstaetten.geojson", {}).get("features", []):
        p = f["properties"]
        ids = _ids(p.get("alt_atlas_id")) or _ids(p.get("alt_id"))
        if p.get("verifikation_stufe") != STUFE_BESTAETIGT or not ids:
            continue
        if all(i in stillgelegt and i not in im_bestand for i in ids):
            p["verifikation_stufe"] = STUFE_NICHT_AKTUELL
            nicht_aktuell.add(str(p.get("sportstaette_id")))
            for i in ids:
                if i not in gezaehlt:  # zählte als „in ALKIS“
                    gezaehlt.add(i)
                    lage = stillgelegt[i]
                    weniger(ars_von(*lage) if ars_von and lage else None, 0)
    for f in dateien.get("sportanlagen.geojson", {}).get("features", []):
        if str(f["properties"].get("sportstaette_id")) in nicht_aktuell:
            f["properties"]["verifikation_stufe"] = STUFE_NICHT_AKTUELL
    if atlas := dateien.get("atlas_abgleich.geojson"):
        bleiben = []
        for f in atlas["features"]:
            p = f["properties"]
            sid = str(p.get("alt_atlas_id") or p.get("alt_id") or "")
            if sid in stillgelegt and sid not in im_bestand:
                if p.get("status") in status:
                    weniger(p.get("ars"), status.index(p["status"]))
            else:
                bleiben.append(f)
        atlas["features"] = bleiben
    return len(nicht_aktuell)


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
