"""Die Befehle, wie man sie eintippt: main([...]) mit echten Optionen in einem Ordner wie dem
Repository – synthetische Daten, auch lückenhafte, ohne Netz."""

import csv
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from test_ergebnisse import _gebiete
from test_vorschlaege import AENDERUNG, _export

from sportstaettenatlas.bestand import (
    lies_bestand,
    lies_organisationen,
    lies_sportkomplexe,
    lies_stillgelegte,
    schreibe_bestand,
    schreibe_organisation,
)
from sportstaettenatlas.cli import main
from sportstaettenatlas.webseite.bauen import schreibe_webseite

S1, S2, S3, S4, S5 = (f"{str(i) * 8}-1111-4111-8111-111111111111" for i in range(1, 6))
KREIS = "07137-kreis-a"  # Name und Lage wie in _gebiete
DATEN = Path("daten")


@pytest.fixture
def ordner(tmp_path, monkeypatch):
    """daten/ mit einer vollständigen und mehreren lückenhaften Sportstätten; die
    Verwaltungsgebiete liegen schon im Zwischenspeicher."""
    monkeypatch.chdir(tmp_path)
    cache = tmp_path / "results/cache/gebiete_rp.json"
    cache.parent.mkdir(parents=True)
    cache.write_text(json.dumps(_gebiete()), "utf-8")
    platz = {
        "id": S1,
        "name": "Sportplatz Ort A",
        "kategorie": "Sportplatz",
        "adresse": {"plz": "56068", "ort": "Ort A"},
        "lage": {"lon": 7.5812, "lat": 50.3412},
        "betreiber": "TuS Ort A",
        "betreiber_typ": "Sonstiger Sportverein",
        "anlagen": [{"typ": "Großspielfeld"}],
    }
    ohne_kategorie = {"id": S2, "name": "Halle", "lage": {"lon": 7.6012, "lat": 50.3512}}
    nur_lage = {"id": S3, "lage": {"lon": 7.7012, "lat": 50.4012}, "anlagen": [{"typ": "Eigenbau"}]}
    schreibe_bestand([platz, ohne_kategorie, nur_lage], DATEN, "RP", lambda lon, lat: KREIS)
    return tmp_path


def _namen():
    return {d["id"]: d.get("name") for d in lies_bestand(DATEN)}


def _stand():
    return {str(p): p.read_bytes() for p in DATEN.rglob("*") if p.is_file()}


# --- bestand, vorschlaege, vorlage: die Optionen -----------------------------------------


def test_bestand_probe_und_modus(ordner, capsys):
    Path("t.csv").write_text(f"id;name;betreiber\n{S2};Neuer Name;SV Halle\n", "utf-8")
    vorher = _stand()
    main(["bestand", "t.csv", "--modus", "aktualisieren", "--probe"])
    assert "Probelauf: nichts geschrieben." in capsys.readouterr().out and _stand() == vorher
    main(["bestand", "t.csv"])  # Vorgabe „neu“: Vorhandenes bleibt
    assert _stand() == vorher
    main(["bestand", "t.csv", "--modus", "ergaenzen"])  # nur leere Felder
    halle = {d["id"]: d for d in lies_bestand(DATEN)}[S2]
    assert (halle["name"], halle["betreiber"]) == ("Halle", "SV Halle")
    main(["bestand", "t.csv", "--modus", "aktualisieren"])
    assert _namen()[S2] == "Neuer Name"
    with pytest.raises(SystemExit):
        main(["bestand", "t.csv", "--modus", "gibtsnicht"])
    with pytest.raises(SystemExit, match="fehlt.csv nicht gefunden"):
        main(["bestand", "fehlt.csv"])


def test_bestand_zweimal_dieselbe_tabelle_ohne_id(ordner):
    """Ohne ID bekommt eine Sportstätte eine feste ID: noch einmal eingelesen kommt nichts dazu."""
    Path("t.csv").write_text(
        "name;kategorie;lat;lon\nHalle Neu;Sporthalle;50,41;7,61\nHalle Neu;Sporthalle;50,42;7,62\n",
        "utf-8",
    )
    main(["bestand", "t.csv"])
    vorher = _stand()
    assert sorted(_namen().values(), key=str).count("Halle Neu") == 2  # andere Lage, andere ID
    main(["bestand", "t.csv"])
    main(["bestand", "t.csv", "--modus", "aktualisieren"])
    assert _stand() == vorher


