"""Ergebnisse von Datenabgleich und Analysen auf dem Weg zur Webseite: was die Befehle der
Quellen in webseite/ speichern, was `seite` daraus bei jedem Lauf neu rechnet (auf_seite, auch
ohne die Quellen wie in CI), Regelverstöße, Zwischenspeicher der Lagen – synthetische Daten,
ohne Netz."""

import argparse
import functools
import json

import pytest

from sportstaettenatlas.abgleich.alkis import cli as alkis_cli
from sportstaettenatlas.abgleich.schulen import cli as schulen_cli
from sportstaettenatlas.abgleich.schulen import lage
from sportstaettenatlas.analysen import versorgung
from sportstaettenatlas.bestand import ergaenze_befunde, schreibe_bestand
from sportstaettenatlas.bestand.ergebnisse import lade_ergebnisse, speichere_ergebnis
from sportstaettenatlas.webseite import bauen
from sportstaettenatlas.webseite import cli as seite_cli

SID = "11111111-1111-4111-8111-111111111111"
GEMEINDE = "071375001001"


def _lies(pfad):
    return json.loads(pfad.read_text(encoding="utf-8"))


def _gebiete():
    """Ein Kreis, eine Verbandsgemeinde, eine Gemeinde (Rechteck 7–8 °O, 50–51 °N)."""

    def fc(ars, name, bez):
        ring = [[7.0, 50.0], [8.0, 50.0], [8.0, 51.0], [7.0, 51.0], [7.0, 50.0]]
        return {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {"ars": ars, "name": name, "bez": bez},
                    "geometry": {"type": "Polygon", "coordinates": [ring]},
                }
            ],
        }

    return {
        "kreis": fc("071370000000", "Kreis A", "Landkreis"),
        "vg": fc("071375001000", "VG A", "Verbandsgemeinde"),
        "gemeinde": fc(GEMEINDE, "Ort A", "Ortsgemeinde"),
    }


def _ars(lon, lat):
    return GEMEINDE if 7 <= lon <= 8 and 50 <= lat <= 51 else None


def _schule(nr, lat, lon, **x):
    return {
        "schulnummer": nr,
        "name": f"Schule {nr}",
        "schulart": "GS",
        "strasse": f"Weg {nr}",
        "plz": "56000",
        "ort": "Ort A",
        "url": "",
        "lat": lat,
        "lon": lon,
        "lage_quelle": "Adresse" if lat is not None else "",
        **x,
    }


def _bestand(daten):
    st = {
        "id": SID,
        "name": "Sporthalle Ort A",
        "kategorie": "Sporthalle",
        "lage": {"lon": 7.5001, "lat": 50.5001},
        "anlagen": [{"id": "a1", "typ": "Einfachsporthalle"}],
    }
    schreibe_bestand([st], daten, "RP", lambda lon, lat: "07137-kreis-a")


def _gespeichert(webseite):
    """Was nach einem früheren `seite` mit den Quellen im Git steht."""
    speichere_ergebnis(
        "abgleich",
        "schulen",
        "Schulen",
        {
            "lagen.json": [
                _schule("1", 50.501, 7.5),  # 111 m von der Halle
                _schule("2", 50.9, 7.9),  # weit weg
                _schule("3", None, None),
            ]
        },
        {"lagen.json": "Schulen mit Lage"},
        "Schulen: Quelle",
        webseite,
    )
    alkis = {
        "sportstaetten.geojson": {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [7.8, 50.8]},
                    "properties": {"sportstaette_id": "alkis-1", "lat": 50.8, "lon": 7.8},
                }
            ],
        }
    }
    speichere_ergebnis("abgleich", "alkis", "ALKIS-Abgleich", alkis, {}, "ALKIS: Q", webseite)
    ew = {"abruf": "2026-01-15", "kreise": {"07137": {"name": "Kreis A", "ewz": 20000}}}
    speichere_ergebnis(
        "analysen", "versorgung", "Versorgung je Kreis", {"einwohner.json": ew}, {}, "EW", webseite
    )


