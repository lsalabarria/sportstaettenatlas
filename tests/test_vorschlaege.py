"""Vorschläge aus einem LimeSurvey-Export übernehmen – synthetische Daten."""

import csv
import json
from pathlib import Path

import pytest

from sportstaettenatlas import modell
from sportstaettenatlas.bestand import (
    DATENSTAND,
    heute_datum,
    lies_bestand,
    lies_datenstand,
    lies_organisationen,
    schreibe_bestand,
    schreibe_organisation,
)
from sportstaettenatlas.pflege.vorschlaege import UEBERNOMMEN, lies_export, uebernimm

SID = "11111111-1111-4111-8111-111111111111"
A1 = "aaaaaaaa-1111-4111-8111-111111111111"
A2 = "bbbbbbbb-2222-4222-8222-222222222222"


def _kreis(lon, lat):
    return "07111-kreis-a"


def _bestand(tmp_path):
    daten = tmp_path / "daten"
    st = {
        "id": SID,
        "name": "Sportplatz Musterdorf",
        "kategorie": "Sportplatz",
        "adresse": {"strasse": "Am Weg", "plz": "56068", "ort": "Musterdorf"},
        "lage": {"lon": 7.5938, "lat": 50.3512},
        "betreiber": "TuS Musterdorf",
        "anlagen": [
            {"id": A1, "typ": "Großspielfeld", "baujahr": 1990},
            {"id": A2, "typ": "Rundlaufbahn"},
        ],
    }
    schreibe_bestand([st], daten, "RP", _kreis)
    schreibe_organisation(daten, {"id": "o1", "name": "TuS Musterdorf", "typ": "Sportverein"})
    return daten


def _export(tmp_path, vorschlaege):
    p = tmp_path / "results-survey1.csv"
    with p.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, quoting=csv.QUOTE_ALL)
        w.writerow(
            [
                "Antwort ID",
                "Datum Abgeschickt",
                "Letzte Seite",
                "Vorschlag (vom Formular)",
                "Kommentar (optional)",
            ]
        )
        for i, (v, kommentar) in enumerate(vorschlaege, 1):
            w.writerow([i, "1980-01-01 00:00:00", 1, json.dumps(v), kommentar])
    return p


AENDERUNG = {"version": 1, "art": "aenderung", "sportstaette_id": SID}


