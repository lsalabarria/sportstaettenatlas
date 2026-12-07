"""Versorgung je Kreis: Sportstätten und Sportanlagen des Bestands je 10 000 Einwohner.

Nur Ist-Werte, keine Richtwerte. Einwohner und Katasterfläche aus den Verwaltungsgebieten
1:250 000 mit Einwohnerzahlen (VG250-EW, Stand 31.12.) des BKG über den offenen WFS
https://sgx.geodatenzentrum.de/wfs_vg250-ew – Lizenz dl-de/by-2-0; Einwohnerzahlen © Statistische
Ämter des Bundes und der Länder. Befehl `einwohner` lädt sie einmal nach
results/cache/einwohner_<land>.json; `seite` legt sie in webseite/analysen/versorgung/ ab (im
Git, für die GitHub Action) und zählt bei jedem Lauf neu (auf_seite).

Die Zahlen sind so vollständig wie der Bestand: Fehlt dort eine Sportstätte, fehlt sie auch hier.
Nur das Laden braucht geopandas; das Zählen ist ohne Geo-Bibliotheken testbar.
"""

from __future__ import annotations

import datetime as dt
import json
import re
from collections import Counter
from collections.abc import Callable
from pathlib import Path

from .. import modell
from ..hilfen import Kontext

EW_WFS = "https://sgx.geodatenzentrum.de/wfs_vg250-ew"
QUELLENVERMERK = (
    "Einwohner: © BKG ({jahr}) dl-de/by-2-0 (VG250-EW, Stand 31.12.); Einwohnerzahlen © Statistische "
    "Ämter des Bundes und der Länder"
)
TITEL = "Versorgung je Kreis"
BEREICH, NAME = "analysen", "versorgung"
GESPEICHERT = "einwohner.json"  # in webseite/analysen/versorgung/ (im Git), nicht auf der Seite
GESPEICHERT_TEXT = "Einwohner je Kreis (BKG, VG250-EW)"
DATEIEN = {"kreise.json": "Je Kreis: Einwohner, Sportstätten, Sportanlagen nach Gruppen"}
JE = 10_000  # Kennzahlen je so viele Einwohner


def _cache(land: str) -> Path:
    from ..hilfen import ERGEBNISSE

    return ERGEBNISSE / "cache" / f"einwohner_{land}.json"


def lade_einwohner(land: str, neu: bool = False) -> dict:
    """{"abruf": Datum, "kreise": {ARS (5 Stellen): {name, bez, ewz, kfl}}} – einmal vom BKG,
    danach aus dem Zwischenspeicher."""
    cache = _cache(land)
    if cache.exists() and not neu:
        return json.loads(cache.read_text("utf-8"))
    import requests

    from ..bestand import gebiete as gb
    from ..hilfen import LAENDER, USER_AGENT

    s = requests.Session()
    s.headers["User-Agent"] = USER_AGENT
    r = s.get(
        EW_WFS,
        params={"SERVICE": "WFS", "REQUEST": "GetCapabilities", "VERSION": "2.0.0"},
        timeout=60,
    )
    r.raise_for_status()
    namen = re.findall(r"<(?:wfs:)?Name>\s*([^<\s]+)\s*</(?:wfs:)?Name>", r.text)
    typ = next((n for n in namen if re.search(r"(^|:)vg250_krs$", n)), None)
    if typ is None:
        raise RuntimeError(f"{EW_WFS}: Ebene vg250_krs nicht in den Capabilities")
    gdf = gb._hole_ebene(s, EW_WFS, typ, land)
    gdf = gdf.rename(columns={c: c.upper() for c in gdf.columns if c != gdf.geometry.name})
    if "GF" in gdf and (gdf["GF"].astype(int) == 4).any():
        gdf = gdf[gdf["GF"].astype(int) == 4]  # Landflächen (sonst Gewässer doppelt)
    kreise: dict[str, dict] = {}
    for _, z in gdf.iterrows():
        ars = str(z["ARS"])
        if not ars.startswith(LAENDER[land].schluessel):
            continue
        k = kreise.setdefault(
            ars[:5], {"name": z.get("GEN"), "bez": z.get("BEZ"), "ewz": 0, "kfl": 0.0}
        )
        k["ewz"] = max(k["ewz"], int(z.get("EWZ") or 0))
        k["kfl"] = max(k["kfl"], float(z.get("KFL") or 0))
    out = {"abruf": dt.datetime.now().astimezone().date().isoformat(), "kreise": kreise}
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(out, ensure_ascii=False, indent=1), "utf-8")
    return out