@pytest.fixture
def im_ordner(tmp_path, monkeypatch):
    """Arbeitsordner wie das Repository: daten/, webseite/, results/ relativ."""
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_seite_rechnet_ohne_quellen_neu(im_ordner, capsys):
    """Wie in CI: kein results/ – gespeichert bleibt, was da ist; Abgleich mit dem Bestand,
    Befunde und Ausnahmen, Versorgung und Regelverstöße kommen aus dem aktuellen Stand."""
    daten, webseite = im_ordner / "daten", im_ordner / "webseite"
    _bestand(daten)
    _gespeichert(webseite)
    vorher = sorted(p.name for p in (webseite / "abgleich/schulen").iterdir())
    ergaenze_befunde(
        daten,
        "schulen",
        [
            {
                "datum": "2026-02-01",
                "schulnummer": "2",
                "befund": "keine eigene Sportstätte",
                "sportstaette_id": "",
                "lat": None,
                "lon": None,
                "vorschlag": "",
            }
        ],
    )
    ergaenze_befunde(
        daten,
        "alkis",
        [
            {
                "datum": "2026-02-01",
                "befund": "keine Sportstätte",
                "lat": 50.8,
                "lon": 7.8001,
                "sportstaette_id": "",
                "vorschlag": "",
            }
        ],
    )
    bestand = [{**st, "_land": "RP"} for st in _staetten(daten)]
    regeln = [("daten/RP/x.json", "Platz", "PLZ", "plz: fehlt")]
    abgleich, analysen, vermerke = seite_cli.baue_ergebnisse(bestand, _ars, regeln)
    # nichts neu gespeichert
    assert sorted(p.name for p in (webseite / "abgleich/schulen").iterdir()) == vorher
    titel, inhalte, texte = abgleich["schulen"]
    assert titel == "Schulen" and sorted(inhalte) == sorted(texte) == sorted(schulen_cli.DATEIEN)
    status = {
        f["properties"]["schulnummer"]: f["properties"]["status"]
        for f in inhalte["schulen.geojson"]["features"]
    }
    assert status == {"1": "nah", "2": "ausnahme", "3": "ohne_lage"}
    alkis = abgleich["alkis"][1]["sportstaetten.geojson"]["features"][0]["properties"]
    assert alkis["befund"] == "keine Sportstätte"
    kreise = analysen["versorgung"][1]["kreise.json"]
    assert kreise["land"]["sportstaetten"] == 1 and kreise["kreise"][0]["einwohner"] == 20000
    assert "einwohner.json" not in analysen["versorgung"][1]
    r = abgleich["regeln"][1]["regelverstoesse.json"]
    assert [v["pruefung"] for v in r["verstoesse"]] == ["PLZ"]
    assert vermerke == ["ALKIS: Q", "Schulen: Quelle", "EW"]
    assert "Schulen: 1 Sporthalle im Umkreis" in capsys.readouterr().out


def _staetten(daten):
    from sportstaettenatlas.bestand import lies_bestand

    return list(lies_bestand(daten))


def test_seite_ohne_gespeichertes_ergebnis(im_ordner, capsys):
    """Fehlt ein Ergebnis, nennt das Log den Befehl, der es erzeugt; seite schreibt nichts."""
    abgleich, analysen, vermerke = seite_cli.baue_ergebnisse([], _ars, [])
    assert list(abgleich) == ["regeln"] and analysen == {} and vermerke == []
    aus = capsys.readouterr().out
    for befehl in ("alkis", "schulen", "einwohner"):
        assert f"uv run sportstaettenatlas {befehl}" in aus
    assert list(im_ordner.iterdir()) == []