def test_vorschlaege_uebernehmen(tmp_path):
    daten = _bestand(tmp_path)
    neu = {
        "version": 1,
        "art": "neu",
        "sportstaette": {
            "name": "Freibad Neu",
            "kategorie": "Schwimmsportstätte",
            "adresse": {"ort": "Sargenroth"},
            "lage": {"lon": 7.546234, "lat": 49.907184},
        },
        "anlagen": [{"typ": "Freibad"}],
        "gemeinde": "071405008134",
    }
    staette = {
        "name": "Sportplatz Musterdorf",
        "kategorie": "Sportplatz",
        "lage": {"lon": 7.5938, "lat": 50.3512},
    }
    p = _export(
        tmp_path,
        [
            (neu, "Bitte prüfen"),
            (
                {
                    **AENDERUNG,
                    "sportstaette": {**staette, "betreiber": "SV Eins"},
                    "geaendert": ["betreiber"],
                },
                "",
            ),
            (
                {
                    **AENDERUNG,
                    "sportstaette": {
                        **staette,
                        "betreiber": "SV Zwei",
                        "adresse": {"plz": "56070"},
                    },
                    "geaendert": ["betreiber", "adresse.plz", "adresse.strasse"],
                },
                "",
            ),
            (
                {
                    "version": 1,
                    "art": "anlagen",
                    "sportstaette_id": SID,
                    "anlagen": [
                        {"id": A1[:8], "typ": "Großspielfeld", "baujahr": 1998},
                        {"typ": "Kleinspielfeld"},
                    ],
                    "entfernte_anlagen": [A2[:8]],
                },
                "",
            ),
            (
                {
                    "version": 1,
                    "art": "organisation",
                    "organisation_id": "o1",
                    "organisation": {"name": "TuS Musterdorf", "website": "https://tus.example"},
                    "geaendert": ["website"],
                },
                "",
            ),
            ({"version": 1, "art": "aenderung"}, ""),  # ohne sportstaette_id
        ],
    )
    antworten = lies_export(p)
    assert [a.id for a in antworten] == ["1", "2", "3", "4", "5", "6"]

    vorher = sorted(x.read_text("utf-8") for x in daten.rglob("*.json"))
    e = uebernimm(antworten, daten, _kreis, probe=True)
    assert sorted(x.read_text("utf-8") for x in daten.rglob("*.json")) == vorher
    assert not (daten / UEBERNOMMEN).exists()
    assert not (daten / DATENSTAND).exists()  # Probelauf: Datenstand bleibt

    e = uebernimm(antworten, daten, _kreis)
    heute = heute_datum()
    assert e.datenstand == heute and lies_datenstand(daten) == heute
    assert dict(e.uebernommen) == {"neu": 1, "aenderung": 2, "anlagen": 1, "organisation": 1}
    assert e.kommentare == [("1", "Bitte prüfen")]
    assert len(e.warnungen) == 2
    assert "Antworten 2, 3" in e.warnungen[0] and "SV Eins|SV Zwei" in e.warnungen[0]
    assert e.warnungen[1].startswith("Antwort 6: passt nicht zum Modell")

    bestand = {d["id"]: d for d in lies_bestand(daten)}
    alt = bestand[SID]
    assert alt["betreiber"] == "SV Eins|SV Zwei"  # widersprüchlich: beide Werte
    assert alt["adresse"] == {"plz": "56070", "ort": "Musterdorf"}  # Straße geleert
    typen = {a["typ"]: a for a in alt["anlagen"]}
    assert set(typen) == {"Großspielfeld", "Kleinspielfeld"}  # Rundlaufbahn entfernt
    assert typen["Großspielfeld"]["baujahr"] == 1998 and typen["Großspielfeld"]["id"] == A1
    (neue_id,) = e.neue_ids
    assert bestand[neue_id]["name"] == "Freibad Neu"
    assert [a["typ"] for a in bestand[neue_id]["anlagen"]] == ["Freibad"]
    assert "Bitte prüfen" not in json.dumps(bestand[neue_id])  # Kommentar nie gespeichert
    (o,) = lies_organisationen(daten)
    assert o["website"] == "https://tus.example" and o["typ"] == "Sportverein"
    assert (daten / UEBERNOMMEN).read_text("utf-8").split() == ["1", "2", "3", "4", "5"]

    # zweiter Lauf mit demselben Export: nichts mehr zu tun
    e = uebernimm(lies_export(p), daten, _kreis)
    assert e.uebersprungen == 5 and not e.uebernommen and len(e.neue_ids) == 0
    assert len(list(lies_bestand(daten))) == 2


def test_beispiel_aus_limesurvey(tmp_path):
    p = tmp_path / "export.csv"
    p.write_text(
        '﻿"Antwort ID","Datum Abgeschickt","Letzte Seite","Start-Sprache",'
        '"Zufallsstartwert","Vorschlag (wird vom Formular des Sportstättenatlas ausgefüllt)",'
        '"Kommentar (optional)"\n'
        '"1","1980-01-01 00:00:00","1","de","274602745","{""version"":1,""art"":""neu"",'
        '""sportstaette"":{""name"":""test"",""kategorie"":""Schwimmsportstätte"",'
        '""adresse"":{""ort"":""Sargenroth""},""lage"":{""lon"":7.546234,""lat"":49.907184}},'
        '""anlagen"":[],""gemeinde"":""071405008134""}",""\n',
        encoding="utf-8",
    )
    (a,) = lies_export(p)
    assert a.id == "1" and a.vorschlag["art"] == "neu" and a.kommentar == ""
    daten = tmp_path / "daten"
    e = uebernimm([a], daten, _kreis)
    assert e.uebernommen["neu"] == 1 and not e.warnungen
    (d,) = lies_bestand(daten)
    assert d["name"] == "test" and d["anlagen"] == []


