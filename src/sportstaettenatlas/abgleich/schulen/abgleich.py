"""Schulen und Sportstätten des Bestands: je Schule die Sportstätten im Umkreis von
`modell.PRUEFUNG["schule_m"]` Metern, dazu die Ausnahmen aus daten/abgleich/schulen.csv
(nach Schulnummer). Ohne Geo-Bibliotheken.

Status je Schule (STATUS):
- nah:       mindestens eine Sportstätte im Umkreis
- fehlt:     keine – auf der Karte hervorgehoben
- nutzt:     Ausnahme „nutzt Sportstätte“ (eine weiter entfernte, mit Abstand)
- ausnahme:  Ausnahme „keine eigene Sportstätte“
- ohne_lage: keine Lage gefunden (nur in der Liste)
Dazu `halle_nah`: ob unter den Sportstätten im Umkreis (bzw. der genutzten) eine Halle ist.
„Lage korrigiert“ ersetzt die Lage aus Nominatim, bevor gesucht wird.
"""

from __future__ import annotations

import math
from collections.abc import Callable

from ... import modell
from .quelle import SCHULARTEN

STATUS = {
    "nah": "Sportstätte im Umkreis",
    "fehlt": "keine Sportstätte im Umkreis",
    "nutzt": "nutzt eine weiter entfernte",
    "ausnahme": "keine eigene Sportstätte",
    "ohne_lage": "ohne Lage",
}
KEINE_EIGENE, NUTZT, LAGE = modell.BEFUNDE_SCHULEN
NAECHSTE_HOECHSTENS = 5  # so viele Sportstätten im Umkreis stehen bei einer Schule
SUCHE_M = 5000  # so weit wird die nächste Sportstätte gesucht (Hinweis bei „fehlt“)
_ZELLE = 0.01  # Rastergröße in Grad für die Suche


def ist_halle(st: dict) -> bool:
    """Sporthalle als Kategorie oder eine Anlage, deren Typ eine Halle ist."""
    if "halle" in str(st.get("kategorie") or "").lower():
        return True
    return any("halle" in str(a.get("typ") or "").lower() for a in st.get("anlagen") or [])


class Raster:
    """Sportstätten des Bestands nach Rasterzellen, für die Suche im Umkreis."""

    def __init__(self, bestand: list[dict]):
        self.punkte: dict[str, dict] = {}
        self.zellen: dict[tuple[int, int], list[dict]] = {}
        for st in bestand:
            lage = st.get("lage") or {}
            if lage.get("lat") is None or lage.get("lon") is None:
                continue
            p: dict = {
                "id": str(st.get("id")),
                "name": st.get("name") or st.get("kategorie") or "",
                "kategorie": st.get("kategorie") or "",
                "lat": float(lage["lat"]),
                "lon": float(lage["lon"]),
                "halle": ist_halle(st),
            }
            self.punkte[p["id"]] = p
            self.zellen.setdefault(self._zelle(p["lat"], p["lon"]), []).append(p)

    @staticmethod
    def _zelle(lat: float, lon: float) -> tuple[int, int]:
        return math.floor(lat / _ZELLE), math.floor(lon / _ZELLE)

    def umkreis(self, lat: float, lon: float, max_m: float) -> list[tuple[float, dict]]:
        """(Abstand, Sportstätte) im Umkreis, nach Abstand sortiert."""
        dlat = max_m / 111_000 / _ZELLE
        dlon = max_m / (111_000 * max(0.2, math.cos(math.radians(lat)))) / _ZELLE
        zi, zj = self._zelle(lat, lon)
        out = []
        for i in range(zi - math.ceil(dlat), zi + math.ceil(dlat) + 1):
            for j in range(zj - math.ceil(dlon), zj + math.ceil(dlon) + 1):
                for p in self.zellen.get((i, j), ()):
                    d = modell.abstand_m(lat, lon, p["lat"], p["lon"])
                    if d <= max_m:
                        out.append((d, p))
        return sorted(out, key=lambda x: x[0])


def _kurz(d: float, p: dict) -> dict:
    return {
        "id": p["id"],
        "name": p["name"],
        "kategorie": p["kategorie"],
        "m": round(d),
        "halle": p["halle"],
    }


