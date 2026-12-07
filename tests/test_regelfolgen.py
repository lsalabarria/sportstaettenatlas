"""Regelverstöße vor und nach einer Übernahme von Vorschlägen – synthetische Daten."""

import hashlib

from test_vorschlaege import SID, _bestand, _export, _kreis

from sportstaettenatlas.bestand import lies_bestand, schreibe_bestand
from sportstaettenatlas.pflege.regelfolgen import regelfolgen, text, vergleiche
from sportstaettenatlas.pflege.vorschlaege import lies_export, uebernimm

S2 = "22222222-2222-4222-8222-222222222222"


def _stand(daten):
    """Prüfsumme über alle Dateien – daten/ darf sich nicht ändern."""
    h = hashlib.sha256()
    for p in sorted(daten.rglob("*")):
        if p.is_file():
            h.update(str(p.relative_to(daten)).encode() + p.read_bytes())
    return h.hexdigest()


def _folgen(tmp_path, daten, vorschlaege):
    return regelfolgen(lies_export(_export(tmp_path, vorschlaege)), daten, _kreis, None)


def _neue(f, pruefung):
    return [x for x in f.liste if x.art == "neu" and x.pruefung == pruefung]


NEU = {
    "version": 1,
    "art": "neu",
    "sportstaette": {
        "name": "Halle am Bad",
        "kategorie": "Sporthalle",
        "adresse": {"plz": "12345", "ort": "Musterdorf"},
        "lage": {"lon": 7.6012, "lat": 50.3601},
    },
    "anlagen": [{"typ": "Einfachsporthalle"}],
}


def test_neue_sportstaette_mit_falscher_plz(tmp_path):
    daten = _bestand(tmp_path)
    vorher = _stand(daten)
    f = _folgen(tmp_path, daten, [(NEU, "")])
    assert _stand(daten) == vorher  # nur in der Kopie übernommen
    (plz,) = _neue(f, "PLZ")
    assert plz.antworten == ["1"] and plz.name == "Halle am Bad"
    assert "12345" in plz.meldung
    assert f.mit_neuen() == {"1"}
    ausgabe = "\n".join(text(f))
    assert "Antwort 1 (neu „Halle am Bad“):" in ausgabe and "NEU      PLZ" in ausgabe


def test_zwei_gleiche_neue_sportstaetten_im_export(tmp_path):
    daten = _bestand(tmp_path)
    nochmal = {**NEU, "sportstaette": {**NEU["sportstaette"], "adresse": {"plz": "56068"}}}
    f = _folgen(tmp_path, daten, [(nochmal, ""), (nochmal, "")])
    doppelt = _neue(f, "Doppelung")
    assert len(doppelt) == 2  # je Sportstätte eine Meldung
    assert sorted(a for x in doppelt for a in x.antworten) == ["1", "2"]


def test_organisation_loeschen_trifft_ihre_sportstaetten(tmp_path):
    daten = _bestand(tmp_path)
    weg = {"version": 1, "art": "organisation", "organisation_id": "o1", "loeschen": True}
    f = _folgen(tmp_path, daten, [(weg, "")])
    (org,) = _neue(f, "Organisation")
    assert "„TuS Musterdorf“ steht nicht im Verzeichnis" in org.meldung
    assert org.antworten == []  # die Sportstätte hat kein Vorschlag geändert: Folge
    assert org.vermutlich == ["1"]  # nennt die gelöschte Organisation
    assert org.name == "Sportplatz Musterdorf"
    ausgabe = "\n".join(text(f))
    assert "Folgen an Stellen, die kein Vorschlag direkt geändert hat:" in ausgabe
    assert "vermutlich durch Antwort 1" in ausgabe
    assert f.ergebnis.titel["1"] == "organisation (löschen) „TuS Musterdorf“"