def test_sportkomplex_vorschlagen_aendern_aufloesen(tmp_path):
    from sportstaettenatlas.bestand import lies_sportkomplexe

    daten = _bestand(tmp_path)
    s2, s3 = "22222222-2222-4222-8222-222222222222", "33333333-3333-4333-8333-333333333333"
    weitere = [
        {"id": s, "name": n, "kategorie": "Sporthalle", "lage": {"lon": 7.5941, "lat": 50.3515}}
        for s, n in ((s2, "Halle Musterdorf"), (s3, "Freibad Musterdorf"))
    ]
    schreibe_bestand(weitere, daten, "RP", _kreis)
    neu = {
        "version": 1,
        "art": "sportkomplex",
        "sportkomplex": {"name": "Sportzentrum Musterdorf", "adresse": {"ort": "Musterdorf"}},
        "sportstaetten": [SID, s2],
    }
    e = uebernimm(lies_export(_export(tmp_path, [(neu, "")])), daten, _kreis)
    assert e.uebernommen["sportkomplex"] == 1 and not e.warnungen
    (k,) = lies_sportkomplexe(daten)
    assert (k["name"], k["_ordner"]) == ("Sportzentrum Musterdorf", "07111-kreis-a")
    komplex = {d["id"]: d.get("sportkomplex") for d in lies_bestand(daten)}
    assert komplex == {SID: k["id"], s2: k["id"], s3: None}

    # ändern: umbenennen, s3 dazu, SID heraus
    aendern = {
        "version": 1,
        "art": "sportkomplex",
        "sportkomplex_id": k["id"],
        "sportkomplex": {"name": "Sportpark Musterdorf", "adresse": {"ort": "Musterdorf"}},
        "sportstaetten": [s2, s3],
        "geaendert": ["name"],
    }
    aufloesen = {"version": 1, "art": "sportkomplex", "sportkomplex_id": k["id"], "loeschen": True}
    export = _export(tmp_path, [(neu, ""), (aendern, "")])
    e = uebernimm(lies_export(export), daten, _kreis)
    assert e.uebernommen["sportkomplex"] == 1 and e.uebersprungen == 1
    assert [x["name"] for x in lies_sportkomplexe(daten)] == ["Sportpark Musterdorf"]
    komplex = {d["id"]: d.get("sportkomplex") for d in lies_bestand(daten)}
    assert komplex == {SID: None, s2: k["id"], s3: k["id"]}

    export = _export(tmp_path, [(neu, ""), (aendern, ""), (aufloesen, "")])
    e = uebernimm(lies_export(export), daten, _kreis)
    assert lies_sportkomplexe(daten) == []
    assert not any(d.get("sportkomplex") for d in lies_bestand(daten))

    # nur eine Sportstätte: passt nicht zum Modell
    zu_klein = {**neu, "sportstaetten": [SID]}
    e = uebernimm(lies_export(_export(tmp_path, [(zu_klein, "")])), daten, _kreis, alle=True)
    assert any("mindestens zwei Sportstätten" in w for w in e.warnungen)


def test_stuetzpunkt_vorschlagen_aendern_loeschen(tmp_path):
    from sportstaettenatlas.bestand import lies_stuetzpunkte

    daten = _bestand(tmp_path)
    neu = {
        "version": 1,
        "art": "stuetzpunkt",
        "stuetzpunkt": {
            "name": "Landesstützpunkt Turnen",
            "art": "Landesstützpunkt",
            "sportstaetten": [SID],
        },
    }
    e = uebernimm(lies_export(_export(tmp_path, [(neu, "")])), daten, _kreis)
    assert e.uebernommen["stuetzpunkt"] == 1 and not e.warnungen
    (sp,) = lies_stuetzpunkte(daten)
    assert (sp["name"], sp["sportstaetten"]) == ("Landesstützpunkt Turnen", [SID])
    aendern = {
        "version": 1,
        "art": "stuetzpunkt",
        "stuetzpunkt_id": sp["id"],
        "stuetzpunkt": {**neu["stuetzpunkt"], "gueltig_bis": "2029-12-31"},
        "geaendert": ["gueltig_bis"],
    }
    loeschen = {"version": 1, "art": "stuetzpunkt", "stuetzpunkt_id": sp["id"], "loeschen": True}
    uebernimm(lies_export(_export(tmp_path, [(neu, ""), (aendern, "")])), daten, _kreis)
    assert lies_stuetzpunkte(daten)[0]["gueltig_bis"] == "2029-12-31"
    uebernimm(
        lies_export(_export(tmp_path, [(neu, ""), (aendern, ""), (loeschen, "")])), daten, _kreis
    )
    assert lies_stuetzpunkte(daten) == []


