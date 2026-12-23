"""Import der LimeSurvey-Exporte: Einlesen (Formate, Fehler), Warnungen bei Vorschlägen, die
nicht passen, und der ganze Befehl `vorschlaege` – synthetische Daten."""

import argparse
import hashlib
import json

import pytest
from test_vorschlaege import A1, AENDERUNG, SID, _bestand, _export, _kreis

from sportstaettenatlas.bestand import lies_bestand, lies_organisationen, schreibe_bestand
from sportstaettenatlas.pflege import cli as pflege_cli
from sportstaettenatlas.pflege.vorschlaege import lies_export, uebernimm

NEU = {
    "version": 1,
    "art": "neu",
    "sportstaette": {
        "name": "Halle am Bad",
        "kategorie": "Sporthalle",
        "adresse": {"plz": "12345", "ort": "Musterdorf"},  # PLZ passt nicht zum Land
        "lage": {"lon": 7.6012, "lat": 50.3601},
    },
    "anlagen": [{"typ": "Einfachsporthalle"}],
}
NAME = {
    **AENDERUNG,
    "sportstaette": {
        "name": "Sportplatz Am Weg",
        "kategorie": "Sportplatz",
        "lage": {"lon": 7.5938, "lat": 50.3512},
    },
    "geaendert": ["name"],
}
BEFUND = {
    "version": 1,
    "art": "quelle",
    "quelle": "alkis",
    "befund": "keine Sportstätte",
    "bezugspunkt": {"lon": 7.6, "lat": 50.36},
}


def _stand(daten):
    h = hashlib.sha256()
    for p in sorted(daten.rglob("*")):
        if p.is_file():
            h.update(str(p.relative_to(daten)).encode() + p.read_bytes())
    return h.hexdigest()


# --- Einlesen ----------------------------------------------------------------------------