def test_befehl_schulen_und_seite(im_ordner, monkeypatch):
    """`schulen` liest den Export, bestimmt die Lage und speichert die Schulen mit Lage in
    webseite/; `seite` gleicht sie mit dem Bestand ab."""
    export = im_ordner / "results/raw/schulen/export.csv"
    export.parent.mkdir(parents=True)
    kopf = "Schulart;Schulnummer;Name;Straße;PLZ;Ort;Telefon;URL\n".encode()
    zeilen = (
        'GS;10001;"Grundschule A";"Am Weg 1";56000;Ort A;0000 000;\n'
        'GY;10002;"Gymnasium B";"Nirgends 9";56000;Ort A;0000 001;https://example.org\n'
    ).encode("cp1252")
    export.write_bytes(kopf + zeilen)

    def abfrage(params):
        return [{"lat": "50.5005", "lon": "7.5"}] if params.get("street") == "Am Weg 1" else []

    finde = lage.finde_lagen
    monkeypatch.setattr(
        lage,
        "finde_lagen",
        lambda *a, **k: finde(*a, **{**k, "abfrage": abfrage, "pause": 0, "fortschritt": False}),
    )
    schulen_cli.cmd_schulen(argparse.Namespace(export=None, neu=False, fehlende=False))
    ohne = (im_ordner / "results/out/schulen_ohne_lage.csv").read_text("utf-8")
    assert "Gymnasium B" in ohne and "0000" not in ohne  # nie die Telefonnummer
    gespeichert = im_ordner / "webseite/abgleich/schulen/lagen.json"
    assert "0000" not in gespeichert.read_text("utf-8")
    schulen = _lies(gespeichert)
    assert schulen[0]["lat"] == 50.5005 and schulen[0]["lage_quelle"] == "Adresse"
    assert schulen[1]["lat"] is None and schulen[1]["url"] == "https://example.org"
    _bestand(im_ordner / "daten")
    abgleich, _, _ = seite_cli.baue_ergebnisse(_staetten(im_ordner / "daten"), _ars, [])
    kopf = _lies(im_ordner / "webseite/abgleich/schulen/ergebnis.json")
    assert "bildung.rlp.de" in kopf["quellenvermerk"]
    props = [f["properties"] for f in abgleich["schulen"][1]["schulen.geojson"]["features"]]
    assert [(p["schulnummer"], p["status"]) for p in props] == [
        ("10001", "nah"),
        ("10002", "ohne_lage"),
    ]
    assert props[0]["naechste"][0]["id"] == SID and props[0]["naechste_halle"]["id"] == SID


def test_versorgung_speichert_einwohner(im_ordner):
    ziel = versorgung.speichere({"abruf": "2027-02-01", "kreise": {}})
    assert ziel.resolve() == im_ordner / "webseite/analysen/versorgung"
    kopf = _lies(ziel / "ergebnis.json")
    assert list(kopf["dateien"]) == ["einwohner.json"] and "2027" in kopf["quellenvermerk"]


def test_cmd_seite(im_ordner, monkeypatch):
    """Der ganze Befehl `seite` mit Bestand, Gebieten und gespeicherten Ergebnissen."""
    _bestand(im_ordner / "daten")
    _gespeichert(im_ordner / "webseite")
    monkeypatch.setattr(seite_cli, "lade_gebiete", _gebiete)
    monkeypatch.setattr(
        bauen, "schreibe_webseite", functools.partial(bauen.schreibe_webseite, leaflet_laden=False)
    )
    vorher = sorted(str(p.relative_to(im_ordner)) for p in im_ordner.rglob("*"))
    seite_cli.cmd_seite(argparse.Namespace(vorschau=False))
    nachher = sorted(str(p.relative_to(im_ordner)) for p in im_ordner.rglob("*"))
    neu = [p for p in nachher if p not in vorher]
    assert neu and all(p.startswith("docs") for p in neu)  # nur docs/
    daten = im_ordner / "docs/daten"
    namen = [e["name"] for e in _lies(daten / "abgleich/index.json")["abgleich"]]
    assert sorted(namen) == ["alkis", "regeln", "schulen"]
    assert (daten / "abgleich/schulen/schulen.geojson").exists()
    assert not (daten / "abgleich/schulen/lagen.json").exists()  # nur in webseite/
    assert (daten / "analysen/versorgung/kreise.json").exists()
    assert not (im_ordner / "daten/erzeugt").exists()  # schreiben `modell` und `pruefen`