def test_verschachtelte_vorschlaege(tmp_path):
    from sportstaettenatlas.bestand import lies_sportkomplexe, lies_stuetzpunkte

    daten = _bestand(tmp_path)
    neue_halle = {
        "name": "Neue Halle",
        "kategorie": "Sporthalle",
        "lage": {"lon": 7.5941, "lat": 50.3514},
        "betreiber": "SV Neu",
    }
    export = _export(
        tmp_path,
        [
            # 1: neue Sportstätte mit neuem Betreiber, einem schon bekannten und neuem Komplex
            (
                {
                    "version": 1,
                    "art": "neu",
                    "sportstaette": {**neue_halle, "eigentuemer": "tus musterdorf"},
                    "anlagen": [{"typ": "Einfachsporthalle"}],
                    "neue_organisationen": [
                        {"name": "SV Neu", "typ": "Sonstiger Sportverein"},
                        {"name": "TuS Musterdorf"},  # gibt es schon: nur eine Warnung
                    ],
                    "neuer_sportkomplex": {"name": "Sportpark Musterdorf"},
                    "sportstaetten": [SID],
                },
                "",
            ),
            # 2: Stützpunkt mit einer neuen Sportstätte
            (
                {
                    "version": 1,
                    "art": "stuetzpunkt",
                    "stuetzpunkt": {
                        "name": "LSP Tennis",
                        "art": "Landesstützpunkt",
                        "sportstaetten": [SID, "neu-1"],
                    },
                    "neue_sportstaetten": [
                        {
                            "ref": "neu-1",
                            "sportstaette": {**neue_halle, "name": "Tennishalle"},
                            "anlagen": [{"typ": "Tennishalle"}],
                        }
                    ],
                },
                "",
            ),
            # 3: Angaben und Anlagen einer Sportstätte in einem Vorschlag
            (
                {
                    **AENDERUNG,
                    "sportstaette": {
                        "name": "Sportpark Am Weg",
                        "kategorie": "Sportplatz",
                        "lage": {"lon": 7.5938, "lat": 50.3512},
                    },
                    "geaendert": ["name"],
                    "anlagen": [{"id": A1[:8], "typ": "Großspielfeld", "baujahr": 1995}],
                    "entfernte_anlagen": [A2[:8]],
                },
                "",
            ),
        ],
    )
    e = uebernimm(lies_export(export), daten, _kreis)
    assert e.warnungen == [
        (
            "Antwort 1: Organisation „TuS Musterdorf“ steht schon im Verzeichnis"
            " („TuS Musterdorf“) – nicht neu angelegt"
        )
    ]
    orgs = {o["name"]: o for o in lies_organisationen(daten)}
    assert set(orgs) == {"TuS Musterdorf", "SV Neu"}
    assert orgs["SV Neu"]["typ"] == "Sonstiger Sportverein"

    bestand = {d["name"]: d for d in lies_bestand(daten)}
    assert set(bestand) == {"Sportpark Am Weg", "Neue Halle", "Tennishalle"}
    [k] = lies_sportkomplexe(daten)
    assert k["name"] == "Sportpark Musterdorf"
    assert bestand["Neue Halle"]["sportkomplex"] == k["id"]
    assert bestand["Sportpark Am Weg"]["sportkomplex"] == k["id"]
    assert [a["typ"] for a in bestand["Tennishalle"]["anlagen"]] == ["Tennishalle"]
    [sp] = lies_stuetzpunkte(daten)
    assert sp["sportstaetten"] == [SID, bestand["Tennishalle"]["id"]]
    alt = bestand["Sportpark Am Weg"]
    assert [(a["id"], a.get("baujahr")) for a in alt["anlagen"]] == [(A1, 1995)]


