"""Stillgelegte und abgerissene Sportstätten: daten/stillgelegt/ (einordnen, entfernen, Vorschläge,
Prüfungen) – synthetische Daten."""

import json

from test_entfernen import A2, K1, S1, S2, _csv, _daten
from test_vorschlaege import AENDERUNG, SID, _bestand, _export, _kreis

from sportstaettenatlas.bestand import (
    STILLGELEGT,
    lies_bestand,
    lies_organisationen,
    lies_stillgelegte,
    stillgelegte_einordnen,
    stillgelegte_ordner,
)
from sportstaettenatlas.bestand.pruefung import pruefe
from sportstaettenatlas.pflege import entfernen
from sportstaettenatlas.pflege.vorschlaege import lies_export, uebernimm


def _status(ordner, sid, status):
    meta = ordner / f"{sid}_meta.json"
    d = json.loads(meta.read_text("utf-8"))
    d["betriebsstatus"] = status
    meta.write_text(json.dumps(d, ensure_ascii=False), "utf-8")


def test_einordnen_hin_und_zurueck(tmp_path):
    daten = _daten(tmp_path)
    kreis = daten / "RP" / "07111-koblenz"
    _status(kreis / S2, S2, "stillgelegt/geschlossen")
    assert stillgelegte_einordnen(daten) == ([S2], [])
    assert [st["id"] for st in lies_bestand(daten)] == [S1]
    (st,) = lies_stillgelegte(daten)
    assert st["id"] == S2 and st["anlagen"][0]["id"] == A2 and st["_ordner"] == "07111-koblenz"
    assert stillgelegte_ordner(daten)[S2] == daten / STILLGELEGT / "RP" / "07111-koblenz" / S2
    # wieder in Betrieb: zurück an dieselbe Stelle
    _status(stillgelegte_ordner(daten)[S2], S2, "in Betrieb")
    assert stillgelegte_einordnen(daten) == ([], [S2])
    assert sorted(st["id"] for st in lies_bestand(daten)) == [S1, S2]
    assert lies_stillgelegte(daten) == [] and not (daten / STILLGELEGT).exists()


def test_entfernen_mit_grund_abgerissen(tmp_path):
    daten = _daten(tmp_path)
    tabelle = tmp_path / "weg.csv"
    with tabelle.open("w", encoding="utf-8") as f:
        f.write("Art;ID;Begründung;Grund\n")
        f.write(
            f"Sportstätte;{S2[:8]};2025 abgerissen;abgerissen\n"
        )  # Anlage und Stützpunkt zeigen drauf
        f.write(f"Sportstätte;{S1[:8]};gibt es;vielleicht\n")
    probe = entfernen.entferne(entfernen.lies(tabelle), daten, probe=True)
    assert probe.stillgelegt == [S2] and len(list(lies_bestand(daten))) == 2
    e = entfernen.entferne(entfernen.lies(tabelle), daten)
    assert e.stillgelegt == [S2]
    assert e.warnungen == ["Zeile 3: unbekannter Grund „vielleicht“ (übersprungen)"]
    assert [st["id"] for st in lies_bestand(daten)] == [S1]
    (st,) = lies_stillgelegte(daten)
    assert st["betriebsstatus"] == "stillgelegt/geschlossen" and len(st["anlagen"]) == 1
    protokoll = (daten / "entfernt.csv").read_text("utf-8")
    assert "abgerissen oder aufgegeben: 2025 abgerissen – nach stillgelegt/" in protokoll
    # ohne Spalte grund wie bisher: noch verwendet → übersprungen
    e = entfernen.entferne(
        entfernen.lies(_csv(tmp_path / "alt.csv", [["Sportstätte", S1, "weg"]])), daten
    )
    assert e.entfernt == [] and "noch verwendet" in e.warnungen[0]


