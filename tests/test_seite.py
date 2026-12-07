"""Webseite für GitHub Pages – ohne Geo-Bibliotheken testbar (synthetische Daten)."""

import json
import posixpath
import re
import shutil
import subprocess

import pytest

from sportstaettenatlas.webseite import app as web
from sportstaettenatlas.webseite.bauen import (
    lade_ergebnisse,
    oeffentlich,
    schreibe_webseite,
    speichere_ergebnis,
)


def _fc(*props):
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": dict(p),
                "geometry": {"type": "Point", "coordinates": [7.6, 50.35]},
            }
            for p in props
        ],
    }


def _lies(pfad):
    return json.loads(pfad.read_text(encoding="utf-8"))


def test_kontaktdaten_werden_entfernt():
    fc, weg = oeffentlich(
        _fc(
            {
                "name": "Sportpark",
                "email": "info@verein.example",
                "email_quelle": "Atlas",
                "alt_email": "max.muster@example.org",
                "telefon": "0261 123456",
                "betreiber": "TuS Test (kontakt: vorstand@tus.example)",
                "alt_name": "Sportpark alt",
                "alt_typ": "Sportplatz",
                "verifikation": "ALKIS",
                "verifikation_sportstaette": "ALKIS",
            }
        )
    )
    p = fc["features"][0]["properties"]
    assert p == {
        "name": "Sportpark",
        "alt_name": "Sportpark alt",
        "alt_typ": "Sportplatz",
        "verifikation": "ALKIS",
        "verifikation_sportstaette": "ALKIS",
    }
    assert weg["email"] == 1 and weg["alt_email"] == 1 and weg["telefon"] == 1
    assert weg["E-Mail-Adresse in „betreiber“"] == 1


def test_webseite_verlinkt_app_und_laedt_daten_nach():
    seite = web.html_seite(
        "Atlas <RLP>", "©GeoBasis-DE / LVermGeoRP 2026", leaflet="vendor/leaflet"
    )
    assert '<script src="vendor/leaflet/leaflet.js"></script>' in seite
    assert "konfig.js?' + Date.now()" in seite and "const QUELLE = " in seite
    assert '<link rel="stylesheet" href="app/stil.css?v=' in seite
    # Module: start.js als Einstieg, die Import-Map hängt jedem Modul seine Version an
    assert '<script type="module" src="app/start.js?v=' in seite
    karte = json.loads(seite.split('<script type="importmap">')[1].split("</script>")[0])["imports"]
    assert set(karte) == {f"./app/{m}" for m in web.module()}
    assert all(v.startswith(k + "?v=") for k, v in karte.items())
    assert 'id="laden"' in seite and 'id="analysenwahl"' in seite
    assert "<h1>Atlas &lt;RLP&gt;</h1>" in seite
    assert "__" not in seite.split("<body>")[1].replace("__log", "")


def test_vorlagen():
    konfig = web.vorlage("konfig.js", "Mein Atlas")
    assert konfig.strip().startswith("//") and "window.KONFIG = {" in konfig
    assert konfig.rstrip().endswith("};") and 'titel: "Mein Atlas"' in konfig
    assert 'fehler_url: ""' in konfig and "ISSUE_TEMPLATE/fehler.yml" in konfig
    assert "vorschlag_parameter" not in konfig
    impressum = web.vorlage("impressum.html", "A & B")
    assert "Impressum – A &amp; B" in impressum and "__" not in impressum


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js nicht installiert")
def test_skripte_sind_gueltiges_javascript(tmp_path):
    for name in [*web.module(), "vorlagen/konfig.js"]:
        endung = ".js" if name.startswith("vorlagen/") else ".mjs"  # .mjs: als Modul prüfen
        datei = tmp_path / (name.replace("/", "_") + endung)
        datei.write_text(web.datei(name), encoding="utf-8")
        ergebnis = subprocess.run(
            ["node", "--check", str(datei)], capture_output=True, text=True, check=False
        )
        assert ergebnis.returncode == 0, f"{name}: {ergebnis.stderr}"