def test_export_leer_und_ohne_spalten(tmp_path):
    p = tmp_path / "export.csv"
    p.write_text("", encoding="utf-8")
    assert lies_export(p) == []
    p.write_text('"Antwort ID","Datum"\n"1","2026-01-01"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="Spalten „Antwort ID“ und „Vorschlag“ nicht gefunden"):
        lies_export(p)


def test_export_mit_fragecodes_semikolon_und_windows_zeichensatz(tmp_path):
    """Kopf mit Fragecodes (id, data, kommentar) statt Fragetexten, Semikolon, Excel-Zeichensatz;
    Antworten ohne Vorschlag (abgebrochen) zählen nicht, sortiert nach Antwort-ID."""
    p = tmp_path / "export.csv"
    text = (
        "id;submitdate;data;kommentar\n"
        '10;2026-01-02;"{""version"":1,""art"":""aenderung"",""sportstaette_id"":""x""}";Grüße\n'
        "9;2026-01-01;;\n"
        '2;2026-01-01;"{""version"":1,""art"":""neu""}";\n'
    )
    p.write_bytes(text.encode("cp1252"))
    antworten = lies_export(p)
    assert [a.id for a in antworten] == ["2", "10"]
    assert antworten[1].kommentar == "Grüße" and antworten[1].vorschlag["art"] == "aenderung"


def test_export_mit_kaputtem_json(tmp_path):
    p = tmp_path / "export.csv"
    p.write_text('"Antwort ID","Vorschlag"\n"7","{kein json"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="Antwort 7: Vorschlag ist kein JSON"):
        lies_export(p)


# --- Warnungen ---------------------------------------------------------------------------


def _uebernimm(tmp_path, daten, vorschlaege):
    return uebernimm(lies_export(_export(tmp_path, vorschlaege)), daten, _kreis)


def test_anlagen_die_es_nicht_gibt(tmp_path):
    """Geänderte Anlage mit unbekannter Kurz-ID: Warnung; entfernte Anlage, die es nicht (mehr)
    gibt: nichts zu tun."""
    daten = _bestand(tmp_path)
    v = {
        "version": 1,
        "art": "anlagen",
        "sportstaette_id": SID,
        "anlagen": [{"id": "cccccccc", "typ": "Kleinspielfeld"}],
        "entfernte_anlagen": ["dddddddd"],
    }
    e = _uebernimm(tmp_path, daten, [(v, "")])
    assert e.warnungen == [f"Antwort 1: Anlage cccccccc in {SID} nicht gefunden"]
    (st,) = lies_bestand(daten)
    assert sorted(a["typ"] for a in st["anlagen"]) == ["Großspielfeld", "Rundlaufbahn"]


def test_anlage_weg_die_ein_anderer_vorschlag_aendert(tmp_path):
    daten = _bestand(tmp_path)
    aendern = {
        "version": 1,
        "art": "anlagen",
        "sportstaette_id": SID,
        "anlagen": [{"id": A1[:8], "typ": "Großspielfeld", "baujahr": 2001}],
    }
    weg = {  # so baut das Formular eine reine Entfernung: anlagen leer
        "version": 1,
        "art": "anlagen",
        "sportstaette_id": SID,
        "anlagen": [],
        "entfernte_anlagen": [A1[:8]],
    }
    e = _uebernimm(tmp_path, daten, [(aendern, ""), (weg, "")])
    assert any(
        "Anlage aaaaaaaa" in w and "soll weg, ein anderer Vorschlag" in w for w in e.warnungen
    )
    (st,) = lies_bestand(daten)
    (gross,) = [a for a in st["anlagen"] if a["id"] == A1]
    assert gross["baujahr"] == 2001  # bleibt, mit der Änderung


def test_organisation_weg_die_ein_anderer_vorschlag_aendert(tmp_path):
    daten = _bestand(tmp_path)
    aendern = {
        "version": 1,
        "art": "organisation",
        "organisation_id": "o1",
        "organisation": {"name": "TuS Musterdorf", "website": "https://tus.example"},
        "geaendert": ["website"],
    }
    weg = {"version": 1, "art": "organisation", "organisation_id": "o1", "loeschen": True}
    e = _uebernimm(tmp_path, daten, [(aendern, ""), (weg, "")])
    assert any("Organisation o1 soll weg, ein anderer Vorschlag" in w for w in e.warnungen)
    (o,) = lies_organisationen(daten)
    assert o["website"] == "https://tus.example"


def test_neue_organisation_als_eigener_vorschlag(tmp_path):
    daten = _bestand(tmp_path)
    neu = {
        "version": 1,
        "art": "organisation",
        "organisation": {"name": "SV Neudorf", "typ": "Sonstiger Sportverein"},
    }
    e = _uebernimm(tmp_path, daten, [(neu, "")])
    assert e.warnungen == [] and e.uebernommen["organisation"] == 1
    assert sorted(o["name"] for o in lies_organisationen(daten)) == ["SV Neudorf", "TuS Musterdorf"]


def test_sportkomplex_und_stuetzpunkt_die_es_nicht_gibt(tmp_path):
    """Auflösen bzw. Löschen von etwas, das es nicht gibt, und ein Komplex mit einer
    Sportstätte, die fehlt: Warnungen, sonst nichts."""
    daten = _bestand(tmp_path)
    fehlt = "99999999-9999-4999-8999-999999999999"
    vorschlaege = [
        ({"version": 1, "art": "sportkomplex", "sportkomplex_id": fehlt, "loeschen": True}, ""),
        ({"version": 1, "art": "stuetzpunkt", "stuetzpunkt_id": fehlt, "loeschen": True}, ""),
        (
            {
                "version": 1,
                "art": "sportkomplex",
                "sportkomplex": {"name": "Sportzentrum"},
                "sportstaetten": [SID, fehlt],
            },
            "",
        ),
    ]
    e = _uebernimm(tmp_path, daten, vorschlaege)
    assert e.warnungen[:2] == [
        f"Antwort 1: Sportkomplex {fehlt} gibt es nicht",
        f"Antwort 2: Stützpunkt {fehlt} gibt es nicht",
    ]
    assert any(
        f"Antwort 3: Sportstätte {fehlt} fehlt (Sportkomplex Sportzentrum)" == w
        for w in e.warnungen
    )


def test_neuer_sportkomplex_beim_aendern(tmp_path):
    from sportstaettenatlas.bestand import lies_sportkomplexe, schreibe_bestand

    daten = _bestand(tmp_path)
    s2 = "22222222-2222-4222-8222-222222222222"
    halle = {
        "id": s2,
        "name": "Halle",
        "kategorie": "Sporthalle",
        "lage": {"lon": 7.5941, "lat": 50.3515},
    }
    schreibe_bestand([halle], daten, "RP", _kreis)
    v = {**NAME, "neuer_sportkomplex": {"name": "Sportzentrum"}, "sportstaetten": [s2]}
    e = _uebernimm(tmp_path, daten, [(v, "")])
    assert e.warnungen == []
    (k,) = lies_sportkomplexe(daten)
    komplex = {d["id"]: d.get("sportkomplex") for d in lies_bestand(daten)}
    assert k["name"] == "Sportzentrum" and komplex == {SID: k["id"], s2: k["id"]}


def test_aenderung_ohne_liste_der_geaenderten_felder(tmp_path):
    """Ohne `geaendert` gelten alle angegebenen Felder, die Adresse je Teil (der Rest bleibt)."""
    daten = _bestand(tmp_path)
    v = {**NAME, "sportstaette": {**NAME["sportstaette"], "adresse": {"plz": "56070"}}}
    del v["geaendert"]
    e = _uebernimm(tmp_path, daten, [(v, "")])
    assert e.warnungen == []
    (st,) = lies_bestand(daten)
    assert st["name"] == "Sportplatz Am Weg" and st["betreiber"] == "TuS Musterdorf"
    assert st["adresse"] == {"strasse": "Am Weg", "plz": "56070", "ort": "Musterdorf"}


def test_widerspruechliche_listen(tmp_path):
    """Zwei Antworten setzen dasselbe Feld verschieden: bei Listen bleibt der erste Wert, mit
    Warnung (bei Texten stehen beide da, siehe test_widerspruch_text_und_zahl)."""
    daten = _bestand(tmp_path)
    eins = {**NAME, "sportstaette": {**NAME["sportstaette"], "sportarten": ["Fußball"]}}
    zwei = {**NAME, "sportstaette": {**NAME["sportstaette"], "sportarten": ["Tennis", "Golf"]}}
    for v in (eins, zwei):
        v["geaendert"] = ["sportarten"]
    e = _uebernimm(tmp_path, daten, [(eins, ""), (zwei, "")])
    assert e.warnungen == [
        (
            "Antworten 1, 2: Sportstätte Sportplatz Musterdorf, sportarten widersprüchlich – "
            "„Fußball“ (Antwort 1) bleibt, „Tennis; Golf“ (Antwort 2) nicht eingetragen"
        )
    ]
    (st,) = lies_bestand(daten)
    assert st["sportarten"] == ["Fußball"]


def _anlage(daten, aid=A1):
    (st,) = lies_bestand(daten)
    return next(a for a in st["anlagen"] if a["id"] == aid)


def _anlage_aendern(**neu):
    """Vorschlag wie aus dem Formular: die ganze Anlage (alter Stand) mit den neuen Werten und
    in anlagen_geaendert die geänderten Felder."""
    return {
        "version": 1,
        "art": "anlagen",
        "sportstaette_id": SID,
        "anlagen": [{"id": A1[:8], "typ": "Großspielfeld", "baujahr": 1990, **neu}],
        "anlagen_geaendert": {A1[:8]: sorted(neu)},
    }


def test_anlage_nur_geaenderte_felder(tmp_path):
    """Zwei Vorschläge ändern verschiedene Felder derselben Anlage – im selben Export und in zwei
    Exporten nacheinander: beide Änderungen bleiben, kein Widerspruch."""
    eins, zwei = _anlage_aendern(baujahr=2005), _anlage_aendern(letzte_sanierung=2020)
    zwei["anlagen"][0]["baujahr"] = 1990  # Vorschlag 2 kennt die neue Angabe noch nicht
    daten = _bestand(tmp_path / "a")
    e = _uebernimm(tmp_path / "a", daten, [(eins, ""), (zwei, "")])
    assert e.warnungen == [] and e.konflikte == {}
    assert (_anlage(daten)["baujahr"], _anlage(daten)["letzte_sanierung"]) == (2005, 2020)

    daten = _bestand(tmp_path / "b")
    _uebernimm(tmp_path / "b", daten, [(eins, "")])
    (tmp_path / "b" / "zwei").mkdir()
    e = uebernimm(
        lies_export(_export(tmp_path / "b" / "zwei", [(NEU, ""), (zwei, "")])), daten, _kreis
    )
    assert (_anlage(daten)["baujahr"], _anlage(daten)["letzte_sanierung"]) == (2005, 2020)


def test_anlage_feld_leeren_und_unbekanntes_feld(tmp_path):
    """Ein genanntes Feld, das in der Anlage fehlt, wird geleert; ein unbekanntes: Warnung."""
    daten = _bestand(tmp_path)
    v = _anlage_aendern()
    del v["anlagen"][0]["baujahr"]
    v["anlagen_geaendert"] = {A1[:8]: ["baujahr", "gibtsnicht"]}
    e = _uebernimm(tmp_path, daten, [(v, "")])
    assert "baujahr" not in _anlage(daten)
    assert e.warnungen == [
        "Antwort 1: Anlage Großspielfeld aaaaaaaa (Sportplatz Musterdorf), Feld gibtsnicht unbekannt"
    ]


def test_anlage_ersetzen_behaelt_felder_ausserhalb_des_formulars(tmp_path):
    """Ohne anlagen_geaendert (alte Exporte) wird die Anlage ersetzt – Förderungen, die das
    Formular nicht kennt, bleiben aber stehen."""
    daten = _bestand(tmp_path)
    (st,) = lies_bestand(daten)
    for a in st["anlagen"]:
        if a["id"] == A1:
            a["foerderungen"] = [{"programm": "Goldener Plan", "jahr": 1995}]
    st = {k: v for k, v in st.items() if not k.startswith("_")}
    schreibe_bestand([st], daten, "RP", _kreis, modus="aktualisieren")
    assert _anlage(daten)["foerderungen"]
    v = _anlage_aendern(baujahr=2005)
    del v["anlagen_geaendert"]
    _uebernimm(tmp_path, daten, [(v, "")])
    assert _anlage(daten)["baujahr"] == 2005
    assert _anlage(daten)["foerderungen"] == [{"programm": "Goldener Plan", "jahr": 1995}]


def test_widerspruch_text_und_zahl(tmp_path):
    """Text: „a|b“; Zahl: der erste Wert bleibt (passt weiter zum Modell). Beide Antworten in
    konflikte."""
    daten = _bestand(tmp_path)
    vorschlaege = [
        (_anlage_aendern(baujahr=2001, bezeichnung="Platz A"), ""),
        (_anlage_aendern(baujahr=2003, bezeichnung="Platz B"), ""),
    ]
    e = _uebernimm(tmp_path, daten, vorschlaege)
    assert _anlage(daten)["baujahr"] == 2001
    assert _anlage(daten)["bezeichnung"] == "Platz A|Platz B"
    assert e.konflikte == {"1": {"2"}, "2": {"1"}}
    assert any(
        "„2001“ (Antwort 1) bleibt, „2003“ (Antwort 2) nicht eingetragen" in w for w in e.warnungen
    )


def test_anlagen_einer_sportstaette_die_fehlt(tmp_path):
    daten = _bestand(tmp_path)
    fehlt = "99999999-9999-4999-8999-999999999999"
    v = {
        "version": 1,
        "art": "anlagen",
        "sportstaette_id": fehlt,
        "anlagen": [{"typ": "Kleinspielfeld"}],
    }
    assert _uebernimm(tmp_path, daten, [(v, "")]).warnungen == [
        f"Antwort 1: Sportstätte {fehlt} fehlt"
    ]


# --- der Befehl `vorschlaege` ------------------------------------------------------------


@pytest.fixture
def befehl(tmp_path, monkeypatch):
    """Befehl `vorschlaege` im Ordner tmp_path (daten/ wie im Repository); ohne Gebiete."""
    monkeypatch.chdir(tmp_path)
    daten = _bestand(tmp_path)
    monkeypatch.setattr(pflege_cli, "kreis_von_bei_bedarf", lambda: _kreis)

    def keine_gebiete():
        raise SystemExit("Verwaltungsgebiete fehlen.")

    monkeypatch.setattr(pflege_cli, "lade_gebiete", keine_gebiete)

    def laufe(vorschlaege, **optionen):
        args = {
            "schreiben": True,
            "alle": False,
            "ohne_neue_verstoesse": False,
            "ohne_pruefung": False,
        }
        export = _export(tmp_path, vorschlaege)
        pflege_cli.cmd_vorschlaege(argparse.Namespace(export=str(export), **{**args, **optionen}))

    return daten, laufe


def test_befehl_probe(befehl, capsys):
    daten, laufe = befehl
    vorher = _stand(daten)
    laufe([(NEU, ""), (NAME, "bitte prüfen"), (BEFUND, "")], schreiben=False)
    aus = capsys.readouterr().out
    assert _stand(daten) == vorher
    assert "Verwaltungsgebiete fehlen. Ort, Lage im Land, Eigentum und Kreis-Ordner" in aus
    assert aus.startswith("Probelauf: zeigt, was sich ändern würde – daten/ bleibt")
    assert "3 Antworten im Export; würden übernommen: 1× neu, 1× aenderung, 1× quelle" in aus
    assert "neue Sportstätte: " in aus
    assert "Befund alkis: keine Sportstätte (bei 50.36, 7.6)" in aus
    assert "Kommentar zu Antwort 2: bitte prüfen" in aus
    assert "Regelverstöße durch die Übernahme:" in aus
    assert (
        "Probelauf: nichts geschrieben. Übernehmen mit: uv run sportstaettenatlas vorschlaege "
        in aus
    )
    assert aus.rstrip().endswith(".csv --schreiben")


def test_befehl_ohne_neue_verstoesse(befehl, capsys):
    """Antwort 1 (PLZ passt nicht) bleibt zurück, Antwort 2 kommt in den Bestand; ein zweiter
    Lauf überspringt Antwort 2."""
    daten, laufe = befehl
    laufe([(NEU, ""), (NAME, "")], ohne_neue_verstoesse=True)
    aus = capsys.readouterr().out
    assert "übernommen: 1× aenderung" in aus
    assert "Nicht übernommen (neue Regelverstöße, --ohne-neue-verstoesse): Antwort 1" in aus
    assert [d["name"] for d in lies_bestand(daten)] == ["Sportplatz Am Weg"]
    laufe([(NEU, ""), (NAME, "")], ohne_pruefung=True)
    aus = capsys.readouterr().out
    assert "übernommen: 1× neu" in aus and "1 übersprungen" in aus
    assert "Regelverstöße durch" not in aus  # ohne Prüfung
    assert sorted(d["name"] for d in lies_bestand(daten)) == ["Halle am Bad", "Sportplatz Am Weg"]


def test_befehl_warnungen_und_kaputter_export(befehl, capsys, tmp_path):
    _, laufe = befehl
    laufe([({"version": 1, "art": "aenderung"}, "")], ohne_pruefung=True)
    assert "WARNUNG: Antwort 1: passt nicht zum Modell" in capsys.readouterr().out
    kaputt = tmp_path / "kaputt.csv"
    kaputt.write_text('"Antwort ID","Vorschlag"\n"1","{"\n', encoding="utf-8")
    args = argparse.Namespace(
        export=str(kaputt),
        schreiben=True,
        alle=False,
        ohne_neue_verstoesse=False,
        ohne_pruefung=True,
    )
    with pytest.raises(SystemExit, match="kein JSON"):
        pflege_cli.cmd_vorschlaege(args)


def test_befehl_loeschen(befehl, capsys):
    daten, laufe = befehl
    weg = {**AENDERUNG, "loeschen": True, "loeschgrund": "abgerissen oder aufgegeben"}
    laufe([(weg, "")])
    aus = capsys.readouterr().out
    assert aus.startswith("Übernehmen: schreibt nach daten/.")
    assert (
        "  stillgelegt (nach daten/stillgelegt/): Sportstätte „Sportplatz Musterdorf“ (11111111) – abgerissen"
        in aus
    )
    assert "Geschrieben nach daten/. Prüfen mit `git status` und `git diff`" in aus
    assert list(lies_bestand(daten)) == []
    assert (daten / "stillgelegt" / "RP").is_dir()


def test_befehl_karte_nur_neue(befehl, tmp_path, monkeypatch):
    """--karte zeigt nur, was übernommen würde: schon übernommene Antworten fehlen."""
    from sportstaettenatlas.pflege import vorschlag_karte

    monkeypatch.setattr(vorschlag_karte, "_leaflet_bereit", lambda ziel: False)  # kein Netz im Test
    _, laufe = befehl
    karte = tmp_path / "karte.html"
    laufe([(NEU, "")], ohne_pruefung=True)  # Antwort 1 übernehmen
    laufe(  # erneut: Antwort 1 ist schon drin, Antwort 2 (NAME) ist neu
        [(NEU, ""), (NAME, "")],
        ohne_pruefung=True,
        karte=str(karte),
        seite_url="https://x",
        nicht_oeffnen=True,
    )
    roh = json.loads(karte.read_text("utf-8").split("const DATEN = ", 1)[1].split(";\n", 1)[0])
    assert {e["antwort"] for e in roh} == {"2"}


def test_befehl_ablehnen(befehl):
    """--ablehnen legt die Antwort nach vorschlaege_abgelehnt.txt und übernimmt sie nicht; beim
    nächsten Lauf wird sie übersprungen."""
    daten, laufe = befehl
    laufe([(NEU, ""), (NAME, "")], ohne_pruefung=True, ablehnen=["1"])  # 1 ablehnen, 2 übernehmen
    assert (daten / "vorschlaege_abgelehnt.txt").read_text("utf-8").split() == ["1"]
    assert (daten / "vorschlaege_uebernommen.txt").read_text("utf-8").split() == ["2"]
    # erneut derselbe Export: beide schon entschieden → nichts mehr zu tun
    from sportstaettenatlas.pflege.vorschlaege import lies_export, uebernimm

    e = uebernimm(
        lies_export(_export(daten.parent, [(NEU, ""), (NAME, "")])), daten, _kreis, probe=True
    )
    assert sum(e.uebernommen.values()) == 0
    assert e.uebersprungen == 2


def test_befehl_datenstand(befehl, capsys):
    """Übernehmen oder Ablehnen setzt das letzte Datenupdate auf heute; ein Lauf, der nichts
    entscheidet (alles schon erledigt, oder Probelauf), lässt es stehen."""
    from sportstaettenatlas.bestand import heute_datum, lies_datenstand, setze_datenstand

    daten, laufe = befehl
    setze_datenstand(daten, "2026-12-16")
    laufe([(NEU, "")], ohne_pruefung=True, schreiben=False)  # Probelauf
    assert lies_datenstand(daten) == "2026-12-16"
    laufe([(NEU, "")], ohne_pruefung=True, ablehnen=["1"])  # nur abgelehnt
    heute = heute_datum()
    assert lies_datenstand(daten) == heute
    assert f"Letztes Datenupdate auf der Webseite: {heute}" in capsys.readouterr().out
    setze_datenstand(daten, "2026-12-16")
    laufe([(NEU, "")], ohne_pruefung=True)  # schon abgelehnt: nichts zu tun
    assert lies_datenstand(daten) == "2026-12-16"
    laufe([(NEU, ""), (NAME, "")], ohne_pruefung=True)  # Antwort 2 übernommen
    assert lies_datenstand(daten) == heute


def test_befehl_nur(befehl):
    """--nur übernimmt nur die genannten Antworten."""
    daten, laufe = befehl
    laufe([(NEU, ""), (NAME, "")], ohne_pruefung=True, nur=["2"])  # nur Antwort 2
    assert (daten / "vorschlaege_uebernommen.txt").read_text("utf-8").split() == ["2"]


def test_befehl_karte_mit_befund(befehl, tmp_path, monkeypatch):
    """ALKIS-Befunde (art quelle) kommen auch auf die Karte."""
    from sportstaettenatlas.pflege import vorschlag_karte

    monkeypatch.setattr(vorschlag_karte, "_leaflet_bereit", lambda ziel: False)
    _, laufe = befehl
    karte = tmp_path / "karte.html"
    laufe([(BEFUND, "")], ohne_pruefung=True, karte=str(karte), nicht_oeffnen=True)
    roh = json.loads(karte.read_text("utf-8").split("const DATEN = ", 1)[1].split(";\n", 1)[0])
    assert [e["art"] for e in roh] == ["befund"]
    assert roh[0]["lat"] == 50.36 and roh[0]["link"] == ""
