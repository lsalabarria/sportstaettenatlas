"""Prüfung „Name nur Sportart“: eine Sportstätte heißt nicht nur wie eine Sportart."""

from sportstaettenatlas.bestand.pruefung import name_nur_sportart, sportart_kerne

BESTAND = [
    {"name": "Segeln", "sportarten": ["Segeln"]},
    {
        "name": "Sportplatz Musterdorf",
        "sportarten": ["Fußball"],
        "anlagen": [{"sportarten": ["Beach-Volleyball"]}],
    },
]


def test_kerne_aus_staetten_und_anlagen():
    k = sportart_kerne(BESTAND)
    assert k["segeln"] == "Segeln" and k["fussball"] == "Fußball" and "beachvolleyball" in k


def test_name_gleich_sportart_wird_gemeldet():
    k = sportart_kerne(BESTAND)
    assert len(list(name_nur_sportart({"name": "Segeln"}, k))) == 1
    # Schreibweise egal: Groß/klein, Bindestrich, Leerzeichen
    assert len(list(name_nur_sportart({"name": "beach volleyball"}, k))) == 1
    assert len(list(name_nur_sportart({"name": "FUSSBALL"}, k))) == 1


def test_eigener_name_ist_unauffaellig():
    k = sportart_kerne(BESTAND)
    assert list(name_nur_sportart({"name": "Segelclub Mosel"}, k)) == []
    assert list(name_nur_sportart({"name": "Sportplatz Musterdorf"}, k)) == []
    assert list(name_nur_sportart({}, k)) == []
