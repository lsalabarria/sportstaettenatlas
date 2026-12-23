"""CSV-Dateien einlesen (einlesen.py) und in daten/ zusammenführen – synthetische Daten."""

import json

from sportstaettenatlas import modell
from sportstaettenatlas.bestand import lies_bestand, schreibe_bestand
from sportstaettenatlas.bestand.ablage import ist_uuid
from sportstaettenatlas.pflege import einlesen

S1 = "51000000-0000-4000-8000-000000000001"


def _fake(a, b):  # Ersatz für pyproj
    return {"lon": round(b / 1e5, 6), "lat": round(a / 1e5, 6)} if a > 1e5 else {"lon": b, "lat": a}


def _kreis(lon, lat):
    return "07111-kreis-a"


def _csv(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="cp1252" if "ansi" in name else "utf-8")
    return p


STAETTEN = (
    "Name;Sportstättenkategorie;PLZ;Ort;Breitengrad;Längengrad;Schulsport;Zuschauerplätze;"
    "Betriebsstatus;Betreiber;Art des Betreibers;E-Mail;Farbe;Sportanlagen\n"
    "Sportplatz Musterdorf;sportplatz;11111;Musterdorf;50,35;7,59;X;1.200;IN BETRIEB;"
    'TuS Musterdorf;Sonstiger Sportverein;info@tus.example;blau;"Großspielfeld; Rundlaufbahn"\n'
    "Halle Musterdorf;Sporthalle;11111;Musterdorf;5514805,26;402741,96;0;viele;;;;;;\n"
)


def test_sportstaetten_lesen(tmp_path):
    p = _csv(tmp_path, "staetten_ansi.csv", STAETTEN)
    d, b = einlesen.lies_csv(p, lage_aus=_fake)
    assert b.art == "sportstaetten" and b.zeilen == 2
    assert b.kontakt == ["E-Mail"] and b.ignoriert == ["Farbe"]
    assert (
        b.spalten["Längengrad"] == "lage.lon" and b.spalten["Art des Betreibers"] == "betreiber_typ"
    )
    platz, halle = d
    assert platz["kategorie"] == "Sportplatz" and platz["betriebsstatus"] == "in Betrieb"
    assert platz["schulsport"] == "ja" and halle["schulsport"] == "nein"
    assert platz["zuschauerplaetze"] == 1200 and platz["lage"] == {"lon": 7.59, "lat": 50.35}
    assert platz["adresse"] == {"plz": "11111", "ort": "Musterdorf"}
    assert [a["typ"] for a in platz["anlagen"]] == ["Großspielfeld", "Rundlaufbahn"]
    assert halle["lage"] == {"lon": 4.027420, "lat": 55.148053}  # UTM erkannt
    assert halle["zuschauerplaetze"] == "viele" and b.nicht_lesbar == {"zuschauerplaetze": 1}
    assert "info@" not in json.dumps(d)
    # ohne ID: feste ID aus Name und Lage – gleiche Datei, gleiche IDs
    assert [x["id"] for x in einlesen.lies_csv(p, lage_aus=_fake)[0]] == [x["id"] for x in d]
    assert ist_uuid(platz["id"]) and ist_uuid(halle["id"]) and platz["id"] != halle["id"]


def test_werte():
    p = modell.schema()["$defs"]["Sportanlage"]["properties"]
    assert einlesen.wert("Sand: 3; rasen=1", p["felder_je_belag"]) == {"Sand": 3, "Rasen": 1}
    assert einlesen.wert("2× Handball", p["felder_je_sportart"]) == {"Handball": 2}
    assert einlesen.wert("1.200.000", p["baukosten"]) == 1_200_000
    assert einlesen.wert("1.234,5", p["laenge"]) == 1234.5
    assert einlesen.wert("200", p["lux"]) == 200
    assert einlesen.wert("Fußball, Handball", p["sportarten"]) == ["Fußball", "Handball"]
    assert einlesen.wert("wahr", p["flutlicht"]) == "ja"


