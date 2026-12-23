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
    assert modell.pruefe(modell.Vorschlag, {**basis, "befund": "unklar"}) == []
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
    # Befunde gehören zu ihrer Quelle
    assert modell.pruefe(modell.Vorschlag, {**basis, "befund": "keine eigene Sportstätte"})
    schule = {"version": 1, "art": "quelle", "quelle": "schulen", "eintrag": "12345"}
    assert modell.pruefe(modell.Vorschlag, {**schule, "befund": "keine eigene Sportstätte"}) == []
    assert (
        modell.pruefe(
            modell.Vorschlag, {**schule, "befund": "nutzt Sportstätte", "sportstaette_id": SID}
        )
        == []
    )
    assert modell.pruefe(modell.Vorschlag, {**schule, "befund": "nutzt Sportstätte"})
    punkt = {"bezugspunkt": {"lat": 50, "lon": 7}}
    assert modell.pruefe(modell.Vorschlag, {**schule, "befund": "Lage korrigiert", **punkt}) == []
    assert modell.pruefe(modell.Vorschlag, {**schule, "befund": "Lage korrigiert"})
    assert modell.pruefe(
        modell.Vorschlag, {**schule, "befund": "keine eigene Sportstätte", **punkt}
    )
    ohne = {k: v for k, v in schule.items() if k != "eintrag"}
    assert modell.pruefe(modell.Vorschlag, {**ohne, "befund": "keine eigene Sportstätte"})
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
    # Schulen: Schulnummer statt Bezugspunkt, lat/lon nur bei „Lage korrigiert“
    schule = {
        "datum": "2026-01-01",
        "schulnummer": "12345",
        "befund": "nutzt Sportstätte",
        "sportstaette_id": SID,
        "lat": None,
        "lon": None,
        "vorschlag": "",
    }
    ergaenze_befunde(
        tmp_path,
        "schulen",
        [
            schule,
            {**schule, "befund": "Lage korrigiert", "sportstaette_id": "", "lat": 50.2, "lon": 7.3},
        ],
    )
    assert lies_befunde(tmp_path, "schulen")[1]["lat"] == 50.2
    assert lies_befunde(tmp_path, "schulen")[0]["lat"] is None
    pfad = befunde_pfad(tmp_path, "schulen")
    pfad.write_text(pfad.read_text("utf-8") + "2026-01-02;12345;Lage korrigiert;;;;\n", "utf-8")
    with pytest.raises(ValueError, match="Zeile 4"):
        lies_befunde(tmp_path, "schulen")


def test_leere_vorlagen_im_repository():
    from pathlib import Path

    from sportstaettenatlas.bestand.befunde import SPALTEN

    ordner = Path(__file__).parent.parent / "daten" / "abgleich"
    if not ordner.exists():
        pytest.skip("kein daten/ im Checkout")
    for quelle, spalten in SPALTEN.items():
        assert (ordner / f"{quelle}.csv").read_text("utf-8").splitlines()[0] == ";".join(spalten)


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
    # dieselbe (fortlaufende) ID an anderer Stelle ist eine neue Fläche
    verschoben, _ = bf.neu_seit(vorher, {"features": [_staette(1, 50.2, 7.0)]})
    assert len(verschoben) == 1
    hinweise = bf.nahe_befunden(dazu, [_befund("keine Sportstätte", 50.0503, 7.0)])
    assert len(hinweise) == 1 and "Fläche 3" in hinweise[0]
    assert bf.nahe_befunden(dazu, [_befund("keine Sportstätte", 50.0, 7.0)]) == []


