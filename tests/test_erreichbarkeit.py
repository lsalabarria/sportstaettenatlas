"""Erreichbarkeit – synthetische Gitter und Sportstätten, ohne Netz."""

import io
import zipfile

import pytest

from sportstaettenatlas.analysen import erreichbarkeit as er

pyproj = pytest.importorskip("pyproj")
pytest.importorskip("shapely")

NACH_LAEA = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:3035", always_xy=True)
NACH_GRAD = pyproj.Transformer.from_crs("EPSG:3035", "EPSG:4326", always_xy=True)


def _rechteck(ars, w, s, o, n):
    ring = [[w, s], [o, s], [o, n], [w, n], [w, s]]
    return {
        "type": "Feature",
        "properties": {"ars": ars},
        "geometry": {"type": "Polygon", "coordinates": [ring]},
    }


# Zwei Gemeinden in zwei Kreisen, nebeneinander
GEMEINDEN = {
    "type": "FeatureCollection",
    "features": [
        _rechteck("071375001001", 7.5, 50.1, 7.7, 50.5),
        _rechteck("071385002002", 7.7, 50.1, 7.9, 50.5),
    ],
}


def _mitte(lon, lat):
    """Mittelpunkt der 100-m-Zelle, in der (lon, lat) liegt (EPSG:3035)."""
    x, y = NACH_LAEA.transform(lon, lat)
    return x // 100 * 100 + 50, y // 100 * 100 + 50


def _lage(x, y):
    lon, lat = NACH_GRAD.transform(x, y)
    return {"lon": lon, "lat": lat}


def test_lies_gitter():
    text = (
        "﻿GITTER_ID_100m;x_mp_100m;y_mp_100m;Einwohner\n"
        "CRS3035RES100mN1;4100050;3000050;12\n"
        "CRS3035RES100mN2;4100150;3000050;–\n"  # geheim gehalten
        "CRS3035RES100mN3;4100250;3000050;0\n"
        "kaputt\n"
    )
    assert list(er.lies_gitter(io.StringIO(text))) == [(4100050.0, 3000050.0, 12)]
    komma = "x_mp_100m,y_mp_100m,Einwohner\n1,2,3\n"
    assert list(er.lies_gitter(komma.splitlines())) == [(1.0, 2.0, 3)]
    with pytest.raises(ValueError, match="einwohner"):
        list(er.lies_gitter(["x_mp;y_mp;Anzahl", "1;2;3"]))


def _gitter():
    """Je Gemeinde eine bewohnte Zelle (100 bzw. 300 Einwohner), eine Zelle außerhalb."""
    a, b, aussen = _mitte(7.6, 50.3), _mitte(7.8, 50.3), _mitte(8.5, 50.3)
    zeilen = ["GITTER_ID_100m;x_mp_100m;y_mp_100m;Einwohner"]
    zeilen += [f"id;{x:.0f};{y:.0f};{e}" for (x, y), e in ((a, 100), (b, 300), (aussen, 50))]
    return "\n".join(zeilen) + "\n", a, b


def test_gitter_im_land_und_aus_zip(tmp_path):
    text, a, b = _gitter()
    datei = tmp_path / "Zensus2022_Bevoelkerungszahl.zip"
    with zipfile.ZipFile(datei, "w") as z:
        z.writestr("Zensus2022_Bevoelkerungszahl_1km-Gitter.csv", "x_mp_1km;y_mp_1km;Einwohner\n")
        z.writestr("Zensus2022_Bevoelkerungszahl_100m-Gitter.csv", text)
    g = er.lade_gitter(GEMEINDEN, datei)
    assert g["gemeinden"] == ["071375001001", "071385002002"]
    zellen = sorted(zip(g["x"], g["y"], g["ew"], g["g"], strict=True))
    assert zellen == sorted(
        [(int(a[0] // 100), int(a[1] // 100), 100, 0), (int(b[0] // 100), int(b[1] // 100), 300, 1)]
    )


def test_kennzahlen():
    text, a, b = _gitter()
    g = er.im_land(er.lies_gitter(io.StringIO(text)), GEMEINDEN)
    halle_a = {"lage": _lage(a[0] + 1000, a[1]), "anlagen": [{"typ": "Einfachsporthalle"}]}
    halle_b = {"lage": _lage(b[0], b[1] + 1990), "anlagen": [{"typ": "Dreifachsporthalle"}]}
    platz = {"lage": _lage(b[0] + 500, b[1]), "anlagen": [{"typ": "Großspielfeld"}]}
    zu = {"lage": _lage(a[0] + 100, a[1]), "betriebsstatus": "stillgelegt/geschlossen"}
    bad_im_bau = {
        "lage": _lage(a[0], a[1]),
        "anlagen": [{"typ": "Hallenbad", "betriebsstatus": "im Bau"}],
    }
    k = er.kennzahlen([halle_a, halle_b, platz, zu, bad_im_bau, {"lage": {}}], g)
    assert k["anzahl"] == {
        "alle": 4,  # ohne die stillgelegte und die ohne Lage; das Bad im Bau zählt als Sportstätte
        "sporthalle": 2,
        "hallenbad": 0,
        "grossspielfeld": 1,
        "rundlaufbahn": 0,
    }
    assert [x[0] for x in k["arten"]] == list(er.ARTEN)
    kreise = {z["s"]: z for z in k["kreis"]}
    assert set(kreise) == {"07137", "07138"} and [z["s"] for z in k["gemeinde"]] == g["gemeinden"]
    # Gemeinde A: Halle 1 km entfernt; Gemeinde B: Halle 1,99 km, Platz 500 m
    assert kreise["07137"]["ew"] == 100 and kreise["07137"]["w"]["sporthalle"][:2] == [1000, 1000]
    assert kreise["07138"]["w"]["sporthalle"] == [1990, 1990, 0.0, 100.0, 100.0]
    assert kreise["07138"]["w"]["alle"][:2] == [500, 500]
    assert kreise["07137"]["w"]["alle"][:2] == [0, 0]  # das Bad im Bau steht in der Zelle
    assert kreise["07137"]["w"]["hallenbad"] is None
    # Land: gewichtet mit den Einwohnern – Mittel (100·1000 + 300·1990) / 400, Median 1990
    land = k["land"]
    assert land["ew"] == 400 and land["w"]["sporthalle"] == [1740, 1990, 25.0, 100.0, 100.0]
    assert k["vg"][0]["s"] == "071375001"


def test_typen_und_status_gibt_es_im_modell():
    """Die Auswertung wählt Typen und Betriebsstatus aus; umbenannt im Modell, fiele das sonst
    nicht auf."""
    from sportstaettenatlas import modell

    for _, typen, _ in er.ARTEN.values():
        for t in typen or ():
            assert t in modell.ANLAGENGRUPPE_VON, t
    assert er.NICHT_IN_BETRIEB <= set(modell.BETRIEBSSTATUS)