def _aendern(sid, name):
    lage = {"lon": 7.6012, "lat": 50.3512}
    st = {"name": name, "kategorie": "Sporthalle", "lage": lage}
    return {**AENDERUNG, "sportstaette_id": sid, "sportstaette": st, "geaendert": ["name"]}


def test_vorschlaege_mit_optionen(ordner, capsys):
    export = str(_export(ordner, [(_aendern(S1, "Eins"), ""), (_aendern(S2, "Zwei"), "")]))
    vorher = _stand()
    main(["vorschlaege", export])  # ohne --schreiben: nur zeigen
    aus = capsys.readouterr().out
    assert aus.startswith("Probelauf") and "2× aenderung" in aus and _stand() == vorher
    main(["vorschlaege", export, "--schreiben", "--ohne-pruefung", "--nur", "2"])
    assert _namen()[S1] == "Sportplatz Ort A" and _namen()[S2] == "Zwei"
    main(["vorschlaege", export, "--schreiben", "--ohne-pruefung", "--ablehnen", "1"])
    assert "abgelehnt (nach daten/vorschlaege_abgelehnt.txt): Antwort 1" in capsys.readouterr().out
    assert _namen()[S1] == "Sportplatz Ort A"
    main(["vorschlaege", export, "--schreiben", "--ohne-pruefung"])  # beide schon entschieden
    assert _namen()[S1] == "Sportplatz Ort A"
    main(["vorschlaege", export, "--schreiben", "--ohne-pruefung", "--alle"])
    assert _namen()[S1] == "Eins"


def test_vorlage(ordner):
    main(["vorlage", "neu"])
    assert Path("neu/vorlage_sportstaetten.csv").is_file()


# --- migrieren, organisationen, einordnen, sportkomplex, pruefen -------------------------


def test_migrieren(ordner, capsys):
    (meta,) = DATEN.glob(f"RP/*/{S1}/{S1}_meta.json")
    alt = json.loads(meta.read_text("utf-8"))
    alt |= {"traeger_alt": "Stadt", "quellen": {"x": 1}, "website": "www.tus.example"}
    meta.write_text(json.dumps(alt), "utf-8")
    befehl = ["migrieren", "--umbenennen", "traeger_alt=eigentuemer", "--entfernen", "quellen"]
    vorher = _stand()
    main([*befehl, "--probe"])
    assert "1 Dateien in daten/ würden geändert" in capsys.readouterr().out and _stand() == vorher
    main(befehl)
    aus = capsys.readouterr().out
    assert "umbenannt: traeger_alt → eigentuemer in 1 Dateien" in aus
    assert "entfernt: quellen in 1 Dateien" in aus
    neu = json.loads(meta.read_text("utf-8"))
    assert neu["eigentuemer"] == "Stadt" and not {"traeger_alt", "quellen"} & set(neu)
    assert neu["website"] == "www.tus.example"  # erst mit --bereinigen
    main(["migrieren", "--bereinigen"])
    assert json.loads(meta.read_text("utf-8"))["website"] == "https://www.tus.example"
    with pytest.raises(SystemExit):
        main(["migrieren", "--umbenennen", "ohne_gleich"])
    with pytest.raises(SystemExit, match="nicht im Modell"):
        main(["migrieren", "--umbenennen", "name=gibtsnicht"])


def test_organisationen(ordner, capsys):
    main(["organisationen"])
    aus = capsys.readouterr().out
    assert "0 Organisationen im Verzeichnis" in aus and "fehlen, z. B.: tus ort a" in aus
    main(["organisationen", "--aus-bestand", "--mit-art"])
    assert "1 von 1 Namen im Bestand sind im Verzeichnis" in capsys.readouterr().out
    (tus,) = lies_organisationen(DATEN)
    assert (tus["name"], tus["typ"]) == ("TuS Ort A", "Sonstiger Sportverein")
    main(["organisationen", "--gebiete"])
    assert "3 neu, 0 ergänzt" in capsys.readouterr().out
    assert {"Kreis A", "Ortsgemeinde Ort A"} <= {o["name"] for o in lies_organisationen(DATEN)}