def test_schreibe_webseite(tmp_path):
    docs = tmp_path / "docs"
    info = schreibe_webseite(
        docs, bestand=[_datensatz(1, 7.2, 50.5)], titel="Mein Atlas", leaflet_laden=False
    )
    assert (docs / ".nojekyll").exists() and (docs / "daten" / "index.html").exists()
    app = sorted(p.relative_to(docs / "app").as_posix() for p in (docs / "app").rglob("*.js"))
    assert app == web.module() and (docs / "app" / web.STIL).exists()
    assert sorted(p.name for p in (docs / "app" / "schrift").iterdir()) == sorted(web.SCHRIFTEN)
    assert info["neu_angelegt"] == ["konfig.js", "impressum.html", "datenschutz.html"]
    assert "GitHub Pages" in (docs / "datenschutz.html").read_text(encoding="utf-8")
    assert "unpkg.com/leaflet" in (docs / "index.html").read_text(encoding="utf-8")
    assert not (docs / "daten" / "analysen").exists()  # ohne Analysen kein Reiter
    assert not (docs / "daten" / "abgleich").exists()
    # Datenbestand ohne ALKIS-Angaben (die stehen nur im Reiter „Analysen“)
    p = _lies(docs / "daten" / "bestand.geojson")["features"][0]["properties"]
    assert p["id"] == "RP-1" and "alkis" not in p
    # das Land für Gebietsauswahl und Meldungen der Seite
    land = _lies(docs / "daten" / "schema.json")["atlas"]["land"]
    assert (land["kuerzel"], land["name"]) == ("rp", "Rheinland-Pfalz") and "56" in land["plz"]

    # von Hand gepflegte Dateien werden nicht überschrieben, veraltete App-Dateien entfernt
    (docs / "konfig.js").write_text("window.KONFIG = {vorschlag_url: 'x'};", encoding="utf-8")
    (docs / "app" / "alt.js").write_text("", encoding="utf-8")
    info = schreibe_webseite(docs, leaflet_laden=False)
    assert info["neu_angelegt"] == []
    assert (docs / "konfig.js").read_text(
        encoding="utf-8"
    ) == "window.KONFIG = {vorschlag_url: 'x'};"
    assert not (docs / "app" / "alt.js").exists()


def _gebiete():
    """Zwei Gemeinden einer Verbandsgemeinde in einem Kreis (Rechtecke)."""

    def fc(ars, name, bez, w, s, o, n):
        return {
            "type": "Feature",
            "properties": {"ars": ars, "name": name, "bez": bez},
            "geometry": {
                "type": "Polygon",
                "coordinates": [[[w, s], [o, s], [o, n], [w, n], [w, s]]],
            },
        }

    return {
        "kreis": {
            "type": "FeatureCollection",
            "features": [fc("071370000000", "Mayen-Koblenz", "Landkreis", 7.0, 50.0, 8.0, 51.0)],
        },
        "vg": {
            "type": "FeatureCollection",
            "features": [fc("071375001000", "Maifeld", "Verbandsgemeinde", 7.0, 50.0, 8.0, 51.0)],
        },
        "gemeinde": {
            "type": "FeatureCollection",
            "features": [
                fc("071375001001", "Ort A", "Ortsgemeinde", 7.0, 50.0, 7.5, 51.0),
                fc("071375001002", "Ort B", "Ortsgemeinde", 7.5, 50.0, 8.0, 51.0),
            ],
        },
    }


def _datensatz(i, lon, lat, **mehr):
    return {
        "id": f"RP-{i}",
        "name": f"Platz {i}",
        "kategorie": "Sportplatz",
        "lage": {"lon": lon, "lat": lat},
        **mehr,
    }


