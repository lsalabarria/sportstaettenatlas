"""Versorgung je Kreis – synthetische Daten, ohne Netz."""

from sportstaettenatlas.analysen import versorgung

EW = {
    "abruf": "2026-01-15",
    "kreise": {
        "07137": {"name": "Kreis Berg", "bez": "Landkreis", "ewz": 20000, "kfl": 800.0},
        "07111": {"name": "Talstadt", "bez": "Kreisfreie Stadt", "ewz": 0, "kfl": 100.0},
    },
}


def _st(lon, lat, *typen):
    return {"lage": {"lon": lon, "lat": lat}, "anlagen": [{"typ": t} for t in typen]}


def _ars(lon, lat):
    return "071370001001" if lon < 8 else ("071110000000" if lon < 9 else None)


def test_kennzahlen():
    bestand = [
        _st(7.5, 50.0, "Großspielfeld", "Einfeldhalle"),
        _st(7.6, 50.0, "Großspielfeld"),
        _st(8.5, 50.0),  # Talstadt ohne Einwohner
        _st(9.5, 50.0, "Tennisplatz"),  # außerhalb
        {"lage": {}},  # ohne Lage
    ]
    k = versorgung.kennzahlen(bestand, _ars, EW)
    berg = next(z for z in k["kreise"] if z["s"] == "07137")
    assert (berg["einwohner"], berg["sportstaetten"], berg["sportanlagen"]) == (20000, 2, 3)
    assert berg["gruppen"] == {"spielfeld": 2, "halle": 1}
    assert berg["je"] == {"sportstaetten": 1.0, "sportanlagen": 1.5, "spielfeld": 1.0, "halle": 0.5}
    tal = next(z for z in k["kreise"] if z["s"] == "07111")
    assert tal["sportstaetten"] == 1 and tal["je"]["sportstaetten"] is None
    assert k["ohne_kreis"] == 2
    assert k["land"]["einwohner"] == 20000 and k["land"]["je"]["sportstaetten"] == 1.5
    assert ["halle", "Hallen und Räume"] in k["gruppen"]


def test_einwohner_laden(tmp_path, monkeypatch):
    """Ebene vg250_krs aus den Capabilities, nur Landflächen (GF 4), nur das eigene Land, je
    Kreis der größte Wert; danach aus dem Zwischenspeicher."""
    gpd = __import__("pytest").importorskip("geopandas")
    import json

    import requests
    from shapely.geometry import Point

    from sportstaettenatlas.bestand import gebiete as gb

    class Sitzung:
        def __init__(self):
            self.headers = {}

        def get(self, url, params, timeout):
            assert params["REQUEST"] == "GetCapabilities"
            r = requests.Response()
            r.status_code = 200
            r._content = (
                b"<wfs:Name>vg250-ew:vg250_lan</wfs:Name><wfs:Name>vg250-ew:vg250_krs</wfs:Name>"
            )
            return r

    zeilen = [  # ars, gen, gf, ewz
        ("071370000000", "Kreis Berg", 4, 20000),
        ("071370000000", "Kreis Berg", 2, 0),  # Gewässer: weg
        ("081110000000", "Anderes Land", 4, 99),
    ]
    gdf = gpd.GeoDataFrame(
        {
            "ars": [z[0] for z in zeilen],
            "gen": [z[1] for z in zeilen],
            "bez": "Landkreis",
            "gf": [z[2] for z in zeilen],
            "ewz": [z[3] for z in zeilen],
            "kfl": 800.0,
        },
        geometry=[Point(0, 0)] * len(zeilen),
    )
    typen = []
    monkeypatch.setattr(requests, "Session", Sitzung)
    monkeypatch.setattr(gb, "_hole_ebene", lambda s, url, typ, land: typen.append(typ) or gdf)
    cache = tmp_path / "ew.json"
    monkeypatch.setattr(versorgung, "_cache", lambda land: cache)
    ew = versorgung.lade_einwohner("RP")
    assert typen == ["vg250-ew:vg250_krs"]
    assert ew["kreise"] == {
        "07137": {"name": "Kreis Berg", "bez": "Landkreis", "ewz": 20000, "kfl": 800.0}
    }
    assert json.loads(cache.read_text("utf-8")) == ew
    monkeypatch.setattr(gb, "_hole_ebene", lambda *a: 1 / 0)  # nicht mehr gefragt
    assert versorgung.lade_einwohner("RP") == ew
