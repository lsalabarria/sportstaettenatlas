"""Das Bundesland ist ein Parameter (hilfen.LAENDER, --land), kein fester Wert im Code."""

import dataclasses

import pytest

from sportstaettenatlas import hilfen
from sportstaettenatlas.analysen import crawler
from sportstaettenatlas.bestand import org_pfad, pruefung
from sportstaettenatlas.cli import main

# synthetisch: ein Land, das es so nicht gibt
TESTLAND = hilfen.Land(
    kuerzel="tl", name="Testland", schluessel="99", iso="DE-TL", plz=("99",),
    ausschnitt=(0, 0, 1, 1),
)  # fmt: skip


@pytest.fixture
def testland(monkeypatch):
    monkeypatch.setitem(hilfen.LAENDER, "tl", TESTLAND)
    monkeypatch.setattr(hilfen, "_land", TESTLAND)
    return TESTLAND


def test_vorgabe_ist_rheinland_pfalz():
    rp = hilfen.LAENDER["rp"]
    assert hilfen.land() == rp
    assert (rp.ordner, rp.titel, rp.schluessel) == ("RP", "Sportstättenatlas Rheinland-Pfalz", "07")


def test_unbekanntes_land(monkeypatch):
    with pytest.raises(ValueError, match="Unbekanntes Land: xx"):
        hilfen.setze_land("xx")
    with pytest.raises(SystemExit):  # die Kommandozeile lässt nur bekannte Länder zu
        main(["--land", "xx", "pruefen"])


def test_prueft_nach_dem_land(testland):
    meldungen = list(pruefung.adresse({"adresse": {"plz": "55116"}}))
    assert meldungen == ["adresse.plz: 55116 ist keine Postleitzahl in Testland"]
    assert list(pruefung.adresse({"adresse": {"plz": "99001"}})) == []


def test_ordner_und_abfragen_nach_dem_land(testland, tmp_path):
    assert org_pfad(tmp_path, {"id": "o1", "typ": "Ortsgemeinde"}).parts[-3] == "TL"
    assert 'STRSTARTS(?ags, "99")' in crawler.wikidata_abfrage()
    assert 'area["ISO3166-2"="DE-TL"]' in crawler.overpass_abfrage()


def test_land_ist_unveraenderlich():
    with pytest.raises(dataclasses.FrozenInstanceError):
        hilfen.land().name = "anders"  # type: ignore[misc]