def test_einordnen(ordner, capsys):
    (falsch := DATEN / "RP/07999-falsch").mkdir()
    (DATEN / "RP" / KREIS / S2).rename(falsch / S2)
    (meta,) = DATEN.glob(f"RP/*/{S3}/{S3}_meta.json")
    st = json.loads(meta.read_text("utf-8")) | {"betriebsstatus": "stillgelegt/geschlossen"}
    meta.write_text(json.dumps(st), "utf-8")
    schreibe_organisation(DATEN, {"id": "o1", "name": "SV", "typ": "Sonstiger Sportverein"})
    richtig = DATEN / "organisationen/RP/sonstiger-sportverein/o1.json"
    richtig.rename(DATEN / "organisationen/o1.json")
    main(["einordnen"])
    aus = capsys.readouterr().out
    assert "1 Organisationen in den Ordner ihrer Art" in aus and richtig.is_file()
    assert "1 stillgelegte Sportstätten nach daten/stillgelegt/" in aus
    assert [d["id"] for d in lies_stillgelegte(DATEN)] == [S3]
    assert "1 Sportstätten verschoben." in aus and (DATEN / "RP" / KREIS / S2).is_dir()
    main(["einordnen"])
    assert capsys.readouterr().out == "Alle Sportstätten liegen im richtigen Kreis.\n"


def test_sportkomplex(ordner, capsys):
    def zuordnung():
        return {d["id"]: d.get("sportkomplex") for d in lies_bestand(DATEN)}

    with pytest.raises(SystemExit, match="mindestens zwei"):
        main(["sportkomplex", S1[:8], "--name", "Sportpark"])
    with pytest.raises(SystemExit, match="--name angeben"):
        main(["sportkomplex", S1[:8], S2[:8]])
    main(["sportkomplex", S1[:8], S2, "--name", "Sportpark"])
    (k,) = lies_sportkomplexe(DATEN)
    assert k["name"] == "Sportpark" and k["_ordner"] == KREIS
    assert zuordnung() == {S1: k["id"], S2: k["id"], S3: None}
    main(["sportkomplex", S3[:8], "--zu", k["id"][:8], "--name", "Sportpark Ort A"])
    assert [x["name"] for x in lies_sportkomplexe(DATEN)] == ["Sportpark Ort A"]
    main(["sportkomplex", S1[:8], "--entfernen"])
    assert "1 Sportstätten aus ihrem Sportkomplex genommen." in capsys.readouterr().out
    assert zuordnung() == {S1: None, S2: k["id"], S3: k["id"]}
    with pytest.raises(SystemExit, match="nicht gefunden"):
        main(["sportkomplex", S5[:8], "--entfernen"])


def test_pruefen(ordner, capsys):
    """Auch Einträge ohne Name, Kategorie oder Adresse brechen die Prüfung nicht ab."""
    main(["pruefen"])
    assert "3 Sportstätten, 0 Organisationen geprüft" in capsys.readouterr().out
    with (DATEN / "erzeugt/regelverstoesse.csv").open(encoding="utf-8") as f:
        zeilen = list(csv.DictReader(f))
    pflicht = {(z["datei"].split("/")[-2][0], z["meldung"]) for z in zeilen}
    assert {("2", "kategorie: fehlt"), ("3", "name: fehlt")} <= pflicht
    # eine Sportanlage ohne Typ ist ein Fehler im Aufbau: Abbruch, der die Datei nennt
    (anlage,) = [p for p in DATEN.glob(f"RP/*/{S3}/*.json") if "_meta" not in p.name]
    anlage.write_text(json.dumps({"id": anlage.stem}), "utf-8")
    with pytest.raises(SystemExit, match=f"{anlage.name}: typ fehlt"):
        main(["pruefen"])


def test_webseite_mit_lueckenhaftem_bestand(ordner):
    """Was `pruefen` nur meldet, darf auch das Bauen der Webseite nicht abbrechen."""
    schreibe_webseite(Path("docs"), bestand=list(lies_bestand(DATEN)), leaflet_laden=False)
    fc = json.loads(Path("docs/daten/bestand.geojson").read_text("utf-8"))
    p = {f["properties"]["id"]: f["properties"] for f in fc["features"]}
    assert set(p) == {S1, S2, S3}
    assert p[S3]["anlagen"][0][0] == "Eigenbau" and "anlagen" not in p[S2]