def test_sportstaette_loeschen(tmp_path):
    from sportstaettenatlas.bestand import lies_stuetzpunkte, schreibe_stuetzpunkt

    daten = _bestand(tmp_path)
    zweite = "22222222-2222-4222-8222-222222222222"
    schreibe_bestand(
        [
            {
                "id": zweite,
                "name": "Sportplatz Musterdorf (doppelt)",
                "kategorie": "Sportplatz",
                "lage": {"lon": 7.5939, "lat": 50.3512},
            }
        ],
        daten,
        "RP",
        _kreis,
    )
    schreibe_stuetzpunkt(
        daten,
        {
            "id": "s1",
            "name": "Landesstützpunkt",
            "art": "Landesstützpunkt",
            "sportstaetten": [zweite],
        },
    )
    weg = {
        **AENDERUNG,
        "sportstaette_id": zweite,
        "loeschen": True,
        "loeschgrund": "Doppelung",
        "doppelung_von": SID,
    }
    # Probe: nichts gelöscht
    e = uebernimm(lies_export(_export(tmp_path, [(weg, "")])), daten, _kreis, probe=True)
    assert [x[0] for x in e.geloescht] == [zweite]
    assert len(list(lies_bestand(daten))) == 2
    e = uebernimm(lies_export(_export(tmp_path, [(weg, "")])), daten, _kreis)
    assert [st["id"] for st in lies_bestand(daten)] == [SID]
    # der Stützpunkt nennt jetzt die Sportstätte, die bleibt
    assert lies_stuetzpunkte(daten)[0]["sportstaetten"] == [SID]
    assert any("nennt „Sportplatz Musterdorf (doppelt)“ nicht mehr" in w for w in e.warnungen)
    protokoll = (daten / "entfernt.csv").read_text("utf-8")
    assert (
        f"Sportstätte;{zweite};Sportplatz Musterdorf (doppelt);Vorschlag 1: Doppelung: „Sportplatz Musterdorf“ ({SID}) bleibt"
        in protokoll
    )
    # abgerissen: mit ihren Anlagen nach daten/stillgelegt/, der Stützpunkt behält den Verweis
    from sportstaettenatlas.bestand import lies_stillgelegte

    abriss = {**AENDERUNG, "loeschen": True, "loeschgrund": "abgerissen oder aufgegeben"}
    e = uebernimm(lies_export(_export(tmp_path, [(weg, ""), (abriss, "")])), daten, _kreis)
    assert list(lies_bestand(daten)) == [] and e.stillgelegt == [SID]
    (still,) = lies_stillgelegte(daten)
    assert still["id"] == SID and len(still["anlagen"]) == 2
    assert still["betriebsstatus"] == "stillgelegt/geschlossen"
    assert lies_stuetzpunkte(daten)[0]["sportstaetten"] == [SID]
    assert "(mit 2 Sportanlagen) – nach stillgelegt/" in (daten / "entfernt.csv").read_text("utf-8")
    # ein späterer Vorschlag zu ihr: stillgelegt, nicht übernommen
    spaet = {
        **AENDERUNG,
        "sportstaette": {
            "name": "X",
            "kategorie": "Sportplatz",
            "lage": {"lon": 7.5938, "lat": 50.3512},
        },
        "geaendert": ["name"],
    }
    e = uebernimm(lies_export(_export(tmp_path, [(spaet, "")])), daten, _kreis, alle=True)
    assert f"Antwort 1: Sportstätte {SID} ist stillgelegt (stillgelegt/)" in e.warnungen
    # zugleich ändern und löschen: bleibt, mit Warnung
    daten2 = _bestand(tmp_path / "zwei")
    aendern = {
        **AENDERUNG,
        "sportstaette": {
            "name": "Neuer Name",
            "kategorie": "Sportplatz",
            "lage": {"lon": 7.5938, "lat": 50.3512},
        },
        "geaendert": ["name"],
    }
    e = uebernimm(lies_export(_export(tmp_path, [(aendern, ""), (abriss, "")])), daten2, _kreis)
    assert [st["name"] for st in lies_bestand(daten2)] == ["Neuer Name"]
    assert any("soll weg, ein anderer Vorschlag ändert sie" in w for w in e.warnungen)


