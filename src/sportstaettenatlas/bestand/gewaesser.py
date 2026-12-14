"""Gewässer (Flüsse, Kanäle, Seen) für die Prüfung „Lage am Wasser".

Quelle: Digitales Landschaftsmodell 1:250 000 (DLM250), INSPIRE-Thema Hydro-Physische
Gewässer des BKG, WFS https://sg.geodatenzentrum.de/wfs_dlm250_inspire – Lizenz
dl-de/by-2-0. Einmal geladen und unter results/cache/gewaesser_<land>.json abgelegt.

Nur das Laden braucht geopandas; die Nähe-Prüfung (Gewaesser) arbeitet mit GeoJSON und
ist ohne Geo-Bibliotheken testbar – wie bei gebiete.py.
"""

from __future__ import annotations

import io
import itertools
import json
import logging
import math
import re
from collections import defaultdict

from ..modell.anlagen import GRUPPEN
from .gebiete import _ringe, punkt_in

log = logging.getLogger(__name__)

BKG_WFS = "https://sg.geodatenzentrum.de/wfs_dlm250_inspire"
QUELLENVERMERK = "© GeoBasis-DE / BKG ({jahr}) dl-de/by-2-0 (DLM250, Gewässer)"
# Anlagentypen, die am Wasser liegen müssen: die Gruppe Wassersport und das Naturbad.
WASSER_TYPEN = frozenset(GRUPPEN["wasser"][1]) | {"Naturbad"}
# INSPIRE-Objektarten der physischen Gewässer (Fließgewässer als Linien, Standgewässer als Flächen)
_WASSER_TYP = re.compile(r"watercourse|standingwater|wetland|gewaesser", re.IGNORECASE)


# --- Laden (braucht geopandas) ---------------------------------------------------------


def _typnamen(session, url: str) -> list[str]:
    r = session.get(
        url,
        params={"SERVICE": "WFS", "REQUEST": "GetCapabilities", "VERSION": "2.0.0"},
        timeout=60,
    )
    r.raise_for_status()
    namen = re.findall(r"<(?:wfs:)?Name>\s*([^<\s]+)\s*</(?:wfs:)?Name>", r.text)
    treffer = [n for n in namen if _WASSER_TYP.search(n)]
    if not treffer:
        raise RuntimeError(f"{url}: keine Gewässer-Objektart in den Capabilities")
    return treffer


def _hole(session, url: str, typ: str, land: str, seite: int = 1000):
    import geopandas as gpd
    import pandas as pd

    from ..hilfen import LAENDER

    xmin, ymin, xmax, ymax = LAENDER[land].ausschnitt
    teile, start, json_geht = [], 0, True
    while True:
        params = {
            "SERVICE": "WFS",
            "VERSION": "2.0.0",
            "REQUEST": "GetFeature",
            "TYPENAMES": typ,
            "SRSNAME": "urn:ogc:def:crs:EPSG::25832",
            "BBOX": f"{xmin},{ymin},{xmax},{ymax},urn:ogc:def:crs:EPSG::25832",
            "COUNT": seite,
            "STARTINDEX": start,
        }
        if json_geht:
            params["OUTPUTFORMAT"] = "application/json"
        r = session.get(url, params=params, timeout=300)
        inhalt = r.content
        if json_geht and (not r.ok or b"ExceptionReport" in inhalt[:2000]):
            json_geht = False  # Dienst kann kein JSON → GML
            continue
        r.raise_for_status()
        if inhalt.lstrip()[:1] == b"{":
            fc = json.loads(inhalt)
            teil = gpd.GeoDataFrame.from_features(fc.get("features", []), crs="EPSG:25832")
        else:
            teil = gpd.read_file(io.BytesIO(inhalt))
        if len(teil):
            teile.append(teil)
        if len(teil) < seite:
            break
        start += seite
    if not teile:
        return gpd.GeoDataFrame(geometry=[], crs="EPSG:25832")
    return gpd.GeoDataFrame(pd.concat(teile, ignore_index=True), crs=teile[0].crs)


def _aufbereiten(gdf, vereinfachen_m: float = 20) -> list[dict]:
    """GeoDataFrame → Liste von GeoJSON-Geometrien (WGS84); nur die Geometrie wird gebraucht."""
    import shapely

    if len(gdf) == 0:
        return []
    if gdf.crs is None:
        gdf = gdf.set_crs("EPSG:25832")
    gdf = gdf.to_crs("EPSG:25832")
    gdf = gdf.set_geometry(gdf.geometry.simplify(vereinfachen_m, preserve_topology=True))
    gdf = gdf.to_crs("EPSG:4326")
    gdf = gdf.set_geometry(shapely.set_precision(gdf.geometry.values, 1e-5))
    fc = json.loads(gdf[[gdf.geometry.name]].to_json(drop_id=True, na="null"))
    return [{"geometry": f["geometry"]} for f in fc.get("features", []) if f.get("geometry")]