# --- alkis -------------------------------------------------------------------------------


def test_alkis(ordner, monkeypatch, capsys):
    """Der ganze Befehl mit ALKIS-Daten aus dem Zwischenspeicher: lückenhafte Sportstätten
    brechen ihn nicht ab, das Ergebnis landet in webseite/ und passt zum Bestand."""
    pytest.importorskip("geopandas")
    from test_pipeline import _gebaeude, _nutzung

    from sportstaettenatlas.abgleich.alkis import cli as alkis_cli
    from sportstaettenatlas.abgleich.alkis import vor_ort
    from sportstaettenatlas.webseite.cli import baue_ergebnisse

    nutzung, gebaeude = _nutzung(), _gebaeude()
    raw = Path("results/raw")
    raw.mkdir()
    nutzung.to_file(raw / "rp_rlp_nutzung.gpkg", driver="GPKG")
    gebaeude.to_file(raw / "rp_rlp_gebaeude.gpkg", driver="GPKG")
    monkeypatch.setattr(vor_ort, "_lies", lambda *a: None)  # kein Netz
    mitte = nutzung.geometry.representative_point().to_crs("EPSG:4326")

    def st(sid, i, **mehr):
        return {"id": sid, "lage": {"lon": mitte.iloc[i].x, "lat": mitte.iloc[i].y}, **mehr}

    shutil.rmtree(DATEN)
    weit = {"lon": 7.9012, "lat": 50.9012}
    schreibe_bestand(
        [
            st(S1, 0, name="Sportpark", kategorie="Sportplatz", anlagen=[{"typ": "Großspielfeld"}]),
            st(S2, 1),  # weder Name noch Kategorie noch Anlagen
            st(S3, 3, name="Boule", kategorie="Sportplatz", anlagen=[{"typ": "Eigenbau"}]),
            {"id": S4, "name": "weit weg", "kategorie": "Sporthalle", "lage": weit},
        ],
        DATEN,
        "RP",
        lambda lon, lat: KREIS,
    )
    main(["alkis"])
    assert "Ergebnis in webseite/abgleich/alkis/" in capsys.readouterr().out
    ziel = Path("webseite/abgleich/alkis")
    dateien = {p.name: json.loads(p.read_text("utf-8")) for p in ziel.glob("*json")}
    flaechen = [f["properties"] for f in dateien["sportstaetten.geojson"]["features"]]
    assert {p["atlas_id"] for p in flaechen if p["verifikation_stufe"] == "bestätigt"} == {S1, S2}
    assert dateien["zusammenfassung.json"]["je_gemeinde"]["071375001001"][0] == 2
    # ein zweiter Lauf findet nichts Neues
    main(["alkis"])
    aus = capsys.readouterr().out
    assert "neue Sportflächen" not in aus and "gibt es nicht mehr" not in aus
    # `seite` wendet es auf den Bestand an, ohne zu melden, dass es veraltet ist
    bestand = [{**d, "_land": "RP"} for d in lies_bestand(DATEN) if d["id"] != S4]
    baue_ergebnisse(bestand, lambda lon, lat: "071375001001", [])
    assert "ALKIS-Abgleich älter als der Bestand" not in capsys.readouterr().out
    assert alkis_cli.ZIEL.joinpath("abgleich_atlas.csv").is_file()


def test_alkis_ohne_bestand(ordner):
    with pytest.raises(SystemExit, match="Kein Datenbestand unter leer/"):
        main(["alkis", "--bestand", "leer"])


# --- die Tests selbst --------------------------------------------------------------------


@pytest.mark.parametrize(("ci", "code"), [("", 0), ("true", 1)])
def test_uebersprungene_tests_in_der_action(tmp_path, ci, code):
    """conftest.py: In der GitHub Action ist ein übersprungener Test ein Fehler."""
    shutil.copy(Path(__file__).with_name("conftest.py"), tmp_path)
    (tmp_path / "test_x.py").write_text(
        "import pytest\n\ndef test_a(): pass\n\ndef test_b(): pytest.skip('kein Chromium')\n",
        "utf-8",
    )
    lauf = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(tmp_path)],
        env={**os.environ, "CI": ci},
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert lauf.returncode == code, lauf.stdout
    assert ("darf kein Test ausfallen" in lauf.stdout) == bool(ci)