def test_befund_zu_alkis(tmp_path):
    from sportstaettenatlas.bestand import befunde_pfad, lies_befunde

    daten = _bestand(tmp_path)
    keine = {
        "version": 1,
        "art": "quelle",
        "quelle": "alkis",
        "befund": "keine Sportstätte",
        "bezugspunkt": {"lat": 50.36, "lon": 7.6},
    }
    gehoert = {
        **keine,
        "befund": "gehört zu Sportstätte",
        "bezugspunkt": {"lat": 50.3513, "lon": 7.594},
        "sportstaette_id": SID,
    }
    fehlt = {**gehoert, "sportstaette_id": "99999999-9999-4999-8999-999999999999"}
    export = _export(tmp_path, [(keine, ""), (gehoert, ""), (fehlt, "")])
    e = uebernimm(lies_export(export), daten, _kreis, probe=True)
    assert [z["befund"] for _, z in e.befunde] == ["keine Sportstätte", "gehört zu Sportstätte"]
    assert any("Befund nicht übernommen" in w for w in e.warnungen)
    assert not befunde_pfad(daten, "alkis").exists()
    uebernimm(lies_export(export), daten, _kreis)
    zeilen = lies_befunde(daten, "alkis")
    assert [(z["befund"], z["sportstaette_id"], z["vorschlag"]) for z in zeilen] == [
        ("keine Sportstätte", "", "1"),
        ("gehört zu Sportstätte", SID, "2"),
    ]
    assert zeilen[0]["lat"] == 50.36
    # an den Sportstätten ändert sich nichts; mit --alle keine doppelten Zeilen
    assert [st["name"] for st in lies_bestand(daten)] == ["Sportplatz Musterdorf"]
    uebernimm(lies_export(export), daten, _kreis, alle=True)
    assert len(lies_befunde(daten, "alkis")) == 2


def test_ausnahme_fuer_schule(tmp_path):
    from sportstaettenatlas.bestand import lies_befunde

    daten = _bestand(tmp_path)
    basis = {"version": 1, "art": "quelle", "quelle": "schulen", "eintrag": "12345"}
    vorschlaege = [
        ({**basis, "befund": "nutzt Sportstätte", "sportstaette_id": SID}, ""),
        ({**basis, "befund": "Lage korrigiert", "bezugspunkt": {"lat": 50.35, "lon": 7.59}}, ""),
    ]
    e = uebernimm(lies_export(_export(tmp_path, vorschlaege)), daten, _kreis)
    assert e.titel["1"] == "quelle schulen 12345: nutzt Sportstätte → 11111111"
    zeilen = lies_befunde(daten, "schulen")
    assert [(z["schulnummer"], z["befund"], z["sportstaette_id"], z["lat"]) for z in zeilen] == [
        ("12345", "nutzt Sportstätte", SID, None),
        ("12345", "Lage korrigiert", "", 50.35),
    ]
    kopf = (daten / "abgleich" / "schulen.csv").read_text("utf-8").splitlines()[0]
    assert kopf == "datum;schulnummer;befund;sportstaette_id;lat;lon;vorschlag"


def test_vorschlag_zu_fehlender_sportstaette(tmp_path):
    """Ändern oder Löschen einer Sportstätte, die es nicht (mehr) gibt, und eine Doppelung,
    deren bleibende Sportstätte fehlt: nichts geändert, je eine Warnung."""
    daten = _bestand(tmp_path)
    fehlt = "99999999-9999-4999-8999-999999999999"
    aendern = {
        **AENDERUNG,
        "sportstaette_id": fehlt,
        "sportstaette": {
            "name": "X",
            "kategorie": "Sportplatz",
            "lage": {"lon": 7.1234, "lat": 50.1234},
        },
        "geaendert": ["name"],
    }
    weg = {
        **AENDERUNG,
        "sportstaette_id": fehlt,
        "loeschen": True,
        "loeschgrund": "abgerissen oder aufgegeben",
    }
    doppelt = {
        **AENDERUNG,
        "loeschen": True,
        "loeschgrund": "Doppelung",
        "doppelung_von": fehlt,
    }
    e = uebernimm(
        lies_export(_export(tmp_path, [(aendern, ""), (weg, ""), (doppelt, "")])), daten, _kreis
    )
    assert [st["name"] for st in lies_bestand(daten)] == ["Sportplatz Musterdorf"]
    assert e.geloescht == []
    assert sum(f"Sportstätte {fehlt} fehlt" in w for w in e.warnungen) == 2
    assert any("die bleiben soll, fehlt" in w for w in e.warnungen)