def test_webseite_mit_bestand_gebieten_und_analyse(tmp_path):
    from sportstaettenatlas.bestand import gebiete as gb

    gebiete = _gebiete()
    ars_von = gb.Zuordnung(gebiete["gemeinde"]).ars
    bestand = [
        _datensatz(
            1,
            7.2,
            50.5,
            betreiber="TuS Ort A e.V.",
            betreiber_typ="Sonstiger Sportverein",
            sportarten=["Fußball"],
        ),
        _datensatz(2, 7.7, 50.5, betreiber="Ortsgemeinde Ort B", eigentuemer="kontakt@x.example"),
        _datensatz(3, 9.0, 50.5),
    ]
    analyse = (
        "ALKIS-Abgleich",
        {"punkte.geojson": _fc({"name": "A", "email": "a.b@example.org"}), "zahlen.json": {"n": 1}},
        {"punkte.geojson": "Punkte der Analyse"},
    )
    docs = tmp_path / "docs"
    info = schreibe_webseite(
        docs,
        bestand=bestand,
        gebiete=gebiete,
        abgleich={"alkis": analyse},
        analysen={"versorgung": ("Versorgung", {"kreise.json": {"n": 2}}, {})},
        ars_von=ars_von,
        quellenvermerk="Q",
        leaflet_laden=False,
    )
    daten = docs / "daten"
    b = {
        f["properties"]["id"]: f["properties"] for f in _lies(daten / "bestand.geojson")["features"]
    }
    assert b["RP-1"]["ars"] == "071375001001" and b["RP-2"]["ars"] == "071375001002"
    assert "RP-3" not in b and info["ausserhalb"] == 1  # in keiner Gemeinde: nicht auf die Karte
    assert b["RP-1"]["betreiber_art"] == "Verein"  # aus der angegebenen Art
    assert "betreiber_art" not in b["RP-2"]  # ohne Art: unbekannt, nicht geschätzt
    assert "eigentuemer" not in b["RP-2"]  # E-Mail-Adresse entfernt
    assert info["entfernt"] == {"E-Mail-Adresse in „eigentuemer“": 1, "email": 1}
    index = {e["s"]: e for e in _lies(daten / "gebiete.json")["eintraege"]}
    assert set(index) == {"07137", "071375001", "071375001001", "071375001002"}
    assert index["07137"]["e"] == "kreis" and index["07137"]["bb"] == [7.0, 50.0, 8.0, 51.0]
    assert _lies(daten / "gebiete_gemeinde.geojson")["features"][0]["properties"] == {
        "s": "071375001001"
    }
    schrift = docs / "app" / "schrift"  # liegt der Seite bei, mit ihrer Lizenz
    assert sorted(x.name for x in schrift.iterdir()) == sorted(web.SCHRIFTEN)
    assert (schrift / "inter-400.woff").read_bytes()[:4] == b"wOFF"
    assert "schrift/inter-400.woff" in (docs / "app" / "stil.css").read_text(encoding="utf-8")
    land = _lies(daten / "gebiete_land.geojson")["features"]  # für die Maske der Karte
    assert len(land) == 1 and land[0]["geometry"]["type"] == "MultiPolygon"
    # Abgleich und Analysen: je eigener Ordner und Verzeichnis, Kontaktdaten entfernt
    assert _lies(daten / "abgleich" / "index.json") == {
        "abgleich": [
            {"name": "alkis", "titel": "ALKIS-Abgleich", "dateien": analyse[2]},
        ]
    }
    assert _lies(daten / "abgleich/alkis/punkte.geojson")["features"][0]["properties"] == {
        "name": "A"
    }
    assert _lies(daten / "analysen" / "index.json") == {
        "analysen": [{"name": "versorgung", "titel": "Versorgung", "dateien": {}}]
    }
    assert _lies(daten / "analysen/versorgung/kreise.json") == {"n": 2}
    download = (daten / "index.html").read_text(encoding="utf-8")
    assert "bestand.geojson" in download and "abgleich/alkis/punkte.geojson" in download
    assert "Punkte der Analyse" in download


