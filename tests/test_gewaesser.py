"""Nähe-Prüfung „Lage am Wasser" mit synthetischer Geometrie – ohne Netz und ohne geopandas.
Das Laden vom BKG wird hier nicht geprüft (braucht Netz); getestet wird die Abstandslogik."""

from sportstaettenatlas.bestand.gewaesser import WASSER_TYPEN, Gewaesser
from sportstaettenatlas.bestand.pruefung import WASSER_NAEHE_M, lage_am_wasser

# Ein See (Fläche) und ein Fluss (Linie) im Raum Koblenz; Koordinaten [lon, lat].
SEE = {
    "type": "Polygon",
    "coordinates": [[[7.60, 50.30], [7.62, 50.30], [7.62, 50.32], [7.60, 50.32], [7.60, 50.30]]],
}
FLUSS = {"type": "LineString", "coordinates": [[7.50, 50.20], [7.55, 50.25]]}
GEWAESSER = {"type": "FeatureCollection", "features": [{"geometry": SEE}, {"geometry": FLUSS}]}


def _gw():
    return Gewaesser(GEWAESSER)


def test_abstand_in_flaeche_ist_null():
    assert _gw().abstand_m(7.61, 50.31) == 0.0


def test_abstand_nahe_ufer_klein():
    # knapp nördlich des Sees (~90 m) – innerhalb der Toleranz
    d = _gw().abstand_m(7.61, 50.3208)
    assert d is not None and 0 < d < WASSER_NAEHE_M


def test_abstand_nahe_fluss_klein():
    # dicht an der Flusslinie (nahe der Mitte zwischen den Stützpunkten)
    d = _gw().abstand_m(7.5250, 50.2256)
    assert d is not None and d < WASSER_NAEHE_M


def test_abstand_weit_weg_ist_none():
    assert _gw().abstand_m(8.50, 50.90) is None


def _staette(typ, lat, lon):
    return {"lage": {"lat": lat, "lon": lon}, "anlagen": [{"typ": typ}]}


def test_wassersport_am_wasser_kein_hinweis():
    assert list(lage_am_wasser(_staette("Rudersportanlage", 50.31, 7.61), _gw())) == []


def test_wassersport_weit_weg_gibt_hinweis():
    funde = list(lage_am_wasser(_staette("Rudersportanlage", 50.33, 7.61), _gw()))
    assert len(funde) == 1 and "Rudersportanlage" in funde[0]


def test_naturbad_wird_mitgeprueft():
    assert "Naturbad" in WASSER_TYPEN
    funde = list(lage_am_wasser(_staette("Naturbad", 50.90, 8.50), _gw()))
    assert len(funde) == 1 and "Naturbad" in funde[0]


def test_nicht_wassersport_wird_ignoriert():
    typ = next(t for t in ("Großspielfeld", "Sporthalle", "Tennisplatz") if t not in WASSER_TYPEN)
    assert list(lage_am_wasser(_staette(typ, 50.90, 8.50), _gw())) == []


def test_ohne_lage_kein_hinweis():
    assert list(lage_am_wasser({"anlagen": [{"typ": "Rudersportanlage"}]}, _gw())) == []