def test_sportkomplex_verkleinern_und_behoben(tmp_path):
    daten = _bestand(tmp_path)
    schreibe_bestand(
        [{"id": S2, "name": "Halle Musterdorf", "kategorie": "Sporthalle",
          "lage": {"lon": 7.5941, "lat": 50.3515}}],
        daten, "RP", _kreis,
    )  # fmt: skip
    komplex = {
        "version": 1,
        "art": "sportkomplex",
        "sportkomplex": {"name": "Sportzentrum Musterdorf"},
        "sportstaetten": [SID, S2],
    }
    uebernimm(lies_export(_export(tmp_path, [(komplex, "")])), daten, _kreis)
    staette = {d["id"]: d for d in lies_bestand(daten)}[SID]
    # eine Sportstätte aus dem Komplex nehmen: er hat dann nur noch eine
    angaben = {k: staette[k] for k in ("name", "kategorie", "lage")}
    heraus = {
        "version": 1,
        "art": "aenderung",
        "sportstaette_id": SID,
        "sportstaette": angaben,
        "geaendert": ["sportkomplex"],
    }
    f = _folgen(tmp_path, daten, [(komplex, ""), (heraus, "")])  # 1 ist schon übernommen
    assert not f.ergebnis.warnungen
    (klein,) = _neue(f, "Kleiner Sportkomplex")
    assert "hat 1 Sportstätte" in klein.meldung and klein.antworten == []
    assert f.mit_neuen() == set()  # Folge an anderer Stelle: blockiert keine Antwort


def test_sportstaette_loeschen_verkleinert_ihren_komplex(tmp_path):
    daten = _bestand(tmp_path)
    schreibe_bestand(
        [{"id": S2, "name": "Halle Musterdorf", "kategorie": "Sporthalle",
          "lage": {"lon": 7.5941, "lat": 50.3515}}],
        daten, "RP", _kreis,
    )  # fmt: skip
    komplex = {
        "version": 1,
        "art": "sportkomplex",
        "sportkomplex": {"name": "Sportzentrum Musterdorf"},
        "sportstaetten": [SID, S2],
    }
    uebernimm(lies_export(_export(tmp_path, [(komplex, "")])), daten, _kreis)
    weg = {
        "version": 1,
        "art": "aenderung",
        "sportstaette_id": S2,
        "loeschen": True,
        "loeschgrund": "abgerissen oder aufgegeben",
    }
    f = _folgen(tmp_path, daten, [(komplex, ""), (weg, "")])
    (klein,) = _neue(f, "Kleiner Sportkomplex")
    assert "hat 1 Sportstätte" in klein.meldung
    assert f.ergebnis.titel["2"] == "aenderung (löschen) „Halle Musterdorf“"
    assert len(list(lies_bestand(daten))) == 2  # nur in der Kopie gelöscht


def test_behoben(tmp_path):
    daten = _bestand(tmp_path)
    falsch = {**NEU, "sportstaette": {**NEU["sportstaette"], "adresse": {"plz": "12345"}}}
    uebernimm(lies_export(_export(tmp_path, [(falsch, "")])), daten, _kreis)
    (neue,) = [d for d in lies_bestand(daten) if d["id"] != SID]
    richtig = {
        "version": 1,
        "art": "aenderung",
        "sportstaette_id": neue["id"],
        "sportstaette": {
            **{k: neue[k] for k in ("name", "kategorie", "lage")},
            "adresse": {"plz": "56068"},
        },
        "geaendert": ["adresse.plz"],
    }
    f = _folgen(tmp_path, daten, [(falsch, ""), (richtig, "")])
    assert [(x.art, x.pruefung) for x in f.liste] == [("behoben", "PLZ")]
    assert "behoben: 1 (z. B. PLZ bei Halle am Bad)" in "\n".join(text(f))


def test_vergleiche_neu_behoben_geaendert():
    vorher = [
        ("a.json", "Fläche", "flaeche: 90 m², Länge × Breite ergibt aber 50 m²"),
        ("a.json", "PLZ", "adresse.plz: 1 ist keine Postleitzahl"),
        ("b.json", "Licht", "lux: angegeben, aber Flutlicht „nein“"),
    ]
    nachher = [
        ("a.json", "Fläche", "flaeche: 95 m², Länge × Breite ergibt aber 50 m²"),
        ("b.json", "Licht", "lux: angegeben, aber Flutlicht „nein“"),
        ("c.json", "PLZ", "adresse.plz: 2 ist keine Postleitzahl"),
    ]
    assert vergleiche(vorher, nachher) == [
        ("geaendert", "a.json", "Fläche", nachher[0][2], vorher[0][2]),
        ("behoben", "a.json", "PLZ", vorher[1][2], ""),
        ("neu", "c.json", "PLZ", nachher[2][2], ""),
    ]
