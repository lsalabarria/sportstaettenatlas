"""Schulen und Sportstätten des Bestands: je Schule die Sportstätten im Umkreis von
`modell.PRUEFUNG["schule_m"]` Metern, dazu die Ausnahmen aus daten/abgleich/schulen.csv
(nach Schulnummer). Ohne Geo-Bibliotheken.

Status je Schule (STATUS):
- nah:         mindestens eine Sporthalle im Umkreis
- ohne_halle:  Sportstätten im Umkreis, aber keine mit Sporthalle
- fehlt:       gar keine Sportstätte im Umkreis
- nutzt:       Ausnahme „nutzt Sportstätte“ (eine weiter entfernte, mit Abstand); hat die Schule
               andere Sportstätten im Umkreis, nur wenn die genutzte eine Sporthalle hat
- ausnahme:    Ausnahme „keine eigene Sportstätte“
- ohne_lage:   keine Lage gefunden (nur in der Liste)
Dazu `naechste_halle`: die nächste Sportstätte mit Sporthalle, auch außerhalb des Umkreises.
„Lage korrigiert“ ersetzt die Lage aus Nominatim, bevor gesucht wird.
"""

from __future__ import annotations

from collections.abc import Callable

from ... import modell
from ..raum import Raster, je_gemeinde
from .quelle import SCHULARTEN

STATUS = {
    "nah": "Sporthalle im Umkreis",
    "ohne_halle": "Sportstätte ohne Halle im Umkreis",
    "fehlt": "keine Sportstätte im Umkreis",
    "nutzt": "nutzt eine weiter entfernte (Ausnahme)",
    "ausnahme": "keine eigene Sportstätte (Ausnahme)",
    "ohne_lage": "ohne Lage",
}
KEINE_EIGENE, NUTZT, LAGE = modell.QUELLEN["schulen"]["befunde"]
NAECHSTE_HOECHSTENS = 5  # so viele Sportstätten im Umkreis stehen bei einer Schule
SUCHE_M = 5000  # so weit werden die nächste Sportstätte und die nächste Sporthalle gesucht
# Anlagentypen, die für den Schulsport als Sporthalle zählen (nicht: Reit-, Tennis-, Eishalle …)
HALLEN = frozenset(
    t for t in modell.ANLAGENGRUPPEN["halle"][1] if "halle" in t.lower() and t != "Squashhalle"
)


def ist_halle(st: dict) -> bool:
    """Sporthalle als Kategorie oder mindestens eine Anlage aus HALLEN."""
    if st.get("kategorie") == "Sporthalle":
        return True
    return any(a.get("typ") in HALLEN for a in st.get("anlagen") or [])


def staetten_raster(bestand: list[dict]) -> tuple[Raster, dict[str, dict]]:
    """Raster der Sportstätten des Bestands und dieselben nach ID."""
    punkte: dict[str, dict] = {}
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
        punkte[p["id"]] = p
    return Raster(punkte.values()), punkte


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
    raster, staetten = staetten_raster(bestand)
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
        if z["befund"] == NUTZT and z["sportstaette_id"] not in staetten:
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
    gezaehlt: list[tuple[str | None, str]] = []  # (ARS, Status) je Schule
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
            weiter = raster.umkreis(lat, lon, SUCHE_M)
            if not umkreis and weiter:
                props["naechste_weiter"] = _kurz(*weiter[0])
            if naechste_halle := next((x for x in weiter if x[1]["halle"]), None):
                props["naechste_halle"] = _kurz(*naechste_halle)
            status = "nah" if halle else "ohne_halle" if umkreis else "fehlt"
            if befund := b.get("befund"):
                props["befund"], props["befund_datum"] = befund["befund"], befund["datum"]
                if befund["befund"] == KEINE_EIGENE:
                    status = "ausnahme"
                else:  # nutzt Sportstätte
                    p = staetten[befund["sportstaette_id"]]
                    props["nutzt"] = _kurz(modell.abstand_m(lat, lon, p["lat"], p["lon"]), p)
                    if status == "fehlt" or (status == "ohne_halle" and p["halle"]):
                        status = "nutzt"
            if ars_von and (ars := ars_von(lon, lat)):
                props["ars"] = ars
        props["status"] = status
        ars = props.get("ars")
        gezaehlt.append((ars, status))
        features.append(
            {
                "type": "Feature",
                "geometry": geometrie,
                "properties": {k: v for k, v in props.items() if v is not None},
            }
        )
    je, ohne = je_gemeinde(gezaehlt, list(STATUS))
    dateien = {
        "schulen.geojson": {"type": "FeatureCollection", "features": features},
        "zusammenfassung.json": {
            "status": list(STATUS.values()),
            "schluessel": list(STATUS),
            "je_gemeinde": je,
            "ohne_gemeinde": ohne,
            "umkreis_m": max_m,
        },
    }
    return dateien, warnungen
