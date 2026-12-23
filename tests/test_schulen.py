"""Datenabgleich Schulen: Export lesen, Lage mit Zwischenspeicher, Sportstätten im Umkreis und
Ausnahmen – synthetische Daten, ohne Netz."""

import json

from sportstaettenatlas.abgleich.schulen import lage, quelle
from sportstaettenatlas.abgleich.schulen import umkreis as abgleich

SID = "11111111-1111-4111-8111-111111111111"
HALLE = "22222222-2222-4222-8222-222222222222"
WEIT = "33333333-3333-4333-8333-333333333333"


def test_export_lesen(tmp_path):
    p = tmp_path / "export.csv"
    kopf = "Schulart;Schulnummer;Name;Straße;PLZ;Ort;Telefon;URL\n".encode()
    zeilen = (
        'GS;10001;"Grundschule Musterdorf";"Am Weg 1";56068;Musterdorf;0000 000;\n'
        'GY;10002;"Gymnasium Tal";"Talstraße 5 - 7";56070;Tal;0000 001;https://example.org\n'
        ";;;;;;;\n"
    ).encode("cp1252")
    p.write_bytes(kopf + zeilen)
    s = quelle.lies_export(p)
    assert [x["schulnummer"] for x in s] == ["10001", "10002"]
    assert s[1]["strasse"] == "Talstraße 5 - 7" and s[1]["url"] == "https://example.org"
    assert "telefon" not in s[0]
    assert lage._strasse(s[1]["strasse"]) == "Talstraße 5"


def test_lage_mit_zwischenspeicher(tmp_path):
    schulen = [
        {
            "schulnummer": "1",
            "name": "A",
            "strasse": "Am Weg 1",
            "plz": "56068",
            "ort": "Musterdorf",
        },
        {
            "schulnummer": "2",
            "name": "B",
            "strasse": "Nirgends 9",
            "plz": "56068",
            "ort": "Musterdorf",
        },
    ]
    anfragen = []

    def abfrage(params):
        anfragen.append(params)
        if params.get("street") == "Am Weg 1":
            return [{"lat": "50.1", "lon": "7.1"}]
        return []

    cache = tmp_path / "lage.json"
    l1 = lage.finde_lagen(schulen, cache, abfrage, pause=0, melde=lambda _: None)
    assert l1[lage.schluessel(schulen[0])] == {"lat": 50.1, "lon": 7.1, "lage_quelle": "Adresse"}
    assert l1[lage.schluessel(schulen[1])] is None
    assert len(anfragen) == 3  # A: Adresse; B: Adresse, dann Name
    assert anfragen[2] == {"q": "B, 56068 Musterdorf"}
    # zweiter Lauf: nichts neu anzufragen, auch nicht das Nicht-Gefundene
    lage.finde_lagen(schulen, cache, abfrage, pause=0, melde=lambda _: None)
    assert len(anfragen) == 3
    assert json.loads(cache.read_text("utf-8"))[lage.schluessel(schulen[1])] is None


def _staette(sid, lat, lon, kategorie="Sportplatz", **x):
    return {
        "id": sid,
        "name": f"Stätte {sid[:1]}",
        "kategorie": kategorie,
        "lage": {"lat": lat, "lon": lon},
        **x,
    }


def _schule(nr, lat, lon):
    return {
        "schulnummer": nr,
        "name": f"Schule {nr}",
        "schulart": "GS",
        "strasse": "Am Weg 1",
        "plz": "56068",
        "ort": "Musterdorf",
        "url": "",
        "lat": lat,
        "lon": lon,
        "lage_quelle": "Adresse",
    }


def _ausnahme(nr, befund, sid="", lat=None, lon=None):
    return {
        "datum": "2026-01-01",
        "schulnummer": nr,
        "befund": befund,
        "sportstaette_id": sid,
        "lat": lat,
        "lon": lon,
        "vorschlag": "",
    }