def test_ergebnis_speichern_und_laden(tmp_path):
    ordner = tmp_path / "webseite" / "abgleich"
    inhalte = {"punkte.geojson": _fc({"name": "A", "email": "a.b@example.org"}), "n.json": {"n": 1}}
    speichere_ergebnis(ordner, "alkis", "ALKIS-Abgleich", inhalte, {"n.json": "Zahl"}, "Quelle X")
    # Kontaktdaten kommen nicht ins Git
    assert _lies(ordner / "alkis/punkte.geojson")["features"][0]["properties"] == {"name": "A"}
    ergebnisse, vermerke = lade_ergebnisse(ordner)
    assert vermerke == ["Quelle X"]
    titel, geladen, texte = ergebnisse["alkis"]
    assert titel == "ALKIS-Abgleich" and texte == {"n.json": "Zahl"}
    assert sorted(geladen) == ["n.json", "punkte.geojson"]
    # neu speichern ersetzt den ganzen Ordner; die Webseite zeigt nur, was übergeben wird
    speichere_ergebnis(ordner, "alkis", "ALKIS-Abgleich", {"neu.json": {}}, {})
    assert sorted(p.name for p in (ordner / "alkis").iterdir()) == ["ergebnis.json", "neu.json"]
    docs = tmp_path / "docs"
    schreibe_webseite(docs, abgleich=lade_ergebnisse(ordner)[0], leaflet_laden=False)
    assert (docs / "daten" / "abgleich" / "alkis" / "neu.json").exists()
    schreibe_webseite(docs, leaflet_laden=False)
    assert not (docs / "daten" / "abgleich").exists()
    # alter Kopf (analyse.json, vor dem Umbau) wird noch gelesen
    (ordner / "alkis" / "ergebnis.json").rename(ordner / "alkis" / "analyse.json")
    assert lade_ergebnisse(ordner)[0]["alkis"][0] == "ALKIS-Abgleich"


def test_von_hand_gepflegt(tmp_path):
    docs, von_hand = tmp_path / "docs", tmp_path / "webseite"
    docs.mkdir()
    (docs / "impressum.html").write_text("mein Impressum", encoding="utf-8")  # wie bisher
    info = schreibe_webseite(docs, leaflet_laden=False, von_hand=von_hand)
    # aus docs/ übernommen, die übrigen aus der Vorlage angelegt; alles nach docs/ kopiert
    assert info["neu_angelegt"] == ["konfig.js", "datenschutz.html"]
    assert (von_hand / "impressum.html").read_text(encoding="utf-8") == "mein Impressum"
    eigene = (
        'window.KONFIG = { impressum_url: "impressum.html", datenschutz_url: "datenschutz.html" };'
    )
    (von_hand / "konfig.js").write_text(eigene, encoding="utf-8")
    shutil.rmtree(docs)  # wie in der GitHub Action: docs/ fehlt
    info = schreibe_webseite(docs, leaflet_laden=False, von_hand=von_hand)
    assert info["neu_angelegt"] == []
    assert (docs / "konfig.js").read_text(encoding="utf-8") == eigene
    assert (docs / "impressum.html").read_text(encoding="utf-8") == "mein Impressum"
    # verweist konfig.js auf fremde Seiten, gibt es keine eigenen (und keine alten Kopien);
    # dass ein Kommentar die Dateien nennt, zählt nicht
    (von_hand / "konfig.js").write_text(
        "window.KONFIG = {\n"
        '  // eigene Seiten: "impressum.html" bzw. "datenschutz.html"\n'
        '  impressum_url: "https://example.org/impressum",\n'
        '  datenschutz_url: "https://example.org/datenschutz",\n};\n',
        encoding="utf-8",
    )
    (von_hand / "impressum.html").unlink()
    (von_hand / "datenschutz.html").unlink()
    info = schreibe_webseite(docs, leaflet_laden=False, von_hand=von_hand)
    assert info["neu_angelegt"] == []
    assert not (von_hand / "impressum.html").exists() and not (docs / "impressum.html").exists()
    assert not (docs / "datenschutz.html").exists()