def test_sportanlagen_zusammenfuehren(tmp_path):
    ziel = tmp_path / "daten"
    platz = {
        "id": S1,
        "name": "Sportplatz Musterdorf",
        "kategorie": "Sportplatz",
        "lage": {"lon": 7.5, "lat": 50.0},
        "betreiber": "TuS Musterdorf",
        "anlagen": [{"typ": "Großspielfeld"}, {"typ": "Rundlaufbahn"}],
    }
    schreibe_bestand([platz], ziel, "RP", _kreis)
    (vorher,) = lies_bestand(ziel)
    gross = next(a for a in vorher["anlagen"] if a["typ"] == "Großspielfeld")

    p = _csv(
        tmp_path,
        "anlagen.csv",
        "sportstaette_id,id,typ,Länge,felder_je_belag_sand,felder_je_belag_rasen,Flutlicht\n"
        f'{S1},{gross["id"][:8]},Großspielfeld,"105,5",,1,ja\n'
        f"{S1},,Kleinspielfeld,40,2,,\n"
        "s9,,Tennisplatz,,,,\n",
    )
    d, b = einlesen.lies_csv(p)
    assert b.art == "sportanlagen" and b.spalten["felder_je_belag_sand"] == "felder_je_belag[Sand]"
    e = schreibe_bestand(d, ziel, "RP", _kreis, modus="neu")
    assert (e.anlagen_neu, e.anlagen_geaendert, e.ohne_sportstaette) == (1, 0, 1)
    assert e.nicht_mehr_in_quelle == 0  # nur Anlagen eingelesen: zählt nicht
    e = schreibe_bestand(d, ziel, "RP", _kreis, modus="ergaenzen")
    assert (e.anlagen_neu, e.anlagen_geaendert) == (0, 1)
    (nachher,) = lies_bestand(ziel)
    a = {x["typ"]: x for x in nachher["anlagen"]}
    assert a["Großspielfeld"]["id"] == gross["id"]  # über die Kurz-ID gefunden
    assert a["Großspielfeld"]["laenge"] == 105.5 and a["Großspielfeld"]["flutlicht"] == "ja"
    assert a["Großspielfeld"]["felder_je_belag"] == {"Rasen": 1}
    assert a["Kleinspielfeld"]["felder_je_belag"] == {"Sand": 2}
    assert set(a) == {"Großspielfeld", "Rundlaufbahn", "Kleinspielfeld"}


def test_modi(tmp_path):
    ziel = tmp_path / "daten"
    alt = {
        "id": S1,
        "name": "Alt",
        "kategorie": "Sportplatz",
        "lage": {"lon": 7.5, "lat": 50.0},
        "adresse": {"strasse": "Am Weg", "plz": "11111"},
    }
    schreibe_bestand([alt], ziel, "RP", _kreis)
    neu = {
        "id": S1,
        "name": "Neu",
        "betreiber": "TuS",
        "adresse": {"plz": "22222", "ort": "X"},
        "website": "",
    }

    def staette():
        return next(lies_bestand(ziel))

    assert schreibe_bestand([neu], ziel, "RP", _kreis, "neu").behalten == 1
    assert staette()["name"] == "Alt"
    schreibe_bestand([neu], ziel, "RP", _kreis, "ergaenzen")
    s = staette()
    assert (s["name"], s["betreiber"]) == ("Alt", "TuS")
    assert s["adresse"] == {"strasse": "Am Weg", "plz": "11111", "ort": "X"}
    schreibe_bestand([neu], ziel, "RP", _kreis, "aktualisieren")
    s = staette()
    assert s["name"] == "Neu" and s["adresse"] == {"strasse": "Am Weg", "plz": "22222", "ort": "X"}
    assert s["kategorie"] == "Sportplatz"  # fehlt in der Quelle: bleibt


