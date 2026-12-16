"""Karte der Vorschläge (pflege/vorschlag_karte.py): Einträge je Art und die HTML-Datei."""

from __future__ import annotations

import json
from pathlib import Path

from sportstaettenatlas.pflege.vorschlaege import Antwort
from sportstaettenatlas.pflege.vorschlag_karte import LEAFLET_DATEIEN, eintraege, schreibe


def _daten_mit_staette(tmp: Path, sid: str) -> Path:
    """Ein daten/ mit einer vorhandenen Sportstätte (Lage und Name) für die Abfrage per ID."""
    ordner = tmp / "RP" / "07111-kreis" / sid
    ordner.mkdir(parents=True)
    (ordner / f"{sid}_meta.json").write_text(
        json.dumps({"id": sid, "name": "SV Beispiel", "lage": {"lat": 50.5, "lon": 7.5}}),
        encoding="utf-8",
    )
    return tmp


def test_eintraege_je_art(tmp_path):
    sid = "11111111-1111-1111-1111-111111111111"
    daten = _daten_mit_staette(tmp_path / "daten", sid)
    antworten = [
        Antwort(
            "3",
            {
                "art": "neu",
                "sportstaette": {
                    "name": "Neuer Platz",
                    "kategorie": "Sportplatz",
                    "lage": {"lat": 49.9, "lon": 7.1},
                },
            },
        ),
        Antwort(
            "5",
            {
                "art": "aenderung",
                "sportstaette_id": sid,
                "geaendert": ["baujahr"],
                "sportstaette": {"baujahr": 2001},
            },
        ),
        Antwort(
            "8",
            {
                "art": "aenderung",
                "sportstaette_id": sid,
                "loeschen": True,
                "loeschgrund": "abgerissen oder aufgegeben",
            },
        ),
        Antwort(
            "9",
            {
                "art": "quelle",
                "quelle": "alkis",
                "befund": "keine Sportstätte",
                "bezugspunkt": {"lat": 50.1, "lon": 7.2},
            },
        ),
        Antwort("12", {"art": "organisation", "name": "Turnverein"}),
    ]
    es = {e["antwort"]: e for e in eintraege(antworten, daten)}

    assert es["3"]["art"] == "neu" and es["3"]["lat"] == 49.9
    # geändert: Lage und Name aus dem Bestand, geändertes Feld und Link mit der ID
    assert es["5"]["art"] == "geaendert"
    assert (es["5"]["lat"], es["5"]["lon"]) == (50.5, 7.5)
    assert es["5"]["name"] == "SV Beispiel"
    assert any("baujahr" in z for z in es["5"]["zeilen"])
    assert sid in es["5"]["link"] and es["5"]["link_karte"].endswith(f"/#id={sid}")
    assert es["8"]["art"] == "geloescht" and es["8"]["lat"] == 50.5
    # ALKIS-Befund ohne Sportstätte: Punkt am Bezugspunkt, aber kein Objekt-Link
    assert es["9"]["art"] == "befund" and es["9"]["lat"] == 50.1
    assert es["9"]["link"] == ""
    # ohne eigenen Punkt
    assert es["12"]["art"] == "sonst" and es["12"]["lat"] is None


def test_schreibe_html(tmp_path):
    sid = "22222222-2222-2222-2222-222222222222"
    daten = _daten_mit_staette(tmp_path / "daten", sid)
    leaflet = tmp_path / "leaflet"
    for d in LEAFLET_DATEIEN:  # vortäuschen, dass Leaflet lokal da ist (kein Netz im Test)
        (leaflet / d).parent.mkdir(parents=True, exist_ok=True)
        (leaflet / d).write_text("x", encoding="utf-8")
    antworten = [
        Antwort(
            "5",
            {
                "art": "aenderung",
                "sportstaette_id": sid,
                "geaendert": ["baujahr"],
                "sportstaette": {"baujahr": 2001},
            },
        ),
        Antwort("12", {"art": "organisation", "name": "Turnverein"}),
    ]
    ziel = schreibe(antworten, daten, tmp_path / "karte.html", "https://example.org", leaflet)
    html = Path(ziel).read_text("utf-8")
    assert "const DATEN =" in html
    daten_json = html.split("const DATEN = ", 1)[1].split(";\n", 1)[0]
    roh = json.loads(daten_json)
    assert {e["antwort"] for e in roh} == {"5", "12"}
    assert any(e["lat"] == 50.5 for e in roh)  # geänderte Stätte mit Lage
    assert "leaflet.css" in html  # lokal eingebunden, kein CDN
    assert "unpkg.com" not in html


