"""Lage und Listen aus CSV-Dateien – synthetische Daten."""

import pytest

from sportstaettenatlas.modell.werte import liste as _liste
from sportstaettenatlas.pflege.einlesen import lage


def test_echte_umrechnung():
    pytest.importorskip("pyproj")
    g = lage(5578000, 398000)  # Koblenz, Hochwert/Rechtswert unter Latitude/Longitude
    assert 7.55 < g["lon"] < 7.6 and 50.33 < g["lat"] < 50.36
    assert lage(50.35, 7.59) == {"lon": 7.59, "lat": 50.35}  # schon Grad


def test_liste_haelt_anlagen_mit_bindestrich_zusammen():
    assert _liste("Großspielfeld, Weit-, Dreisprunganlage, Feld (A, B)") == [
        "Großspielfeld",
        "Weit-, Dreisprunganlage",
        "Feld (A, B)",
    ]