def test_umkreis_und_ausnahmen():
    bestand = [
        _staette(SID, 50.0, 7.0),
        _staette(HALLE, 50.002, 7.0, "Sportplatz", anlagen=[{"typ": "Einfachsporthalle"}]),
        _staette(WEIT, 50.05, 7.0),
    ]
    schulen = [
        _schule("1", 50.001, 7.0),  # zwei im Umkreis, eine Halle
        _schule("2", 50.03, 7.0),  # keine im Umkreis (nächste ~2,2 km)
        _schule("3", 50.03, 7.01),  # keine, aber Ausnahme „keine eigene“
        _schule("4", 50.031, 7.0),  # nutzt eine weiter entfernte
        _schule("5", None, None),  # ohne Lage
        _schule("6", 51.0, 7.0),  # Lage von Hand korrigiert
        _schule("7", 49.9915, 7.0),  # ~945 m bis zur nächsten: noch im Umkreis von 1 km
        _schule("8", 49.9905, 7.0),  # ~1056 m: nicht mehr
    ]
    befunde = [
        _ausnahme("3", "keine eigene Sportstätte"),
        _ausnahme("4", "nutzt Sportstätte", WEIT),
        _ausnahme("6", "Lage korrigiert", lat=50.0, lon=7.0005),
        _ausnahme("99", "keine eigene Sportstätte"),
        _ausnahme("2", "nutzt Sportstätte", "44444444-4444-4444-8444-444444444444"),  # gelöscht
    ]
    dateien, warnungen = abgleich.webdaten(
        schulen, bestand, befunde, lambda lon, lat: "071110000000"
    )
    p = {
        f["properties"]["schulnummer"]: f["properties"]
        for f in dateien["schulen.geojson"]["features"]
    }
    assert p["1"]["status"] == "nah" and p["1"]["anzahl_umkreis"] == 2
    assert p["1"]["naechste_halle"]["id"] == HALLE
    assert [n["id"] for n in p["1"]["naechste"]] == [SID, HALLE]
    assert p["2"]["status"] == "fehlt" and p["2"]["naechste_halle"]["m"] > 1000
    assert p["2"]["naechste_weiter"]["m"] > 1000
    assert p["7"]["status"] == "ohne_halle" and p["7"]["anzahl_umkreis"] == 1
    assert p["8"]["status"] == "fehlt"
    assert p["3"]["status"] == "ausnahme" and p["3"]["befund"] == "keine eigene Sportstätte"
    assert p["4"]["status"] == "nutzt" and p["4"]["nutzt"]["id"] == WEIT
    assert p["5"]["status"] == "ohne_lage"
    assert p["6"]["status"] == "nah" and p["6"]["lage_quelle"] == "von Hand korrigiert"
    assert dateien["schulen.geojson"]["features"][4]["geometry"] is None
    z = dateien["zusammenfassung.json"]
    assert z["je_gemeinde"]["071110000000"] == [2, 1, 2, 1, 1, 0] and z["ohne_gemeinde"] == [
        0,
        0,
        0,
        0,
        0,
        1,
    ]
    assert len(warnungen) == 2 and "99" in warnungen[0]
    assert "44444444" in warnungen[1] and "fehlt im Bestand" in warnungen[1]  # wirkt nicht
    assert abgleich.ist_halle({"kategorie": "Sporthalle"})
    assert not abgleich.ist_halle(
        {"kategorie": "Reitsportstätte", "anlagen": [{"typ": "Reithalle"}]}
    )


def test_genutzte_sportstaette_ohne_halle_im_umkreis():
    """„nutzt Sportstätte“ klärt eine fehlende Halle nur, wenn die genutzte eine hat."""
    bestand = [
        _staette(SID, 50.0, 7.0),
        _staette(HALLE, 50.05, 7.0, "Sporthalle"),
        _staette(WEIT, 50.06, 7.0),
    ]
    schulen = [_schule(nr, 50.001, 7.0) for nr in ("1", "2", "3")]
    befunde = [
        _ausnahme("1", "nutzt Sportstätte", HALLE),
        _ausnahme("2", "nutzt Sportstätte", WEIT),
    ]
    dateien, _ = abgleich.webdaten(schulen, bestand, befunde)
    status = [f["properties"]["status"] for f in dateien["schulen.geojson"]["features"]]
    assert status == ["nutzt", "ohne_halle", "ohne_halle"]


def test_lage_bei_stoerung_des_dienstes(tmp_path):
    schulen = [
        {
            "schulnummer": str(i),
            "name": f"S{i}",
            "strasse": f"Weg {i}",
            "plz": "56068",
            "ort": "Ort",
        }
        for i in range(5)
    ]
    fehler = {"Weg 0": 1}  # erste Adresse: einmal 503, dann Antwort

    def abfrage(params):
        if fehler.get(params.get("street"), 0) > 0:
            fehler[params["street"]] -= 1
            raise lage.Voruebergehend("HTTP 503")
        if params.get("street") == "Weg 0":
            return [{"lat": "50", "lon": "7"}]
        raise lage.Voruebergehend("HTTP 503")  # alle anderen: der Dienst ist weg

    meldungen = []
    cache = tmp_path / "lage.json"
    l = lage.finde_lagen(schulen, cache, abfrage, pause=0, melde=meldungen.append)
    assert l[lage.schluessel(schulen[0])]["lat"] == 50.0
    gespeichert = json.loads(cache.read_text("utf-8"))
    assert list(gespeichert) == [lage.schluessel(schulen[0])]  # ohne Antwort: nicht gespeichert
    assert any("Abbruch" in m for m in meldungen)
    assert any("3 Adressen ohne Antwort" in m for m in meldungen)