def test_eigene_seiten(tmp_path):
    from sportstaettenatlas.webseite.bauen import eigene_seiten

    konfig = tmp_path / "konfig.js"
    assert eigene_seiten(konfig) == set()
    konfig.write_text(web.vorlage("konfig.js", "Atlas"), encoding="utf-8")
    assert eigene_seiten(konfig) == {"impressum.html", "datenschutz.html"}


def test_betreiber_art():
    from sportstaettenatlas.webseite.bauen import betreiber_art

    assert betreiber_art("TuS Koblenz 1911 e.V.", "Sportverein im LSB RLP") == "Verein"
    assert betreiber_art("Ortsgemeinde Musterdorf", "Stadt/Gemeinde") == "Kommune"
    assert betreiber_art("Fitness GmbH", "Privatwirtschaftlich/kommerziell") == "sonstige"
    assert betreiber_art("TuS Koblenz 1911 e.V.") is None  # ohne Art: unbekannt
    assert betreiber_art("  ", "Stadt/Gemeinde") is None and betreiber_art(None) is None


def test_bestand_geojson_mit_anlagen():
    from sportstaettenatlas.webseite.bauen import bestand_geojson

    d = {
        "id": "abc",
        "lage": {"lon": 7.0, "lat": 50.0},
        "anlagen": [
            {"id": "11111111-x", "typ": "Tennisplatz"},
            {"id": "22222222-x", "typ": "Rundlaufbahn", "baujahr": 1980, "sportarten": []},
            {"id": "33333333-x", "typ": "Großspielfeld", "bezeichnung": "Kunstrasen B"},
        ],
    }
    fc = bestand_geojson([d])
    # nach Gruppe sortiert: Spielfelder, Tennis, Leichtathletik; leere Angaben entfallen
    assert fc["features"][0]["properties"]["anlagen"] == [
        ["Großspielfeld", "33333333", "Kunstrasen B"],
        ["Tennisplatz", "11111111"],
        ["Rundlaufbahn", "22222222", "", {"baujahr": 1980}],
    ]
    assert fc["anlagentypen"]["Rundlaufbahn"] == "leichtathletik"
    assert ["bad", "Bäder"] in fc["anlagengruppen"]


IMPORT = re.compile(r'^import [^;]*? from "([^"]+)";', re.MULTILINE | re.DOTALL)


def _importe(m: str) -> list[str]:
    """Pfade (unter app/), die das Modul m importiert."""
    return [
        posixpath.normpath(posixpath.join(posixpath.dirname(m), ziel))
        for ziel in IMPORT.findall(web.datei(m))
    ]


def test_module_importieren_nur_vorhandene_module():
    """Jeder Import zeigt auf ein Modul der Seite; jedes Modul außer start.js wird importiert."""
    module = set(web.module())
    importiert = set()
    for m in module:
        for pfad in _importe(m):
            assert pfad in module, f"{m}: {pfad} gibt es nicht"
            importiert.add(pfad)
    assert module - importiert == {web.EINSTIEG}


SCHICHTEN = {"lib": 0, "daten": 1, "seite.js": 1, "karte": 2, "ansichten": 3, "start.js": 4}


def test_module_nur_aus_tieferen_schichten():
    """lib ← daten, seite.js ← karte ← ansichten ← start.js: kein Modul importiert aus einer
    höheren Schicht (wie tests/test_aufbau.py für Python)."""
    falsch = [
        f"{m} → {pfad}"
        for m in web.module()
        for pfad in _importe(m)
        if SCHICHTEN[pfad.split("/")[0]] > SCHICHTEN[m.split("/")[0]]
    ]
    assert falsch == []


def test_kopiere_app_entfernt_alte_dateien(tmp_path):
    (tmp_path / "vorschlag").mkdir()
    (tmp_path / "vorschlag" / "10_formular.js").write_text("alt", encoding="utf-8")
    (tmp_path / "grundlagen.js").write_text("alt", encoding="utf-8")
    web.kopiere_app(tmp_path)
    assert not (tmp_path / "grundlagen.js").exists() and not (tmp_path / "vorschlag").exists()
    assert (tmp_path / "ansichten" / "vorschlag" / "ansicht.js").exists()