def test_regelverstoesse_datei(im_ordner, monkeypatch, capsys):
    """`pruefen` schreibt die Liste (für den Verlauf auch ohne Verstöße, mit Kopfzeile);
    `seite` prüft nur."""
    from sportstaettenatlas.bestand import cli as bestand_cli

    datei = im_ordner / "daten" / bestand_cli.REGELVERSTOESSE
    verstoss = [("daten/RP/a.json", "name: fehlt")]
    zeilen = bestand_cli.pruefe_und_melde([], [], verstoss, _gebiete())
    assert zeilen == [("daten/RP/a.json", "", "Datenmodell", "name: fehlt")]
    assert not datei.exists()
    _bestand(im_ordner / "daten")
    monkeypatch.setattr(bestand_cli, "lade_gebiete", _gebiete)
    bestand_cli.cmd_pruefen(argparse.Namespace())
    assert datei.read_text("utf-8").splitlines() == ["datei,name,pruefung,meldung"]
    assert "0 Auffälligkeiten – Liste: daten/erzeugt/regelverstoesse.csv" in capsys.readouterr().out
    bestand_cli.pruefe_und_melde([], [], verstoss, _gebiete(), datei)
    assert datei.read_text("utf-8").splitlines()[1] == "daten/RP/a.json,,Datenmodell,name: fehlt"


def test_lade_ergebnisse_ohne_kopf(tmp_path):
    (tmp_path / "halb").mkdir()  # z. B. abgebrochen: ohne ergebnis.json
    (tmp_path / "halb" / "x.json").write_text("{}", "utf-8")
    assert lade_ergebnisse(".", tmp_path) == ({}, [])


def test_alkis_neue_flaechen(im_ordner, capsys):
    def fc(*punkte):
        return {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": None,
                    "properties": {"sportstaette_id": f"a{i}", "name": "F", "lat": la, "lon": lo},
                }
                for i, (la, lo) in enumerate(punkte)
            ],
        }

    liste = im_ordner / "results/out/alkis_neu.csv"
    befund = {"befund": "keine Sportstätte", "datum": "2026-01-01", "lat": 50.2, "lon": 7.2}
    alkis_cli.vergleiche(fc((50.0, 7.0), (50.1, 7.1)), fc((50.0, 7.0), (50.2, 7.2)), [befund])
    assert liste.read_text("utf-8").splitlines() == [
        "sportstaette_id;name;typ;lat;lon;verifikation_stufe",
        "a1;F;;50.2;7.2;",
    ]
    aus = capsys.readouterr().out
    assert "1 neue Sportflächen" in aus and "1 Sportflächen des letzten" in aus
    assert "WARNUNG" in aus
    alkis_cli.vergleiche(fc((50.0, 7.0)), fc((50.0, 7.0)), [])
    assert not liste.exists()  # nichts Neues: keine alte Liste


def test_alkis_ohne_quellenvermerk(im_ordner):
    out = im_ordner / "results/out"
    out.mkdir(parents=True)
    with pytest.raises(SystemExit, match="QUELLENVERMERK"):
        alkis_cli.speichere()


# --- Lage der Schulen: Zwischenspeicher ---------------------------------------------------


def _schulen(n):
    return [_schule(str(i), None, None, name=f"S{i}") for i in range(n)]