def test_befunde_zweimal_anwenden_und_sonderfaelle():
    """Zweimal angewandt (ein gespeichertes Ergebnis von vor der Aufteilung enthält die Befunde
    schon) ändert nichts mehr; Flächen ohne lat/lon gelten über die Mitte ihrer Geometrie; ohne
    atlas_abgleich.geojson gibt es nichts auszutragen."""
    befunde = [_befund("gehört zu Sportstätte", 50.01, 7.0, SID)]
    d = _dateien()
    bf.wende_an(d, befunde)
    einmal = __import__("json").dumps(d, sort_keys=True)
    bf.wende_an(d, befunde)
    assert __import__("json").dumps(d, sort_keys=True) == einmal
    flaeche = _staette(5, 0, 0)
    del flaeche["properties"]["lat"], flaeche["properties"]["lon"]
    flaeche["geometry"] = {
        "type": "Polygon",
        "coordinates": [[[7.0, 50.0], [7.002, 50.0], [7.002, 50.002], [7.0, 50.002], [7.0, 50.0]]],
    }
    d = {"sportstaetten.geojson": {"type": "FeatureCollection", "features": [flaeche]}}
    assert bf.wende_an(d, [_befund("gehört zu Sportstätte", 50.001, 7.001, SID)]) == []
    assert flaeche["properties"]["alt_atlas_id"] == SID
    ohne = {"sportstaetten.geojson": {"features": [{"geometry": None, "properties": {}}]}}
    assert len(bf.wende_an(ohne, [_befund("keine Sportstätte", 50.0, 7.0)])) == 1


def test_ergebnis_aelter_als_der_bestand():
    dateien = {
        "sportstaetten.geojson": {"features": [{"properties": {"alt_atlas_id": "a | b"}}]},
        "atlas_abgleich.geojson": {"features": [{"properties": {"alt_atlas_id": "c"}}]},
    }
    # d und e fehlen im Ergebnis, a gibt es nicht mehr; c ist stillgelegt und zählt nicht
    assert bf.veraltet(dateien, {"b", "d", "e"}, {"c"}) == (2, 1)
    assert bf.veraltet(dateien, {"a", "b", "c"}, set()) == (0, 0)


def test_stillgelegte_nicht_aktuell():
    """Eine bestätigte ALKIS-Sportstätte, deren Atlas-Eintrag stillgelegt ist: „bestätigt – aber
    nicht aktuell“; ein stillgelegter Atlas-Punkt verschwindet; die Zusammenfassung zählt beide
    nicht mehr."""
    d = _dateien()
    still = "22222222-2222-4222-8222-222222222222"
    st = d["sportstaetten.geojson"]["features"]
    st[0]["properties"] |= {"verifikation_stufe": "bestätigt", "alt_atlas_id": still}
    st[1]["properties"] |= {"verifikation_stufe": "bestätigt", "alt_atlas_id": f"{still} | {SID}"}
    d["sportanlagen.geojson"]["features"][0]["properties"]["sportstaette_id"] = "alkis-1"
    lagen = {still: (7.0, 50.0), SID: (7.002, 50.01)}
    n = bf.stillgelegte(d, lagen, im_bestand=set(), ars_von=lambda lon, lat: "071110000000")
    # alkis-2 passt auch zu SID – stillgelegt; also beide nicht aktuell
    assert n == 2
    assert [f["properties"]["verifikation_stufe"] for f in st] == [bf.STUFE_NICHT_AKTUELL] * 2
    assert d["sportanlagen.geojson"]["features"][0]["properties"]["verifikation_stufe"] == (
        bf.STUFE_NICHT_AKTUELL
    )
    assert d["atlas_abgleich.geojson"]["features"] == []  # der Punkt von SID ist weg
    # [3, 1, 0]: zwei „in ALKIS“ (still, SID) und einer „in der Nähe“ (SID) weniger
    assert d["zusammenfassung.json"]["je_gemeinde"]["071110000000"] == [1, 0, 0]
    # ist eine der IDs noch im Bestand, bleibt die Fläche bestätigt
    d = _dateien()
    d["sportstaetten.geojson"]["features"][1]["properties"] |= {
        "verifikation_stufe": "bestätigt",
        "alt_atlas_id": f"{still} | {SID}",
    }
    assert bf.stillgelegte(d, {still: (7.0, 50.0)}, im_bestand={SID}) == 0
    assert bf.stillgelegte(d, {}, im_bestand=set()) == 0