def webdaten(
    schulen: list[dict],
    bestand: list[dict],
    befunde: list[dict],
    ars_von: Callable | None = None,
) -> tuple[dict[str, dict], list[str]]:
    """({Datei: Inhalt}, Warnungen): schulen.geojson und zusammenfassung.json."""
    raster = Raster(bestand)
    max_m = modell.PRUEFUNG["schule_m"]
    je_schule: dict[str, dict] = {}  # Schulnummer → letzter Befund
    warnungen = []
    nummern = {s["schulnummer"] for s in schulen}
    for z in befunde:
        if z["schulnummer"] not in nummern:
            warnungen.append(
                f"Ausnahme „{z['befund']}“ vom {z['datum']}: Schule {z['schulnummer']} steht nicht im Export"
            )
            continue
        if z["befund"] == NUTZT and z["sportstaette_id"] not in raster.punkte:
            warnungen.append(
                f"Ausnahme für Schule {z['schulnummer']}: Sportstätte {z['sportstaette_id']} fehlt im Bestand"
            )
            continue
        je_schule.setdefault(z["schulnummer"], {})
        if z["befund"] == LAGE:  # die Lage gilt neben einer anderen Ausnahme
            je_schule[z["schulnummer"]]["lage"] = z
        else:
            je_schule[z["schulnummer"]]["befund"] = z
    features = []
    status_liste = list(STATUS)
    je_gemeinde: dict[str, list[int]] = {}
    ohne = [0] * len(status_liste)
    for s in schulen:
        b = je_schule.get(s["schulnummer"], {})
        lat, lon = s.get("lat"), s.get("lon")
        if "lage" in b:
            lat, lon = b["lage"]["lat"], b["lage"]["lon"]
        props = {
            "schulnummer": s["schulnummer"],
            "name": s["name"],
            "schulart": s["schulart"],
            "schulart_text": SCHULARTEN.get(s["schulart"], s["schulart"]),
            "adresse": ", ".join(x for x in (s["strasse"], f"{s['plz']} {s['ort']}".strip()) if x),
            "url": s.get("url") or None,
            "lage_quelle": "von Hand korrigiert" if "lage" in b else s.get("lage_quelle"),
        }
        geometrie = None
        if lat is None or lon is None:
            status = "ohne_lage"
        else:
            geometrie = {"type": "Point", "coordinates": [round(lon, 6), round(lat, 6)]}
            umkreis = raster.umkreis(lat, lon, max_m)
            props["naechste"] = [_kurz(d, p) for d, p in umkreis[:NAECHSTE_HOECHSTENS]]
            props["anzahl_umkreis"] = len(umkreis)
            halle = any(p["halle"] for _, p in umkreis)
            if not umkreis and (weiter := raster.umkreis(lat, lon, SUCHE_M)):
                props["naechste_weiter"] = _kurz(*weiter[0])
            status = "nah" if umkreis else "fehlt"
            if befund := b.get("befund"):
                props["befund"], props["befund_datum"] = befund["befund"], befund["datum"]
                if befund["befund"] == KEINE_EIGENE:
                    status = "ausnahme"
                else:  # nutzt Sportstätte
                    p = raster.punkte[befund["sportstaette_id"]]
                    props["nutzt"] = _kurz(modell.abstand_m(lat, lon, p["lat"], p["lon"]), p)
                    status = "nutzt" if not umkreis else status
                    halle = halle or p["halle"]
            props["halle_nah"] = halle
            if ars_von and (ars := ars_von(lon, lat)):
                props["ars"] = ars
        props["status"] = status
        ars = props.get("ars")
        zaehler = je_gemeinde.setdefault(ars, [0] * len(status_liste)) if ars else ohne
        zaehler[status_liste.index(status)] += 1
        features.append(
            {
                "type": "Feature",
                "geometry": geometrie,
                "properties": {k: v for k, v in props.items() if v is not None},
            }
        )
    dateien = {
        "schulen.geojson": {"type": "FeatureCollection", "features": features},
        "zusammenfassung.json": {
            "status": list(STATUS.values()),
            "schluessel": status_liste,
            "je_gemeinde": je_gemeinde,
            "ohne_gemeinde": ohne,
            "umkreis_m": max_m,
        },
    }
    return dateien, warnungen