VORSCHLAG_FAELLE = json.loads(
    (Path(__file__).parent / "vorschlag_faelle.json").read_text(encoding="utf-8")
)


@pytest.mark.parametrize("fall", VORSCHLAG_FAELLE["faelle"], ids=lambda f: f["name"])
def test_vorschlag_faelle(tmp_path, fall):
    """Gemeinsame Fälle (vorschlag_faelle.json): der Vorschlag, den das Formular baut
    (test_web.py), passt zum Modell und kommt so in den Bestand."""
    assert modell.pruefe(modell.Vorschlag, fall["vorschlag"]) == []
    daten = tmp_path / "daten"
    schreibe_bestand([VORSCHLAG_FAELLE["bestand"]], daten, "RP", _kreis)
    e = uebernimm(lies_export(_export(tmp_path, [(fall["vorschlag"], "")])), daten, _kreis)
    assert e.warnungen == []
    erwartet = fall["ergebnis"]
    st = next(x for x in lies_bestand(daten) if x["name"] == erwartet["name"])
    for k, w in erwartet["sportstaette"].items():
        assert st.get(k) == w, k

    def reihe(anlagen):  # die Ablage sortiert die Anlagen selbst
        return sorted(json.dumps(a, sort_keys=True, ensure_ascii=False) for a in anlagen)

    anlagen = [{k: v for k, v in a.items() if k != "id"} for a in st["anlagen"]]
    assert reihe(anlagen) == reihe(erwartet["anlagen"])


def test_datenstand(tmp_path):
    """daten/datenstand.txt: lesen, setzen (Standard heute), Unsinn gilt als fehlend."""
    from sportstaettenatlas.bestand import setze_datenstand

    assert lies_datenstand(tmp_path) is None
    assert setze_datenstand(tmp_path, "2026-12-16") == "2026-12-16"
    assert (tmp_path / DATENSTAND).read_text("utf-8") == "2026-12-16\n"
    assert lies_datenstand(tmp_path) == "2026-12-16"
    assert setze_datenstand(tmp_path) == heute_datum()
    (tmp_path / DATENSTAND).write_text("gestern", "utf-8")
    assert lies_datenstand(tmp_path) is None
    with pytest.raises(ValueError):
        setze_datenstand(tmp_path, "16.12.2026")


def test_alte_typnamen_im_vorschlag():
    """Alte Schreibweisen der Anlagentypen (z. B. Paddleplatz) werden beim Übernehmen zum
    heutigen Typ; unbekannte Typen bleiben."""
    from sportstaettenatlas.modell import anlagen
    from sportstaettenatlas.pflege.vorschlaege import _typen_bereinigen

    assert anlagen.typ("Paddleplatz") == "Padelplatz"
    v = {
        "anlagen": [{"typ": "Paddleplatz"}, {"typ": "Eigenbau"}],
        "neue_sportstaetten": [{"anlagen": [{"typ": "Großspielfeld (ab 5.000 m²)"}]}],
    }
    _typen_bereinigen(v)
    assert [a["typ"] for a in v["anlagen"]] == ["Padelplatz", "Eigenbau"]
    assert v["neue_sportstaetten"][0]["anlagen"][0]["typ"] == "Großspielfeld"


def test_vorschlag_id_format():
    """Die ID der Sportstätte im Vorschlag muss eine UUID sein (Eingabe von außen)."""
    v = {"version": 1, "art": "aenderung", "sportstaette_id": "../../x", "anmerkung": "a"}
    assert any("sportstaette_id" in f for f in modell.pruefe(modell.Vorschlag, v))