def test_vorlage_laesst_sich_einlesen(tmp_path):
    vorlagen = {p.stem.removeprefix("vorlage_"): p for p in einlesen.schreibe_vorlage(tmp_path)}
    staetten, anlagen, komplexe = (
        vorlagen["sportstaetten"],
        vorlagen["sportanlagen"],
        vorlagen["sportkomplexe"],
    )
    stuetzpunkte, orgs, entf = (
        vorlagen["stuetzpunkte"],
        vorlagen["organisationen"],
        vorlagen["entfernen"],
    )
    kopf = staetten.read_text("utf-8-sig").splitlines()[0].split(";")
    assert {"name", "kategorie", "lat", "lon", "betreiber_typ", "anlagen"} <= set(kopf)
    d, b = einlesen.lies_csv(staetten)
    assert b.ignoriert == [] and not b.nicht_lesbar
    assert (
        modell.pruefe(modell.Sportstaette, {k: v for k, v in d[0].items() if k != "anlagen"}) == []
    )
    d, b = einlesen.lies_csv(anlagen)
    assert b.art == "sportanlagen" and b.ignoriert == [] and not b.nicht_lesbar
    assert modell.pruefe(modell.Sportanlage, d[0]["anlagen"][0]) == []
    d, b = einlesen.lies_csv(orgs)
    assert b.art == "organisationen" and b.ignoriert == [] and not b.nicht_lesbar
    assert modell.pruefe(modell.Organisation, d[0]) == []
    d, b = einlesen.lies_csv(komplexe)
    assert b.art == "sportkomplexe" and b.ignoriert == [] and not b.nicht_lesbar
    k = {x: v for x, v in d[0].items() if x != "sportstaetten"}
    assert modell.pruefe(modell.Sportkomplex, k) == [] and len(d[0]["sportstaetten"]) == 2
    d, b = einlesen.lies_csv(stuetzpunkte)
    assert b.art == "stuetzpunkte" and b.ignoriert == [] and not b.nicht_lesbar
    assert modell.pruefe(modell.Stuetzpunkt, d[0]) == []
    from sportstaettenatlas.pflege import entfernen

    z, abriss = entfernen.lies(entf)
    assert (z["art"], z["id"], z["grund"]) == ("Sportstätte", "5e6f7a8b", "Doppelung") and z[
        "begruendung"
    ]
    assert abriss["grund"] == "abgerissen"
    # Listen von Objekten: eigene Vorlagen, nicht in der Vorlage der Sportstätten
    assert not {"sanierungen", "energietraeger"} & set(kopf)
    for feld, modellname in einlesen.listen().items():
        d, b = einlesen.lies_csv(vorlagen[feld])
        assert b.art == feld and b.ignoriert == [] and not b.nicht_lesbar, feld
        eintraege = d[0][feld] + [x for xs in d[0]["_liste_anlagen"].values() for x in xs]
        assert eintraege and all(
            modell.pruefe(getattr(modell, modellname), x) == [] for x in eintraege
        ), feld


def test_organisationen(tmp_path):
    from sportstaettenatlas.bestand import (
        lies_organisationen,
        organisationen_aus_bestand,
        schreibe_organisationen,
    )
    from sportstaettenatlas.webseite.bauen import bestand_geojson

    ziel = tmp_path / "daten"
    platz = {
        "id": S1,
        "name": "Sportplatz",
        "kategorie": "Sportplatz",
        "lage": {"lon": 7.5, "lat": 50.0},
        "eigentuemer": "Ortsgemeinde Musterdorf",
        "betreiber": "TuS  Musterdorf",
        "nutzer": ["SV Nachbarort", "TuS Musterdorf"],
    }
    schreibe_bestand([platz], ziel, "RP", _kreis)
    bestand = list(lies_bestand(ziel))
    assert organisationen_aus_bestand(bestand, ziel) == 3  # TuS nur einmal
    assert organisationen_aus_bestand(bestand, ziel) == 0
    namen = sorted(o["name"] for o in lies_organisationen(ziel))
    assert namen == ["Ortsgemeinde Musterdorf", "SV Nachbarort", "TuS Musterdorf"]

    p = _csv(
        tmp_path,
        "vereine.csv",
        "Name;Art;Webseite;Weitere Schreibweisen\n"
        "tus musterdorf;Sportverein im LSB RLP;https://tus.example;TuS Musterdorf e.V.\n"
        "Neuer Verein;sonstiger sportverein;;\n",
    )
    d, b = einlesen.lies_csv(p)
    assert b.art == "organisationen"
    e = schreibe_organisationen(d, ziel, "ergaenzen")
    assert (e.neu, e.aktualisiert) == (1, 1)
    orgs = {o["name"]: o for o in lies_organisationen(ziel)}
    tus = orgs["TuS Musterdorf"]  # über den Namen gefunden, Name bleibt
    assert tus["typ"] == "Sportverein im LSB RLP" and tus["weitere_namen"] == [
        "TuS Musterdorf e.V."
    ]
    assert orgs["Neuer Verein"]["typ"] == "Sonstiger Sportverein"

    # Art aus dem Verzeichnis, wenn die Sportstätte keine nennt
    fc = bestand_geojson(bestand, organisationen=list(orgs.values()))
    p0 = fc["features"][0]["properties"]
    assert p0["betreiber_typ"] == "Sportverein im LSB RLP" and p0["betreiber_art"] == "Verein"
    assert p0["nutzer"] == ["SV Nachbarort", "TuS Musterdorf"]