def test_regelfolgen_je_vorschlag(tmp_path):
    """Mit den Regelfolgen (regelfolgen.py) zeigt die Karte je Vorschlag, was er neu auslöst
    oder behebt – auch „vermutlich“ zugeordnete Meldungen."""
    from sportstaettenatlas.pflege.regelfolgen import Folge, Folgen

    sid = "33333333-3333-3333-3333-333333333333"
    daten = _daten_mit_staette(tmp_path / "daten", sid)
    antworten = [
        Antwort(
            "5",
            {
                "art": "aenderung",
                "sportstaette_id": sid,
                "geaendert": ["adresse"],
                "sportstaette": {"adresse": {"ort": "Musterstadt"}},
            },
        ),
        Antwort("6", {"art": "organisation", "name": "Turnverein"}),
    ]
    ort = "adresse.ort: „Musterstadt“ ist keine Gemeinde, die Koordinate liegt in Koblenz, Stadt"
    folgen = Folgen(
        [
            Folge("neu", "x/a_meta.json", "SV Beispiel", "Ort", ort, antworten=["5"]),
            Folge("neu", "y/b_meta.json", "Andere", "Doppelung", "name: ähnlich", vermutlich=["5"]),
            Folge("behoben", "x/a_meta.json", "SV Beispiel", "PLZ", "plz: …", antworten=["5"]),
            Folge("behoben", "x/a1.json", "SV Beispiel", "Fläche", "flaeche: …", antworten=["5"]),
            Folge("behoben", "x/a2.json", "SV Beispiel", "Fläche", "flaeche: …", antworten=["5"]),
            Folge(
                "behoben", "y/b_meta.json", "Andere", "Ort", "…", vermutlich=["5"]
            ),  # zählt nicht
        ],
        ergebnis=None,
    )
    es = {e["antwort"]: e for e in eintraege(antworten, daten, folgen=folgen)}
    v = es["5"]["verstoesse"]
    assert [(x["pruefung"], x["vermutlich"]) for x in v] == [("Ort", False), ("Doppelung", True)]
    assert v[0]["meldung"] == ort and es["5"]["behoben"] == 3
    assert es["5"]["behoben_welche"] == "PLZ, 2× Fläche"  # welche, in der Reihenfolge der Prüfungen
    assert (
        es["6"]["verstoesse"] == [] and es["6"]["behoben"] == 0 and es["6"]["behoben_welche"] == ""
    )
    # ohne Folgen (z. B. --ohne-pruefung): leer, die Karte geht trotzdem
    assert eintraege(antworten, daten)[0]["verstoesse"] == []


def test_widerspruch_und_geaenderte_anlagen(tmp_path):
    """Widersprechen sich zwei Antworten, nennt jeder Eintrag die andere; geänderte Anlagen
    stehen mit ihren Feldern da."""
    sid = "33333333-3333-3333-3333-333333333333"
    daten = _daten_mit_staette(tmp_path / "daten", sid)
    v = {"art": "anlagen", "sportstaette_id": sid, "anlagen": [{"id": "aaaaaaaa", "typ": "x"}]}
    antworten = [
        Antwort("5", {**v, "anlagen_geaendert": {"aaaaaaaa": ["baujahr", "bodenbelag"]}}),
        Antwort("6", v),
    ]
    es = eintraege(antworten, daten, konflikte={"5": {"6"}, "6": {"5"}})
    assert [e["widerspricht"] for e in es] == [["6"], ["5"]]
    assert "Anlage aaaaaaaa: baujahr, bodenbelag" in es[0]["zeilen"]
    html = schreibe(antworten, daten, tmp_path / "k.html", konflikte={"5": {"6"}}).read_text(
        "utf-8"
    )
    assert "Widerspricht Antwort" in html
