"""Versorgung je Kreis – synthetische Daten, ohne Netz."""

import json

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


def _kontext(bestand, vorher=None):
    from sportstaettenatlas.hilfen import Kontext

    return Kontext(bestand, _ars, "RP", lambda datei: vorher if datei == "kreise.json" else None)


def test_einwohner_aus_dem_letzten_ergebnis(tmp_path, monkeypatch):
    monkeypatch.setattr(versorgung, "_cache", lambda land: tmp_path / "fehlt.json")
    assert versorgung.fuer_webseite(_kontext([])) is None
    vorher = versorgung.kennzahlen([], _ars, EW)
    titel, dateien, texte, vermerk = versorgung.fuer_webseite(_kontext([_st(7.5, 50.0)], vorher))
    assert titel == "Versorgung je Kreis" and "kreise.json" in texte
    assert dateien["kreise.json"]["land"]["sportstaetten"] == 1
    assert dateien["kreise.json"]["einwohner_abruf"] == "2026-01-15"
    assert "VG250-EW" in vermerk and "2026" in vermerk
    # mit Zwischenspeicher: der gilt
    cache = tmp_path / "ew.json"
    cache.write_text(json.dumps({**EW, "abruf": "2027-02-01"}), "utf-8")
    monkeypatch.setattr(versorgung, "_cache", lambda land: cache)
    ergebnis = versorgung.fuer_webseite(_kontext([], vorher))
    assert ergebnis[1]["kreise.json"]["einwohner_abruf"] == "2027-02-01"
