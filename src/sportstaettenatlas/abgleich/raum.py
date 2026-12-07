"""Gemeinsames für die Quellen des Datenabgleichs, ohne Geo-Bibliotheken: Suche im Umkreis
(Raster) und Zählen je Gemeinde (für zusammenfassung.json der Webseite)."""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable

from .. import modell

_ZELLE = 0.01  # Rastergröße in Grad (etwa 1,1 km × 0,7 km)


class Raster:
    """Einträge mit `lat`/`lon` nach Rasterzellen, für die Suche im Umkreis (Meter).
    Einträge ohne Lage fallen weg."""

    def __init__(self, eintraege: Iterable[dict]):
        self.zellen: dict[tuple[int, int], list[dict]] = {}
        for e in eintraege:
            if e.get("lat") is None or e.get("lon") is None:
                continue
            self.zellen.setdefault(self._zelle(e["lat"], e["lon"]), []).append(e)

    @staticmethod
    def _zelle(lat: float, lon: float) -> tuple[int, int]:
        return math.floor(lat / _ZELLE), math.floor(lon / _ZELLE)

    def umkreis(self, lat: float, lon: float, max_m: float) -> list[tuple[float, dict]]:
        """(Abstand, Eintrag) im Umkreis, nach Abstand sortiert."""
        dlat = math.ceil(max_m / 111_000 / _ZELLE)
        dlon = math.ceil(max_m / (111_000 * max(0.2, math.cos(math.radians(lat)))) / _ZELLE)
        zi, zj = self._zelle(lat, lon)
        out = []
        for i in range(zi - dlat, zi + dlat + 1):
            for j in range(zj - dlon, zj + dlon + 1):
                for e in self.zellen.get((i, j), ()):
                    d = modell.abstand_m(lat, lon, e["lat"], e["lon"])
                    if d <= max_m:
                        out.append((d, e))
        return sorted(out, key=lambda x: x[0])

    def naechste(self, lat: float, lon: float, max_m: float) -> tuple[float, dict] | None:
        """Nächster Eintrag im Umkreis (Abstand, Eintrag) oder None."""
        treffer = self.umkreis(lat, lon, max_m)
        return treffer[0] if treffer else None


def je_gemeinde(
    eintraege: Iterable[tuple[str | None, str]], status: list[str]
) -> tuple[dict[str, list[int]], list[int]]:
    """(ARS der Gemeinde oder None, Status) → ({ARS: Anzahl je Status}, Anzahl ohne Gemeinde);
    die Reihenfolge der Zahlen ist die von `status`, unbekannte Status zählen nicht."""
    je: dict[str, list[int]] = {}
    ohne = [0] * len(status)
    for ars, s in eintraege:
        if s not in status:
            continue
        zaehler = je.setdefault(ars, [0] * len(status)) if ars else ohne
        zaehler[status.index(s)] += 1
    return je, ohne


def ars_oder_none(ars_von: Callable | None, lon, lat) -> str | None:
    return ars_von(lon, lat) if ars_von and lon is not None and lat is not None else None