def test_pruefungen_verweise_und_status(tmp_path):
    daten = _daten(tmp_path)
    kreis = daten / "RP" / "07111-koblenz"
    _status(kreis / S2, S2, "stillgelegt/geschlossen")
    bestand = list(lies_bestand(daten))
    orgs = lies_organisationen(daten)
    meldungen = pruefe(bestand, orgs, None, daten)
    still = [(d.rsplit("/", 1)[-1], m) for d, p, m in meldungen if p == "Stillgelegt im Bestand"]
    assert still == [
        (
            f"{S2}_meta.json",
            "betriebsstatus: stillgelegt/geschlossen – gehört nach daten/stillgelegt/ (einordnen)",
        )
    ]
    stillgelegte_einordnen(daten)
    meldungen = pruefe(list(lies_bestand(daten)), orgs, None, daten)
    verweise = {
        (d.rsplit("/", 1)[-1], m)
        for d, p, m in meldungen
        if p == "Verweis auf stillgelegte Sportstätte"
    }
    assert verweise == {
        (
            "sp1.json",
            f"sportstaetten: „Sportplatz Berg (Halle)“ ({S2}) ist stillgelegt – aus dem Stützpunkt nehmen",
        ),
        (
            f"{K1}.json",
            f"Sportstätte „Sportplatz Berg (Halle)“ ({S2}) ist stillgelegt, gehört aber noch dazu – "
            + f"herausnehmen: sportkomplex --entfernen {S2[:8]}",
        ),
    }
    assert not [m for _, p, m in meldungen if p == "Stützpunkt-Verweis"]


def test_vorschlag_betriebsstatus_stillgelegt(tmp_path):
    daten = _bestand(tmp_path)
    v = {
        **AENDERUNG,
        "sportstaette": {
            "name": "Sportplatz Musterdorf",
            "kategorie": "Sportplatz",
            "lage": {"lon": 7.5938, "lat": 50.3512},
            "betriebsstatus": "stillgelegt/geschlossen",
        },
        "geaendert": ["betriebsstatus"],
    }
    e = uebernimm(lies_export(_export(tmp_path, [(v, "")])), daten, _kreis)
    assert e.stillgelegt == [SID] and list(lies_bestand(daten)) == []
    assert lies_stillgelegte(daten)[0]["id"] == SID


def test_jahr_der_stilllegung(tmp_path):
    from sportstaettenatlas import modell
    from sportstaettenatlas.modell.hinweise import finde_hinweise

    # Vorschlag: Jahr nur beim Grund „abgerissen oder aufgegeben“
    weg = {**AENDERUNG, "loeschen": True, "loeschgrund": "abgerissen oder aufgegeben"}
    assert modell.pruefe(modell.Vorschlag, {**weg, "stillgelegt_seit": 2019}) == []
    falsch = {
        **weg,
        "loeschgrund": "nie vorhanden oder falsch eingetragen",
        "stillgelegt_seit": 2019,
    }
    assert modell.pruefe(modell.Vorschlag, falsch)
    daten = _bestand(tmp_path)
    uebernimm(
        lies_export(_export(tmp_path, [({**weg, "stillgelegt_seit": 2019}, "")])), daten, _kreis
    )
    (st,) = lies_stillgelegte(daten)
    assert (st["betriebsstatus"], st["stillgelegt_seit"]) == ("stillgelegt/geschlossen", 2019)
    assert "abgerissen oder aufgegeben, seit 2019" in (daten / "entfernt.csv").read_text("utf-8")
    # Tabelle zum Entfernen: Spalte jahr
    daten = _daten(tmp_path / "b")
    tabelle = tmp_path / "weg.csv"
    tabelle.write_text(
        "Art;ID;Begründung;Grund;Jahr\n"
        f"Sportstätte;{S1[:8]};Doppelung;Doppelung;2020\n"
        f"Sportstätte;{S2[:8]};Neubau nebenan;abgerissen;2024\n",
        encoding="utf-8",
    )
    e = entfernen.entferne(entfernen.lies(tabelle), daten)
    assert e.stillgelegt == [S2] and "nur als Jahreszahl beim Grund „abgerissen“" in e.warnungen[0]
    assert lies_stillgelegte(daten)[0]["stillgelegt_seit"] == 2024
    # Regeln: nur bei Betriebsstatus „stillgelegt/geschlossen“, nicht vor dem Baujahr
    p = {
        "name": "x",
        "kategorie": "Sportplatz",
        "stillgelegt_seit": 2020,
        "anlagen": [{"typ": "Großspielfeld"}],
    }
    regeln = lambda d: sorted(r for r, _ in finde_hinweise(modell.Sportstaette, d, {}))
    assert regeln(p) == ["Betriebsstatus"]
    assert regeln({**p, "betriebsstatus": "in Betrieb"}) == ["Betriebsstatus"]
    assert regeln({**p, "betriebsstatus": "stillgelegt/geschlossen", "baujahr": 2021}) == [
        "Stilllegung"
    ]
    assert regeln({**p, "betriebsstatus": "stillgelegt/geschlossen", "baujahr": 1970}) == []