def lade(land: str) -> dict:
    """Gewässer als GeoJSON-FeatureCollection; einmal vom BKG geladen, danach aus dem Cache."""
    from ..hilfen import ERGEBNISSE, USER_AGENT

    cache = ERGEBNISSE / "cache" / f"gewaesser_{land}.json"
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    import requests

    s = requests.Session()
    s.headers["User-Agent"] = USER_AGENT
    features: list[dict] = []
    for typ in _typnamen(s, BKG_WFS):
        log.info("Gewässer: lade %s", typ)
        features += _aufbereiten(_hole(s, BKG_WFS, typ, land))
    out = {"type": "FeatureCollection", "features": features}
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return out


# --- Nähe-Prüfung (ohne Geo-Bibliotheken) ----------------------------------------------


def _linien(geom: dict) -> list[list[list[float]]]:
    """LineString/MultiLineString → Liste von Linienzügen."""
    if not geom:
        return []
    if geom["type"] == "LineString":
        return [geom["coordinates"]]
    if geom["type"] == "MultiLineString":
        return list(geom["coordinates"])
    return []


def _punkte(geom: dict):
    """Alle Koordinaten einer Geometrie (Flächen wie Linien) – für die Bounding Box."""
    for poly in _ringe(geom):
        for ring in poly:
            yield from ring
    for linie in _linien(geom):
        yield from linie


def _bbox(geom: dict) -> tuple[float, float, float, float] | None:
    xs = [p[0] for p in _punkte(geom)]
    ys = [p[1] for p in _punkte(geom)]
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


def _abstand_segmente(lon: float, lat: float, segmente, k: float) -> float:
    """Kürzester Abstand (in Grad, lon mit cos(lat) gestreckt) zu einer Folge von Segmenten."""
    best = math.inf
    for (ax, ay), (bx, by) in segmente:
        ax, bx, px = ax * k, bx * k, lon * k
        dx, dy = bx - ax, by - ay
        t = ((px - ax) * dx + (lat - ay) * dy) / (dx * dx + dy * dy or 1)
        t = min(1.0, max(0.0, t))
        best = min(best, math.hypot(px - ax - t * dx, lat - ay - t * dy))
    return best


def _abstand_geom_m(lon: float, lat: float, geom: dict) -> float:
    """Abstand eines Punkts zu einer Gewässer-Geometrie in Metern; 0, wenn er in einer Fläche liegt."""
    if _ringe(geom) and punkt_in(lon, lat, geom):
        return 0.0
    k = math.cos(math.radians(lat))
    best = math.inf
    for poly in _ringe(geom):
        for ring in poly:
            best = min(best, _abstand_segmente(lon, lat, itertools.pairwise(ring), k))
    for linie in _linien(geom):
        best = min(best, _abstand_segmente(lon, lat, itertools.pairwise(linie), k))
    return best * 111_320


class Gewaesser:
    """Abstand eines Punkts zum nächsten Gewässer, in Metern – mit Gitter als Vorfilter."""

    ZELLE = 0.02  # Grad, etwa 1,5 km

    def __init__(self, gewaesser: dict | None):
        self.features: list[tuple[tuple[float, float, float, float], dict]] = []
        self.gitter: dict[tuple[int, int], list[int]] = defaultdict(list)
        for f in (gewaesser or {}).get("features", []):
            g = f.get("geometry")
            bb = _bbox(g) if g else None
            if bb is None:
                continue
            i = len(self.features)
            self.features.append((bb, g))
            w, s, o, n = bb
            for gx in range(int(w // self.ZELLE), int(o // self.ZELLE) + 1):
                for gy in range(int(s // self.ZELLE), int(n // self.ZELLE) + 1):
                    self.gitter[(gx, gy)].append(i)

    def abstand_m(self, lon, lat) -> float | None:
        """Meter zum nächsten Gewässer; None, wenn in den Nachbarzellen keines liegt."""
        if lon is None or lat is None:
            return None
        try:
            x, y = float(lon), float(lat)
        except (TypeError, ValueError):
            return None
        cx, cy = int(x // self.ZELLE), int(y // self.ZELLE)
        kandidaten: set[int] = set()
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                kandidaten.update(self.gitter.get((cx + dx, cy + dy), ()))
        if not kandidaten:
            return None
        return min(_abstand_geom_m(x, y, self.features[i][1]) for i in kandidaten)