def kennzahlen(bestand: list[dict], ars_von: Callable, einwohner: dict) -> dict:
    """Je Kreis: Einwohner, Sportstätten, Sportanlagen (gesamt und je Gruppe), dazu je
    10 000 Einwohner; Sportstätten außerhalb der Kreise zählen unter „ohne_kreis“."""
    kreise = einwohner["kreise"]
    staetten: Counter = Counter()
    anlagen: Counter = Counter()
    gruppen: dict[str, Counter] = {k: Counter() for k in kreise}
    ohne = 0
    for st in bestand:
        lage = st.get("lage") or {}
        ars = ars_von(lage.get("lon"), lage.get("lat")) if lage.get("lat") is not None else None
        k = str(ars)[:5] if ars else ""
        if k not in kreise:
            ohne += 1
            continue
        staetten[k] += 1
        for a in st.get("anlagen") or []:
            anlagen[k] += 1
            gruppen[k][modell.anlagen.gruppe(a.get("typ") or "")] += 1
    reihe = list(modell.anlagen.GRUPPEN)

    def je(n: int, ewz: int) -> float | None:
        return round(n / ewz * JE, 2) if ewz else None

    zeilen = []
    for k, w in sorted(kreise.items()):
        ewz = int(w.get("ewz") or 0)
        g = {x: gruppen[k][x] for x in reihe if gruppen[k][x]}
        zeilen.append(
            {
                "s": k,
                "name": w.get("name"),
                "bez": w.get("bez"),
                "einwohner": ewz,
                "flaeche_km2": round(float(w.get("kfl") or 0), 1) or None,
                "sportstaetten": staetten[k],
                "sportanlagen": anlagen[k],
                "gruppen": g,
                "je": {
                    "sportstaetten": je(staetten[k], ewz),
                    "sportanlagen": je(anlagen[k], ewz),
                    **{x: je(n, ewz) for x, n in g.items()},
                },
            }
        )
    summe_ew = sum(z["einwohner"] for z in zeilen)
    return {
        "je_einwohner": JE,
        "einwohner_abruf": einwohner.get("abruf"),
        "gruppen": [[x, modell.anlagen.GRUPPEN[x][0]] for x in reihe],
        "kreise": zeilen,
        "land": {
            "einwohner": summe_ew,
            "sportstaetten": sum(staetten.values()),
            "sportanlagen": sum(anlagen.values()),
            "je": {
                "sportstaetten": je(sum(staetten.values()), summe_ew),
                "sportanlagen": je(sum(anlagen.values()), summe_ew),
            },
        },
        "ohne_kreis": ohne,
    }


def fuer_webseite(k: Kontext):
    """(Titel, {Datei: Inhalt}, {Datei: Beschreibung}, Quellenvermerk): die Einwohner aus dem
    Zwischenspeicher (GESPEICHERT) – None ohne Zwischenspeicher (z. B. in CI)."""
    cache = _cache(k.land)
    if not cache.exists():
        if k.vorher(GESPEICHERT) is None:
            print(
                "Hinweis: keine Einwohner – für die Versorgung je Kreis: "
                "uv run sportstaettenatlas einwohner"
            )
        return None
    ew = json.loads(cache.read_text("utf-8"))
    jahr = (ew.get("abruf") or dt.datetime.now().astimezone().date().isoformat())[:4]
    return (
        TITEL,
        {GESPEICHERT: ew},
        {GESPEICHERT: GESPEICHERT_TEXT},
        QUELLENVERMERK.format(jahr=jahr),
    )


def auf_seite(k: Kontext, inhalte: dict) -> tuple[dict, dict]:
    """Die Kennzahlen je Kreis mit dem aktuellen Bestand (kreise.json)."""
    if GESPEICHERT not in inhalte:  # Ergebnis von vor dieser Aufteilung: so lassen
        print(
            f"Hinweis: Versorgung ohne {GESPEICHERT} – einmal `sportstaettenatlas seite` mit "
            "dem Zwischenspeicher der Einwohner ausführen und das Ergebnis ins Git bringen."
        )
        return inhalte, DATEIEN
    return {"kreise.json": kennzahlen(k.bestand, k.ars_von, inhalte[GESPEICHERT])}, DATEIEN
