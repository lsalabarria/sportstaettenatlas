"""Erreichbarkeit: wie weit es für die Einwohner bis zur nächsten Sportstätte einer Art ist.

Je bewohnter 100-m-Zelle des Zensus 2022 der Abstand (Luftlinie, EPSG:3035) vom Mittelpunkt
der Zelle zur nächsten Sportstätte der Art, mit den Einwohnern der Zelle gewichtet: Mittel,
Median und Anteil der Einwohner innerhalb von Schwellen (ARTEN), je Kreis, Verbandsgemeinde,
Gemeinde und für das Land.

Einwohner: Zensus 2022, Bevölkerungszahl im 100-m-Gitter (Stichtag 15.05.2022), Statistische
Ämter des Bundes und der Länder, dl-de/by-2-0. Befehl `einwohner-gitter` lädt das Gitter einmal,
behält die bewohnten Zellen im Land mit ihrer Gemeinde und legt sie unter
webseite/analysen/erreichbarkeit/ ab (im Git); `seite` rechnet bei jedem Lauf mit dem aktuellen
Bestand neu (auf_seite).

Gezählt werden die Sportstätten des ganzen Bestands, auch außerhalb des Landes (sonst wirken
die Grenzregionen schlechter versorgt); Anlagen, die stillgelegt, im Bau oder in Planung sind,
zählen nicht. So vollständig wie der Bestand: Fehlt eine Sportstätte, ist der Weg zu lang.
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import zipfile
from pathlib import Path

from ..hilfen import Kontext
from ..modell import GESCHLOSSEN

GITTER_URL = "https://www.destatis.de/static/DE/zensus/gitterdaten/Zensus2022_Bevoelkerungszahl.zip"
QUELLENVERMERK = (
    "Einwohner: Zensus 2022, Bevölkerungszahl im 100-m-Gitter (Stichtag 15.05.2022) © Statistische "
    "Ämter des Bundes und der Länder, dl-de/by-2-0 (abgerufen {abruf})"
)
TITEL = "Erreichbarkeit"
BEREICH, NAME = "analysen", "erreichbarkeit"
BEFEHL = "einwohner-gitter"  # erzeugt das gespeicherte Ergebnis
GESPEICHERT = "gitter.json"  # in webseite/analysen/erreichbarkeit/ (im Git), nicht auf der Seite
GESPEICHERT_TEXT = "Bewohnte 100-m-Zellen im Land mit Einwohnern und Gemeinde (Zensus 2022)"
DATEIEN = {
    "erreichbarkeit.json": "Je Kreis, Verbandsgemeinde und Gemeinde: Abstand der Einwohner zur "
    "nächsten Sportstätte je Art (Mittel, Median, Anteile innerhalb der Schwellen)"
}
CRS = "EPSG:3035"  # das Gitter des Zensus (LAEA Europa, Meter)
ZELLE_M = 100
EBENEN = {"kreis": 5, "vg": 9, "gemeinde": 12}  # Stellen des ARS (wie bestand.gebiete.STELLEN)

# Art → (Beschriftung, Anlagentypen – None: jede Sportstätte –, Schwellen in km)
ARTEN: dict[str, tuple[str, tuple[str, ...] | None, tuple[float, ...]]] = {
    "alle": ("Sportstätte (jede)", None, (1, 2, 5)),
    "sporthalle": (
        "Sporthalle",
        (
            "Sporthalle (Größe unbekannt)",
            "Sport-/Turnhalle",
            "Sport-/Turnhalle untermaßig",
            "Einfachsporthalle",
            "Zweifachsporthalle",
            "Dreifachsporthalle",
            "Großsporthalle",
            "Sporthalle Sondermaße",
        ),
        (1, 2, 5),
    ),
    "hallenbad": ("Hallenbad", ("Hallenbad", "Kombibad", "Cabriobad"), (5, 10, 20)),
    "grossspielfeld": ("Großspielfeld", ("Großspielfeld",), (1, 2, 5)),
    "rundlaufbahn": ("Rundlaufbahn (Leichtathletik)", ("Rundlaufbahn",), (2, 5, 10)),
}
# zählt nicht (Werte aus modell.BETRIEBSSTATUS; tests/test_erreichbarkeit.py prüft, dass es sie gibt)
NICHT_IN_BETRIEB = frozenset({*GESCHLOSSEN, "im Bau", "in Planung"})


# --- Gitter laden ---------------------------------------------------------------------------


def lies_gitter(zeilen):
    """CSV des 100-m-Gitters (Zeilen, z. B. eine offene Datei) → (x, y, Einwohner) je Zelle
    (Mittelpunkt in EPSG:3035). Spalten über den Namen (x_mp…, y_mp…, Einwohner); Zellen ohne
    Zahl (geheim gehalten) oder ohne Einwohner fallen weg."""
    zeilen = iter(zeilen)
    erste = next(zeilen, "")
    trenner = ";" if erste.count(";") >= erste.count(",") else ","
    kopf = [
        k.strip().lstrip("\ufeff").lower() for k in next(csv.reader([erste], delimiter=trenner), [])
    ]

    def spalte(anfang: str) -> int:
        for i, k in enumerate(kopf):
            if k.startswith(anfang):
                return i
        raise ValueError(f"Gitter: Spalte {anfang}… fehlt (Kopf: {kopf})")

    ix, iy, ie = spalte("x_mp"), spalte("y_mp"), spalte("einwohner")
    for z in csv.reader(zeilen, delimiter=trenner):
        try:
            ew = int(float(z[ie].replace(",", ".")))
            x, y = float(z[ix].replace(",", ".")), float(z[iy].replace(",", "."))
        except (ValueError, IndexError):
            continue
        if ew > 0:
            yield x, y, ew


def oeffne_gitter(roh: bytes) -> io.TextIOBase:
    """Die CSV mit dem 100-m-Gitter, aus dem ZIP des Zensus (oder `roh` ist schon die CSV)."""
    if roh[:2] != b"PK":
        return io.StringIO(roh.decode("utf-8-sig", "replace"))
    z = zipfile.ZipFile(io.BytesIO(roh))
    namen = [n for n in z.namelist() if n.lower().endswith(".csv") and "100m" in n.lower()]
    if not namen:
        raise ValueError(f"Gitter: keine CSV mit 100m im ZIP ({z.namelist()})")
    return io.TextIOWrapper(z.open(namen[0]), encoding="utf-8-sig", errors="replace", newline="")


def im_land(zellen, gemeinden: dict) -> dict:
    """Die Zellen, deren Mittelpunkt in einer Gemeinde liegt (gebiete["gemeinde"]), kompakt:
    {"gemeinden": [ARS], "x", "y": Zellnummer (Meter // ZELLE_M), "ew", "g": Index der Gemeinde}."""
    import numpy as np
    import shapely
    from pyproj import Transformer

    flaechen, ars = [], []
    for f in gemeinden.get("features", []):
        a, g = (f.get("properties") or {}).get("ars"), f.get("geometry")
        if a and g:
            flaechen.append(shapely.geometry.shape(g))
            ars.append(str(a))
    if not flaechen:
        raise ValueError("Gitter: keine Gemeinden")
    w, s, o, n = shapely.union_all(flaechen).bounds
    nach_gitter = Transformer.from_crs("EPSG:4326", CRS, always_xy=True)
    ecken_x, ecken_y = nach_gitter.transform([w, w, o, o, (w + o) / 2], [s, n, s, n, n])
    rand = 5000  # LAEA ist gegen Länge/Breite gedreht: großzügig vorfiltern
    xmin, xmax = min(ecken_x) - rand, max(ecken_x) + rand
    ymin, ymax = min(ecken_y) - rand, max(ecken_y) + rand
    roh = np.array([z for z in zellen if xmin <= z[0] <= xmax and ymin <= z[1] <= ymax], float)
    leer: dict[str, list] = {"gemeinden": [], "x": [], "y": [], "ew": [], "g": []}
    if not len(roh):
        return leer
    lon, lat = Transformer.from_crs(CRS, "EPSG:4326", always_xy=True).transform(
        roh[:, 0], roh[:, 1]
    )
    punkte = shapely.points(lon, lat)
    i_punkt, i_flaeche = shapely.STRtree(flaechen).query(punkte, predicate="within")
    _, erste = np.unique(i_punkt, return_index=True)  # je Zelle eine Gemeinde
    i_punkt, i_flaeche = i_punkt[erste], i_flaeche[erste]
    genutzt = sorted(set(i_flaeche.tolist()), key=lambda i: ars[i])
    neu = {alt: j for j, alt in enumerate(genutzt)}
    return {
        "gemeinden": [ars[i] for i in genutzt],
        "x": (roh[i_punkt, 0] // ZELLE_M).astype(int).tolist(),
        "y": (roh[i_punkt, 1] // ZELLE_M).astype(int).tolist(),
        "ew": roh[i_punkt, 2].astype(int).tolist(),
        "g": [neu[i] for i in i_flaeche.tolist()],
    }


def lade_gitter(gemeinden: dict, datei: Path | None = None) -> dict:
    """Gitter vom Zensus (oder aus `datei`, dem ZIP bzw. der CSV) → im_land, mit Abrufdatum."""
    if datei is not None:
        roh = Path(datei).read_bytes()
    else:
        import requests

        from ..hilfen import USER_AGENT

        r = requests.get(GITTER_URL, headers={"User-Agent": USER_AGENT}, timeout=300)
        r.raise_for_status()
        roh = r.content
    with oeffne_gitter(roh) as datei_text:
        out = im_land(lies_gitter(datei_text), gemeinden)
    return {"abruf": dt.datetime.now().astimezone().date().isoformat(), **out}


def speichere(gitter: dict) -> Path:
    """Das Gitter nach webseite/analysen/erreichbarkeit/ (GESPEICHERT, im Git)."""
    from ..bestand.ergebnisse import speichere_ergebnis

    vermerk = QUELLENVERMERK.format(abruf=gitter.get("abruf") or "")
    inhalt, text = {GESPEICHERT: gitter}, {GESPEICHERT: GESPEICHERT_TEXT}
    return speichere_ergebnis(BEREICH, NAME, TITEL, inhalt, text, vermerk)


# --- Rechnen --------------------------------------------------------------------------------


def _in_betrieb(o: dict) -> bool:
    return o.get("betriebsstatus") not in NICHT_IN_BETRIEB


def lagen(bestand: list[dict], typen: tuple[str, ...] | None) -> list[tuple[float, float]]:
    """(lon, lat) der Sportstätten in Betrieb, die (bei `typen`) eine solche Anlage in Betrieb
    haben."""
    out = []
    for st in bestand:
        lage = st.get("lage") or {}
        if lage.get("lon") is None or lage.get("lat") is None or not _in_betrieb(st):
            continue
        if typen is not None and not any(
            a.get("typ") in typen and _in_betrieb(a) for a in st.get("anlagen") or []
        ):
            continue
        out.append((float(lage["lon"]), float(lage["lat"])))
    return out


def _abstaende(x, y, punkte: list[tuple[float, float]]):
    """Abstand jeder Zelle (Mittelpunkt x, y in EPSG:3035) zum nächsten Punkt (lon, lat)."""
    import numpy as np
    import shapely
    from pyproj import Transformer

    px, py = Transformer.from_crs("EPSG:4326", CRS, always_xy=True).transform(
        [p[0] for p in punkte], [p[1] for p in punkte]
    )
    baum = shapely.STRtree(shapely.points(px, py))
    idx, d = baum.query_nearest(shapely.points(x, y), return_distance=True, all_matches=False)
    out = np.empty(len(x))
    out[idx[0]] = d
    return out


def _werte(region, ew, d, schwellen, n: int) -> list:
    """Je Region [Mittel m, Median m, Anteil % je Schwelle] (gewichtet mit den Einwohnern)."""
    import numpy as np

    summe = np.bincount(region, ew, n)
    mittel = np.bincount(region, ew * d, n) / np.where(summe > 0, summe, 1)
    anteile = [
        np.bincount(region, ew * (d <= s * 1000), n) / np.where(summe > 0, summe, 1)
        for s in schwellen
    ]
    ordnung = np.lexsort((d, region))
    r, w, ds = region[ordnung], ew[ordnung], d[ordnung]
    kum = np.cumsum(w)
    anfang = np.searchsorted(r, np.arange(n), "left")
    ende = np.searchsorted(r, np.arange(n), "right")
    out: list[list[float] | None] = []
    for i in range(n):
        if summe[i] <= 0:
            out.append(None)
            continue
        vorher = kum[anfang[i] - 1] if anfang[i] else 0
        k = anfang[i] + int(np.searchsorted(kum[anfang[i] : ende[i]], vorher + summe[i] / 2))
        out.append(
            [
                int(round(mittel[i], -1)),
                int(round(ds[min(k, ende[i] - 1)], -1)),
                *(round(float(a[i]) * 100, 1) for a in anteile),
            ]
        )
    return out


def kennzahlen(bestand: list[dict], gitter: dict) -> dict:
    """Je Ebene (Kreis, Verbandsgemeinde, Gemeinde) und für das Land: Einwohner und je Art
    [Mittel m, Median m, Anteil % innerhalb jeder Schwelle] – None, wenn es keine solche
    Sportstätte gibt."""
    import numpy as np

    x = np.asarray(gitter["x"], float) * ZELLE_M + ZELLE_M / 2
    y = np.asarray(gitter["y"], float) * ZELLE_M + ZELLE_M / 2
    ew = np.asarray(gitter["ew"], float)
    g = np.asarray(gitter["g"], int)
    gemeinden = gitter["gemeinden"]
    abstaende = {}
    anzahl = {}
    for art, (_, typen, _) in ARTEN.items():
        punkte = lagen(bestand, typen)
        anzahl[art] = len(punkte)
        abstaende[art] = _abstaende(x, y, punkte) if punkte and len(x) else None

    def ebene(stellen: int | None) -> list[dict]:
        schluessel = sorted({a[:stellen] for a in gemeinden}) if stellen else [""]
        nr = {s: i for i, s in enumerate(schluessel)}
        region = (
            np.asarray([nr[a[:stellen]] for a in gemeinden], int)[g]
            if stellen
            else np.zeros(len(g), int)
        )
        summe = np.bincount(region, ew, len(schluessel))
        je_art = {
            art: (_werte(region, ew, d, ARTEN[art][2], len(schluessel)) if d is not None else None)
            for art, d in abstaende.items()
        }
        return [
            {
                "s": s,
                "ew": int(summe[i]),
                "w": {art: (w[i] if w is not None else None) for art, w in je_art.items()},
            }
            for i, s in enumerate(schluessel)
        ]

    return {
        "arten": [[k, titel, list(schwellen)] for k, (titel, _, schwellen) in ARTEN.items()],
        "anzahl": anzahl,
        "abruf": gitter.get("abruf"),
        "land": ebene(None)[0],
        **{e: ebene(stellen) for e, stellen in EBENEN.items()},
    }


def auf_seite(k: Kontext, inhalte: dict) -> tuple[dict, dict]:
    """Die Abstände mit dem aktuellen Bestand (erreichbarkeit.json)."""
    return {"erreichbarkeit.json": kennzahlen(k.bestand, inhalte[GESPEICHERT])}, DATEIEN