def test_zwei_organisationen_mit_demselben_namen(tmp_path):
    from sportstaettenatlas.bestand import lies_organisationen, schreibe_organisation

    for oid, name, weitere in (("o1", "TuS Berg", []), ("o2", "TuS Tal", ["tus  berg"])):
        o = {"id": oid, "name": name, "typ": "Sonstiger Sportverein", "weitere_namen": weitere}
        schreibe_organisation(tmp_path, o)
    verstoesse = []
    lies_organisationen(tmp_path, verstoesse)
    (meldung,) = [m for _, m in verstoesse if "steht auch bei" in m]
    assert meldung in ("name: „tus  berg“ steht auch bei o1", "name: „TuS Berg“ steht auch bei o2")


def test_trennzeichen_aus_der_kopfzeile():
    from sportstaettenatlas.modell.werte import trenner as _trenner

    assert _trenner('id;name;"Art, Typ"\n1;"a, b; c";x\n') == ";"
    assert _trenner('ID,Name,"Öffentlicher Zugang"\n1,"x; y",z\n') == ","
    assert _trenner("id\tname\n1\tx\n") == "\t"


def test_formfehler_beim_einlesen(tmp_path):
    tabelle = tmp_path / "s.csv"
    tabelle.write_text(
        "name;kategorie;lat;lon;hausnummer;website\nHalle;Sporthalle;50.1;7.1;6.0;www.halle.de\n",
        "utf-8",
    )
    [d], b = einlesen.lies_csv(tabelle, lage_aus=lambda lat, lon: {"lon": lon, "lat": lat})
    assert d["adresse"]["hausnummer"] == "6" and d["website"] == "https://www.halle.de"
    assert b.bereinigt == {"website": 1, "adresse.hausnummer": 1}


def test_listen_einlesen(tmp_path):
    """Sanierungen, Förderungen … in eigenen Tabellen: eine Zeile je Eintrag, zur Sportstätte
    oder (mit sportanlage_id, auch der Kurz-ID) zu einer ihrer Sportanlagen."""
    ziel = tmp_path / "daten"
    platz = {
        "id": S1,
        "name": "Sportplatz Musterdorf",
        "kategorie": "Sportplatz",
        "lage": {"lon": 7.5, "lat": 50.0},
        "sanierungen": [{"objekt": "Zaun", "jahr": 2010}],
        "anlagen": [{"typ": "Großspielfeld"}],
    }
    schreibe_bestand([platz], ziel, "RP", _kreis)
    (vorher,) = lies_bestand(ziel)
    gross = vorher["anlagen"][0]["id"]
    p = _csv(
        tmp_path,
        "sanierungen.csv",
        "Sportstätte;Sportanlage;Objekt der Sanierung;Sanierungskosten;Sanierungsjahr;Kommentar\n"
        f"{S1};;Zaun;;2010;\n"  # gibt es schon
        f"{S1};;Umkleiden;250000;2015;Duschen erneuert\n"
        f"{S1};{gross[:8]};Kunstrasen;380000;2021;\n"
        f"{S1};ffffffff;Laufbahn;;2019;\n"  # Anlage gibt es nicht
        "s9;;Dach;;2020;\n",  # Sportstätte gibt es nicht
    )
    d, b = einlesen.lies_csv(p)
    assert b.art == "sanierungen" and b.spalten["Sanierungskosten"] == "kosten"
    e = schreibe_bestand(d, ziel, "RP", _kreis, modus="neu")
    assert (e.eintraege_neu, e.ohne_sportanlage, e.ohne_sportstaette) == (2, 1, 1)
    assert e.nicht_mehr_in_quelle == 0 and e.neu == 0
    (s,) = lies_bestand(ziel)
    assert [x["objekt"] for x in s["sanierungen"]] == ["Zaun", "Umkleiden"]
    assert s["sanierungen"][1] == {
        "objekt": "Umkleiden", "kosten": 250000, "jahr": 2015, "kommentar": "Duschen erneuert"
    }  # fmt: skip
    assert s["anlagen"][0]["sanierungen"] == [
        {"objekt": "Kunstrasen", "kosten": 380000, "jahr": 2021}
    ]
    # noch einmal: nichts doppelt
    assert schreibe_bestand(d, ziel, "RP", _kreis, modus="ergaenzen").eintraege_neu == 0
    # aktualisieren: die Liste der Quelle ersetzt die vorhandene
    p = _csv(tmp_path, "s2.csv", f"sportstaette_id;objekt;sanierungsjahr\n{S1};Dach;2024\n")
    d, b = einlesen.lies_csv(p)
    schreibe_bestand(d, ziel, "RP", _kreis, modus="aktualisieren")
    (s,) = lies_bestand(ziel)
    assert s["sanierungen"] == [{"objekt": "Dach", "jahr": 2024}]
    assert s["anlagen"][0]["sanierungen"]  # nicht in der Quelle: bleibt