def test_lage_neu_mit_abbruch_behaelt_zwischenspeicher(tmp_path):
    schulen = _schulen(5)
    cache = tmp_path / "lage.json"
    alt = {lage.schluessel(s): {"lat": 1.0, "lon": 2.0, "lage_quelle": "Adresse"} for s in schulen}
    cache.write_text(json.dumps(alt), "utf-8")
    antworten = iter([[{"lat": "50", "lon": "7"}]])

    def abfrage(params):
        try:
            return next(antworten)
        except StopIteration:
            raise lage.Voruebergehend("HTTP 503") from None

    l = lage.finde_lagen(schulen, cache, abfrage, pause=0, neu=True, melde=lambda _: None)
    erste = lage.schluessel(schulen[0])
    assert l[erste]["lat"] == 50.0  # neu gefragt
    assert all(l[lage.schluessel(s)]["lat"] == 1.0 for s in schulen[1:])  # Abbruch: die alten
    assert json.loads(cache.read_text("utf-8")) == {**alt, erste: l[erste]}


def test_lage_fehlende_erneut(tmp_path):
    schulen = _schulen(3)
    cache = tmp_path / "lage.json"
    gefunden = {"lat": 1.0, "lon": 2.0, "lage_quelle": "Adresse"}
    k = [lage.schluessel(s) for s in schulen]
    cache.write_text(json.dumps({k[0]: gefunden, k[1]: None}), "utf-8")
    gefragt = []

    def abfrage(params):
        gefragt.append(params.get("street") or params.get("q"))
        return [{"lat": "50", "lon": "7"}]

    l = lage.finde_lagen(schulen, cache, abfrage, pause=0, melde=lambda _: None)
    assert gefragt == ["Weg 2"]  # nur die fehlende
    assert l[k[1]] is None
    l = lage.finde_lagen(schulen, cache, abfrage, pause=0, fehlende=True, melde=lambda _: None)
    assert gefragt == ["Weg 2", "Weg 1"]  # dazu die nicht gefundene
    assert l[k[0]] == gefunden and l[k[1]]["lat"] == 50.0


def test_lage_speichert_zwischendurch(tmp_path, monkeypatch):
    monkeypatch.setattr(lage, "SPEICHERN_ALLE", 2)
    schulen = _schulen(3)
    cache = tmp_path / "lage.json"
    stand = []

    def abfrage(params):
        stand.append(len(json.loads(cache.read_text("utf-8"))) if cache.exists() else 0)
        return []

    lage.finde_lagen(schulen, cache, abfrage, pause=0, melde=lambda _: None)
    assert stand[-1] == 2  # nach zwei Adressen geschrieben, vor der dritten
    assert len(json.loads(cache.read_text("utf-8"))) == 3


@pytest.mark.parametrize(
    ("status", "fehler"),
    [(200, None), (429, lage.Voruebergehend), (503, lage.Voruebergehend), (403, "HTTPError")],
)
def test_nominatim_status(monkeypatch, status, fehler):
    import requests

    gesendet = {}

    class Antwort:
        status_code = status

        def raise_for_status(self):
            if status >= 400:
                raise requests.HTTPError(str(status))

        def json(self):
            return [{"lat": "50", "lon": "7"}]

    def get(url, params, headers, timeout):
        gesendet.update(params=params, headers=headers)
        return Antwort()

    monkeypatch.setattr(requests, "get", get)
    if fehler is None:
        assert lage.nominatim({"q": "x"}) == [{"lat": "50", "lon": "7"}]
        assert gesendet["params"]["countrycodes"] == "de" and gesendet["params"]["limit"] == 1
        assert gesendet["headers"]["User-Agent"].startswith("sportstaettenatlas/")
    elif fehler == "HTTPError":
        with pytest.raises(requests.HTTPError):
            lage.nominatim({"q": "x"})
    else:
        with pytest.raises(fehler):
            lage.nominatim({"q": "x"})


def test_nominatim_zeitueberschreitung(monkeypatch):
    import requests

    def get(*a, **k):
        raise requests.Timeout("zu langsam")

    monkeypatch.setattr(requests, "get", get)
    with pytest.raises(lage.Voruebergehend, match="zu langsam"):
        lage.nominatim({"q": "x"})
