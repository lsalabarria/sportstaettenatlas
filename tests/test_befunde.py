"""Befunde zu Datenquellen: Modell, daten/abgleich/<quelle>.csv und Anwendung auf ALKIS –
synthetische Daten."""

import pytest

from sportstaettenatlas import modell
from sportstaettenatlas.abgleich.alkis import befunde as bf
from sportstaettenatlas.bestand import befunde_pfad, ergaenze_befunde, lies_befunde

SID = "11111111-1111-4111-8111-111111111111"


def test_vorschlag_quelle_im_modell():
    basis = {"version": 1, "art": "quelle", "quelle": "alkis", "bezugspunkt": {"lat": 50, "lon": 7}}
    assert modell.pruefe(modell.Vorschlag, {**basis, "befund": "keine Sportstätte"}) == []
    assert (
        modell.pruefe(
            modell.Vorschlag, {**basis, "befund": "gehört zu Sportstätte", "sportstaette_id": SID}
        )
        == []
    )
    assert modell.pruefe(modell.Vorschlag, {**basis, "befund": "gehört zu Sportstätte"})
    assert modell.pruefe(
        modell.Vorschlag, {**basis, "befund": "gibt es nicht mehr", "sportstaette_id": SID}
    )
    assert modell.pruefe(modell.Vorschlag, {**basis, "befund": "falsch"})
    ohne_punkt = {k: v for k, v in basis.items() if k != "bezugspunkt"}
    assert modell.pruefe(modell.Vorschlag, {**ohne_punkt, "befund": "keine Sportstätte"})
    # Felder der Quelle gibt es nur bei dieser Art
    assert modell.pruefe(
        modell.Vorschlag,
        {"version": 1, "art": "anlagen", "sportstaette_id": SID, "befund": "keine Sportstätte"},
    )


def test_befunde_datei(tmp_path):
    assert lies_befunde(tmp_path, "alkis") == []
    zeile = {
        "datum": "2026-01-01",
        "befund": "keine Sportstätte",
        "lat": 50.1,
        "lon": 7.1,
        "sportstaette_id": "",
        "vorschlag": "3",
    }
    ergaenze_befunde(tmp_path, "alkis", [zeile])
    ergaenze_befunde(tmp_path, "alkis", [{**zeile, "vorschlag": ""}])
    text = befunde_pfad(tmp_path, "alkis").read_text("utf-8")
    assert text.splitlines()[0] == "datum;befund;lat;lon;sportstaette_id;vorschlag"
    assert len(text.splitlines()) == 3
    assert lies_befunde(tmp_path, "alkis")[0] == zeile
    befunde_pfad(tmp_path, "alkis").write_text(text + "2026-01-02;falsch;50;7;;\n", "utf-8")
    with pytest.raises(ValueError, match="Zeile 4"):
        lies_befunde(tmp_path, "alkis")


def test_leere_vorlage_im_repository():
    from pathlib import Path

    pfad = Path(__file__).parent.parent / "daten" / "abgleich" / "alkis.csv"
    if not pfad.exists():
        pytest.skip("kein daten/ im Checkout")
    assert pfad.read_text("utf-8").splitlines()[0] == ";".join(
        __import__("sportstaettenatlas.bestand.befunde", fromlist=["SPALTEN"]).SPALTEN
    )


def _staette(i, lat, lon, **props):
    return {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [lon, lat]},
        "properties": {
            "sportstaette_id": f"alkis-{i}",
            "name": f"Fläche {i}",
            "lat": lat,
            "lon": lon,
            "verifikation_stufe": "nur ALKIS",
            **props,
        },
    }


def _dateien():
    return {
        "sportstaetten.geojson": {
            "type": "FeatureCollection",
            "features": [_staette(1, 50.0, 7.0), _staette(2, 50.01, 7.0)],
        },
        "sportanlagen.geojson": {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": None,
                    "properties": {"sportstaette_id": "alkis-2", "verifikation_stufe": "nur ALKIS"},
                }
            ],
        },
        "atlas_abgleich.geojson": {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [7.002, 50.01]},
                    "properties": {"status": "nah", "alt_atlas_id": SID, "ars": "071110000000"},
                }
            ],
        },
        "zusammenfassung.json": {
            "status": ["in ALKIS", "in der Nähe", "nicht in ALKIS"],
            "je_gemeinde": {"071110000000": [3, 1, 0]},
            "ohne_gemeinde": [0, 0, 0],
        },
    }


def _befund(befund, lat, lon, sid=""):
    return {
        "datum": "2026-01-01",
        "befund": befund,
        "lat": lat,
        "lon": lon,
        "sportstaette_id": sid,
        "vorschlag": "",
    }


def test_befunde_anwenden():
    assert (
        bf.STUFE_BESTAETIGT
        == __import__(
            "sportstaettenatlas.abgleich.alkis.verifikation", fromlist=["x"]
        ).STUFE_BESTAETIGT
    )
    d = _dateien()
    warnungen = bf.wende_an(
        d,
        [
            _befund("keine Sportstätte", 50.0003, 7.0),  # ~33 m neben Fläche 1
            _befund("gehört zu Sportstätte", 50.01, 7.0, SID),
            _befund("gibt es nicht mehr", 51.0, 7.0),  # weit weg: wirkt nicht
        ],
        {SID: "Sportplatz Musterdorf"},
    )
    st = [f["properties"] for f in d["sportstaetten.geojson"]["features"]]
    assert st[0]["befund"] == "keine Sportstätte" and st[0]["verifikation_stufe"] == "nur ALKIS"
    assert st[1]["verifikation_stufe"] == "bestätigt"
    assert (st[1]["alt_atlas_id"], st[1]["alt_name"]) == (SID, "Sportplatz Musterdorf")
    assert (
        d["sportanlagen.geojson"]["features"][0]["properties"]["verifikation_stufe"] == "bestätigt"
    )
    assert d["atlas_abgleich.geojson"]["features"] == []
    assert d["zusammenfassung.json"]["je_gemeinde"]["071110000000"] == [4, 0, 0]
    assert len(warnungen) == 1 and "wirkt nicht mehr" in warnungen[0]
    # ein späterer Befund zur selben Fläche gilt
    d = _dateien()
    bf.wende_an(
        d, [_befund("keine Sportstätte", 50.0, 7.0), _befund("gibt es nicht mehr", 50.0, 7.0)]
    )
    assert d["sportstaetten.geojson"]["features"][0]["properties"]["befund"] == "gibt es nicht mehr"


def test_neu_seit_und_nahe_befunde():
    vorher = {"features": [_staette(1, 50.0, 7.0), _staette(2, 50.01, 7.0)]}
    jetzt = {
        "features": [
            _staette(9, 50.0002, 7.0),  # neue ID, aber an derselben Stelle
            _staette(3, 50.05, 7.0),  # wirklich neu
        ]
    }
    assert bf.neu_seit(None, jetzt) == ([], 0)
    dazu, weg = bf.neu_seit(vorher, jetzt)
    assert [f["properties"]["sportstaette_id"] for f in dazu] == ["alkis-3"]
    assert weg == 1  # Fläche 2
    hinweise = bf.nahe_befunden(dazu, [_befund("keine Sportstätte", 50.0503, 7.0)])
    assert len(hinweise) == 1 and "Fläche 3" in hinweise[0]
    assert bf.nahe_befunden(dazu, [_befund("keine Sportstätte", 50.0, 7.0)]) == []