def test_listen_erkennen(tmp_path):
    kopf = {
        "energietraeger": "sportstaette_id;bereich;art;einbaujahr",
        "verbraeuche": "sportstaette_id;art;menge;einheit;jahr",
        "foerderungen": "sportstaette_id;sportanlage_id;objekt;Förderhöhe;jahr",
        "sportanlagen": "sportstaette_id;typ;baujahr",
    }
    for art, k in kopf.items():
        zeile = ";".join(["s1"] + ["1"] * k.count(";"))
        _, b = einlesen.lies_csv(_csv(tmp_path, f"{art}.csv", f"{k}\n{zeile}\n"))
        assert b.art == art
    # Energieträger gibt es nur an der Sportstätte
    p = _csv(tmp_path, "e.csv", "sportstaette_id;sportanlage_id;art;bereich\ns1;abcdefgh;Erdgas;\n")
    d, b = einlesen.lies_csv(p)
    assert d == [] and b.nicht_lesbar
    # in der Tabelle der Sportstätten wird eine Spalte „Sanierungen“ nicht gelesen
    p = _csv(tmp_path, "st.csv", "name;kategorie;lat;lon;sanierungen\nA;Sportplatz;50,1;7,1;Dach\n")
    d, b = einlesen.lies_csv(p, lage_aus=_fake)
    assert b.ignoriert == ["sanierungen"] and "sanierungen" not in d[0]


def test_alte_typnamen_in_der_tabelle_der_sportanlagen(tmp_path):
    p = _csv(tmp_path, "a.csv", f"sportstaette_id;typ\n{S1};Übungsraum\n{S1};Paddleplatz\n")
    [d], _ = einlesen.lies_csv(p)
    assert [a["typ"] for a in d["anlagen"]] == ["Kurs-/Übungsraum", "Padelplatz"]


def test_nur_gueltige_neue_ids(tmp_path):
    """Eine neue ID wird zum Dateinamen: nur eine UUID, die es in daten/ noch nirgends gibt."""
    from sportstaettenatlas.bestand import (
        OUTSIDE,
        lies_stillgelegte,
        schreibe_organisationen,
        schreibe_sportkomplexe,
        schreibe_stuetzpunkte,
        stilllegen,
    )

    ziel = tmp_path / "daten"
    platz = {
        "id": S1,
        "name": "Platz",
        "kategorie": "Sportplatz",
        "lage": {"lon": 7.5, "lat": 50.0},
    }
    schreibe_bestand([platz], ziel, "RP", _kreis)
    vorher = sorted(tmp_path.rglob("*"))
    for falsch in ("../../../../weg", "17"):
        d = {"id": falsch, "name": "Neu"}
        assert schreibe_bestand([{**platz, "id": falsch}], ziel, "RP", _kreis).falsche_id == 1
        assert schreibe_organisationen([d], ziel).falsche_id == 1
        assert schreibe_stuetzpunkte([d], ziel).falsche_id == 1
        assert schreibe_sportkomplexe([d], ziel, _kreis).falsche_id == 1
    assert sorted(tmp_path.rglob("*")) == vorher  # nichts geschrieben, auch nicht daneben
    # stillgelegt oder außerhalb des Landes: nicht noch einmal anlegen, sondern melden
    stilllegen(ziel, ziel / "RP" / "07111-kreis-a" / S1)
    e = schreibe_bestand([platz], ziel, "RP", _kreis)
    assert e.neu == 0 and len(e.woanders) == 1 and "stillgelegt" in e.woanders[0]
    assert len(lies_stillgelegte(ziel)) == 1 and list(lies_bestand(ziel)) == []
    draussen = {**platz, "id": S1.replace("1", "2")}
    schreibe_bestand([draussen], ziel, OUTSIDE, _kreis)
    assert OUTSIDE in schreibe_bestand([draussen], ziel, "RP", _kreis).woanders[0]
