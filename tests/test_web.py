"""Die Webseite im Browser: Ansichten, Vorschlagsformular, Organisationssuche, Liste, Übersicht.

Baut die Seite aus synthetischen Daten, startet einen lokalen Webserver und steuert ein
unsichtbares Chromium (Playwright). Anfragen ins Internet (Kartenkacheln, Ortssuche) werden
blockiert. Ohne Playwright oder ohne installiertes Chromium werden die Tests übersprungen:

    uv sync && uv run playwright install chromium
"""

import functools
import http.server
import json
import re
import shutil
import threading
import urllib.parse
from pathlib import Path

import pytest

sync_api = pytest.importorskip("playwright.sync_api")
expect = sync_api.expect  # wartet, bis die Bedingung gilt (statt fester Pausen)

from sportstaettenatlas import modell
from sportstaettenatlas.bestand import gebiete as gb
from sportstaettenatlas.hilfen import Kontext
from sportstaettenatlas.webseite import bauen as seite

WURZEL = Path(__file__).resolve().parents[1]
UMFRAGE = "https://umfrage.example/index.php/1"

ORGANISATIONEN = [
    {"id": "o-tus", "name": "TuS Berg", "typ": "Sonstiger Sportverein"},
    {"id": "o-berg", "name": "Ortsgemeinde Berg (VG Tal)", "typ": "Ortsgemeinde"},
    {"id": "o-bergen", "name": "Ortsgemeinde Bergen", "typ": "Ortsgemeinde"},
    {
        "id": "o-vg",
        "name": "Verbandsgemeinde Tal",
        "typ": "Verbandsgemeinde",
        "weitere_namen": ["VG Tal"],
    },
]
BESTAND = [
    {
        "id": "11111111-1111-4111-8111-111111111111",
        "name": "Sportplatz Berg",
        "kategorie": "Sportplatz",
        "adresse": {"strasse": "Am Weg", "hausnummer": "1", "plz": "56068", "ort": "Berg"},
        "lage": {"lon": 7.5938, "lat": 50.3512},
        "betreiber": "TuS Berg",
        "sportkomplex": "dddddddd-4444-4444-8444-444444444444",
        "sportarten": ["Fußball"],
        "anlagen": [
            {
                "id": "aaaaaaaa-1111-4111-8111-111111111111",
                "typ": "Großspielfeld",
                "sportarten": ["Fußball"],
            },
            {"id": "bbbbbbbb-2222-4222-8222-222222222222", "typ": "Rundlaufbahn"},
        ],
    },
    {
        "id": "22222222-2222-4222-8222-222222222222",
        "name": "Tennisanlage Bergen",
        "kategorie": "Tennissportstätte",
        "lage": {"lon": 7.7012, "lat": 50.4034},
        "sportkomplex": "dddddddd-4444-4444-8444-444444444444",
        "sportarten": ["Tennis"],
        "anlagen": [{"id": "cccccccc-3333-4333-8333-333333333333", "typ": "Tennisplatz"}],
    },
    {  # ohne Sportkomplex und ohne Anlagen
        "id": "33333333-3333-4333-8333-333333333333",
        "name": "Bolzplatz Tal",
        "kategorie": "Sportplatz",
        "lage": {"lon": 7.8023, "lat": 50.2045},
    },
]
SID = BESTAND[0]["id"]
KOMPLEX = {"id": "dddddddd-4444-4444-8444-444444444444", "name": "Sportzentrum Berg"}
T3 = "33333333-3333-4333-8333-333333333333"
STUETZPUNKTE = [
    {  # über den Sportkomplex: Sportplatz Berg und Tennisanlage Bergen
        "id": "eeeeeeee-5555-4555-8555-555555555555",
        "name": "Bundesstützpunkt Tennis Berg",
        "art": "Bundesstützpunkt",
        "sportarten": ["Tennis"],
        "gueltig_bis": "2098-12-31",
        "sportkomplexe": [KOMPLEX["id"]],
    },
    {
        "id": "eeeeeeee-6666-4666-8666-666666666666",
        "name": "Landesstützpunkt Fußball Tal",
        "art": "Landesstützpunkt",
        "sportarten": ["Fußball"],
        "gueltig_bis": "2020-12-31",
        "sportstaetten": [T3],
    },
]


def _leaflet() -> Path:
    """Leaflet lokal: aus docs/vendor, sonst einmal nach results/cache geladen."""
    for ordner in (
        WURZEL / "docs" / "vendor" / "leaflet",
        WURZEL / "results" / "cache" / "leaflet",
    ):
        if all((ordner / d).exists() for d in seite.LEAFLET_DATEIEN):
            return ordner
    ziel = WURZEL / "results" / "cache" / "leaflet"
    if not seite.leaflet_lokal(ziel):
        pytest.skip("Leaflet nicht verfügbar (kein docs/vendor, kein Netz)")
    return ziel


class _Leise(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):  # keine Zeile je Anfrage in der Testausgabe
        pass


def _rechteck(ars, name, bez, w, s, o, n):
    return {
        "type": "Feature",
        "properties": {"ars": ars, "name": name, "bez": bez},
        "geometry": {"type": "Polygon", "coordinates": [[[w, s], [o, s], [o, n], [w, n], [w, s]]]},
    }


def _ebene(*features):
    return {"type": "FeatureCollection", "features": list(features)}


# Ein Kreis mit einer Gemeinde, darin alle drei Sportstätten (synthetisch, ein Rechteck)
GEBIETE = {
    "kreis": _ebene(_rechteck("071370000000", "Kreis Berg", "Landkreis", 7.5, 50.1, 7.9, 50.5)),
    "vg": _ebene(_rechteck("071375001000", "VG Berg", "Verbandsgemeinde", 7.5, 50.1, 7.9, 50.5)),
    "gemeinde": _ebene(_rechteck("071375001001", "Bergland", "Ortsgemeinde", 7.5, 50.1, 7.9, 50.5)),
}


def _punkt(lon, lat, **props):
    geometrie = {"type": "Point", "coordinates": [lon, lat]}
    return {"type": "Feature", "geometry": geometrie, "properties": props}


# Ergebnis des ALKIS-Abgleichs (synthetisch): eine ALKIS-Sportstätte mit einer Anlage, der
# Sportplatz des Bestands ist zugeordnet
GEMEINDE = "071375001001"
ALKIS = (
    "ALKIS-Abgleich",
    {
        "sportanlagen.geojson": _ebene(
            _punkt(7.6501, 50.3001, typ="Großspielfeld", sportstaette_id="ST000001", ars=GEMEINDE),
            _punkt(7.6601, 50.3101, typ="Großspielfeld", sportstaette_id="ST000002", ars=GEMEINDE),
            _punkt(7.6701, 50.3201, typ="Kleinspielfeld", sportstaette_id="ST000003", ars=GEMEINDE),
        ),
        "sportstaetten.geojson": _ebene(
            _punkt(
                7.6501, 50.3001, sportstaette_id="ST000001", kategorie="Sportplatz", ars=GEMEINDE
            ),
            # laut Befund (daten/abgleich/alkis.csv) keine Sportstätte
            _punkt(
                7.6601,
                50.3101,
                sportstaette_id="ST000002",
                name="Festplatz",
                typ="Sportplatz",
                befund="keine Sportstätte",
                befund_datum="2026-01-02",
                verifikation_stufe="nur ALKIS",
                ars=GEMEINDE,
            ),
            # Befund „unklar“: bleibt meldbar
            _punkt(
                7.6701,
                50.3201,
                sportstaette_id="ST000003",
                name="Schulhof",
                typ="Sportplatz",
                befund="unklar",
                befund_datum="2026-01-03",
                verifikation_stufe="nur ALKIS",
                ars=GEMEINDE,
            ),
        ),
        "atlas_abgleich.geojson": _ebene(
            _punkt(7.5938, 50.3512, status="zugeordnet", atlas_name="Sportplatz Berg", ars=GEMEINDE)
        ),
        "zusammenfassung.json": {
            "status": ["zugeordnet", "nah", "nicht in ALKIS"],
            "je_gemeinde": {},
            "ohne_gemeinde": [1, 0, 0],
        },
    },
    {},
)


def _schulen():
    """Ergebnis des Datenabgleichs Schulen (synthetisch): eine Schule neben dem Sportplatz Berg,
    eine ohne Sportstätte im Umkreis, eine ohne Lage."""
    from sportstaettenatlas.abgleich.schulen import umkreis as schulabgleich

    def schule(nr, name, lat, lon):
        return {
            "schulnummer": nr,
            "name": name,
            "schulart": "GS",
            "strasse": "Am Weg 2",
            "plz": "56068",
            "ort": "Berg",
            "url": "",
            "lat": lat,
            "lon": lon,
            "lage_quelle": "Adresse",
        }

    schulen = [
        schule("90001", "Grundschule Berg", 50.3515, 7.5940),
        schule("90002", "Grundschule Einöde", 50.3300, 7.6500),
        schule("90003", "Grundschule Ohneort", None, None),
    ]
    dateien, _ = schulabgleich.webdaten(schulen, BESTAND, [], lambda lon, lat: GEMEINDE)
    return ("Schulen", dateien, {})


def _regeln():
    """Regelverstöße (synthetisch): Sportstätte, Sportanlage, Organisation, Sportkomplex und
    eine Sportstätte außerhalb des Landes (fällt beim Bauen weg)."""
    from sportstaettenatlas.bestand.pruefung import fuer_webseite

    kreis = "daten/RP/07137-mayen-koblenz"
    zeilen = [
        (
            f"{kreis}/{SID}/{SID}_meta.json",
            "Sportplatz Berg",
            "Ort",
            "adresse.ort: liegt nicht in Berg",
        ),
        (
            f"{kreis}/{SID}/aaaaaaaa-1111-4111-8111-111111111111.json",
            "Großspielfeld – Sportplatz Berg",
            "Anlagentyp",
            "lux: passt nicht zum Typ",
        ),
        (
            "daten/organisationen/RP/ohne-art/o-tus.json",
            "TuS Berg",
            "Organisation ohne Art",
            "typ: Art der Organisation fehlt",
        ),
        (
            f"{kreis}/sportkomplexe/{KOMPLEX['id']}.json",
            "Sportzentrum Berg",
            "Ausdehnung des Sportkomplexes",
            "sportstaetten: 1,3 km auseinander",
        ),
        (
            "daten/outside/NW/eeee/eeee_meta.json",
            "Halle Köln",
            "Doppelung",
            "name: wie „Halle Köln 2“ (12 m)",
        ),
    ]
    return ("Regelverstöße", {"regelverstoesse.json": fuer_webseite(zeilen, "2026-12-07")}, {})


def _versorgung():
    """Versorgung je Kreis (synthetisch): der Kreis Berg mit 20 000 Einwohnern."""
    from sportstaettenatlas.analysen import versorgung

    ew = {
        "abruf": "2026-01-15",
        "kreise": {"07137": {"name": "Kreis Berg", "bez": "Landkreis", "ewz": 20000, "kfl": 800.0}},
    }
    dateien = {
        "kreise.json": versorgung.kennzahlen(BESTAND, gb.Zuordnung(GEBIETE["gemeinde"]).ars, ew)
    }
    return (versorgung.TITEL, dateien, versorgung.DATEIEN)


def _erreichbarkeit():
    """Erreichbarkeit (synthetisch): eine bewohnte Zelle 1 km östlich des Sportplatzes Berg."""
    import pyproj

    from sportstaettenatlas.analysen import erreichbarkeit as er

    x, y = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:3035", always_xy=True).transform(
        BESTAND[0]["lage"]["lon"], BESTAND[0]["lage"]["lat"]
    )
    gitter = er.im_land([(x + 1000, y, 120)], GEBIETE["gemeinde"])
    assert gitter["gemeinden"] == ["071375001001"]
    return (er.TITEL, *er.auf_seite(Kontext(BESTAND, None, "rp"), {er.GESPEICHERT: gitter}))


@pytest.fixture(scope="module")
def url(tmp_path_factory):
    docs = tmp_path_factory.mktemp("docs")
    shutil.copytree(_leaflet(), docs / "vendor" / "leaflet")
    seite.schreibe_webseite(
        docs,
        bestand=BESTAND,
        organisationen=ORGANISATIONEN,
        sportkomplexe=[KOMPLEX],
        stuetzpunkte=STUETZPUNKTE,
        gebiete=GEBIETE,
        ars_von=gb.Zuordnung(GEBIETE["gemeinde"]).ars,
        abgleich={"alkis": ALKIS, "schulen": _schulen(), "regeln": _regeln()},
        analysen={"versorgung": _versorgung(), "erreichbarkeit": _erreichbarkeit()},
        versionen=(
            {BESTAND[0]["id"]: ("2026-03-01", f"daten/RP/k1/{BESTAND[0]['id']}")},
            "https://github.com/beispiel/atlas/tree/main/",
        ),
        datenstand="2026-12-16",
    )
    konfig = docs / "konfig.js"
    konfig.write_text(
        konfig.read_text("utf-8").replace('vorschlag_url: ""', f'vorschlag_url: "{UMFRAGE}"'),
        "utf-8",
    )
    handler = functools.partial(_Leise, directory=str(docs))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/"
    server.shutdown()


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as p:
        try:
            # Kein Netz außer dem Testserver: Namen anderer Hosts lösen nicht auf. Das greift auch
            # dort, wo die Sperre über route() eine Anfrage nicht abfängt (Kacheln von basemap.de)
            b = p.chromium.launch(
                args=[
                    "--no-proxy-server",
                    "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
                ]
            )
        except Exception as exc:  # noqa: BLE001 – Chromium nicht installiert
            pytest.skip(
                f"Chromium nicht verfügbar ({exc.__class__.__name__}): playwright install chromium"
            )
        yield b
        b.close()


@pytest.fixture
def oeffne(browser, url):
    """oeffne("#ansicht=…") → Seite, fertig geladen. Jeder JavaScript-Fehler lässt den Test
    scheitern; window.open merkt sich die Adresse, statt einen Tab zu öffnen."""
    kontext = browser.new_context(viewport={"width": 1400, "height": 1000})
    kontext.route("https://**", lambda r: r.abort())
    fehler: list[str] = []

    def oeffne_(hash_: str = "", erweitert: bool = True):
        page = kontext.new_page()
        page.on("pageerror", lambda e: fehler.append(str(e)))
        # erweitert: die erweiterte Suche (Filter) offen, wie zuletzt im Browser gewählt
        page.add_init_script(
            "window.__url = null; window.open = u => { window.__url = u; };"
            "Element.prototype.scrollIntoView = function () {};"
            "try { localStorage.setItem('sportstaettenatlas.erweiterteSuche', "
            + ("'1'" if erweitert else "'0'")
            + "); } catch (e) {}"
        )
        # Was beim Laden schiefgeht (Konsole, fehlgeschlagene oder fehlende eigene Dateien),
        # steht in der Meldung, falls die Seite nicht fertig wird
        meldungen: list[str] = []
        page.on(
            "console",
            lambda m: (
                meldungen.append(f"Konsole {m.type}: {m.text}")
                if m.type in ("error", "warning")
                else None
            ),
        )
        page.on(
            "requestfailed",
            lambda r: (
                None
                if r.url.startswith("https://")  # absichtlich gesperrt (Kacheln, Dienste)
                else meldungen.append(f"fehlgeschlagen: {r.url} ({r.failure})")
            ),
        )
        page.on(
            "response",
            lambda r: meldungen.append(f"HTTP {r.status}: {r.url}") if r.status >= 400 else None,
        )
        # nicht auf „load“ warten: das hängt an Bildern und Kacheln; fertig ist die Seite,
        # wenn #laden verschwindet
        page.goto(url + hash_, wait_until="domcontentloaded")
        try:
            page.wait_for_selector("#laden", state="hidden", timeout=30_000)
        except sync_api.TimeoutError:
            pytest.fail("Seite nicht fertig geladen:\n" + "\n".join([*meldungen, *fehler]))
        page.evaluate(_ALLE_EXPORTE)
        return page

    yield oeffne_
    kontext.close()
    assert fehler == [], fehler


# Die Seite besteht aus ES-Modulen: Für die Tests stehen ihre Exporte (live, als Getter) auch
# auf window (auch vor gleichnamigen Elementen wie #karte), damit page.evaluate("ANSICHTEN…")
# sie erreicht – dieselben Instanzen wie in der Seite, denn import() geht über ihre Import-Map.
_ALLE_EXPORTE = """async () => {
  const karte = JSON.parse(document.querySelector('script[type=importmap]').textContent).imports;
  for (const pfad of Object.keys(karte)) {
    const ns = await import(pfad);
    for (const k of Object.keys(ns)) {
      if (!(k in window) || window[k] instanceof Element) Object.defineProperty(window, k, { get: () => ns[k], configurable: true });
    }
  }
}"""


def _gesendet(page) -> dict:
    """Der Vorschlag, den das Formular an die Umfrage übergeben hat."""
    u = page.evaluate("window.__url")
    assert u and u.startswith(UMFRAGE), page.inner_text("#v-fehler")
    return json.loads(dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(u).query))["data"])


BEGRUENDUNG = "Stimmt so (Test)"


def _senden(page) -> None:
    """„Vorschlag prüfen“ (bzw. „Sportstätte übernehmen“) und, wenn der Prüfschritt kommt,
    „An LimeSurvey übergeben“ – meldet er neue Regelverstöße, mit einer Begründung."""
    page.click(".knopf-gross")  # prüft ohne Verzögerung
    if page.locator("#v-pruefschritt").is_visible():
        if page.locator("#v-begruendung").is_visible():
            page.fill("#v-begruendung", BEGRUENDUNG)
        page.click("#v-uebergeben")


def _maus_bis(page, wohin, bedingung: str, versuche: int = 40) -> None:
    """Maus nach wohin bewegen, bis die Bedingung gilt. Leaflets Canvas übergeht Bewegungen
    in den 32 ms nach einem Darüberfahren; darum wird die Bewegung wiederholt (1 px daneben)."""
    x, y = wohin
    for i in range(versuche):
        page.mouse.move(x + i % 2, y)
        try:
            page.wait_for_function(bedingung, timeout=100)
            return
        except sync_api.TimeoutError:
            pass
    assert page.evaluate(bedingung), bedingung


def _karte_ruhig(page) -> None:
    """Bis die Karte nicht mehr zoomt oder schiebt und die Haufen neu gezeichnet sind."""
    page.wait_for_function(
        "!karte._animatingZoom && !(karte._panAnim && karte._panAnim._inProgress)"
    )
    page.evaluate("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")


# --- Ansichten -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("hash_", "wo", "text"),
    [
        ("", "#b-zahl", "3 Sportstätten"),
        ("#ansicht=datenmodell", "#seite-datenmodell", "Großspielfeld"),
        ("#ansicht=liste", "#seite-liste table.liste", "Bolzplatz Tal"),
        ("#ansicht=uebersicht", "#seite-uebersicht", "Befüllung"),
        ("#ansicht=abgleich", "#seite-abgleich", "adresse.ort: liegt nicht in Berg"),
        ("#ansicht=analysen", ".panel.filter", "Versorgung je Kreis"),
        ("#ansicht=vorschlag", "#v-form", "Sportstätte"),
    ],
)
def test_ansicht_laedt_ohne_fehler(oeffne, hash_, wo, text):
    """Jede Ansicht zeigt ihren Inhalt; JavaScript-Fehler meldet die Fixture oeffne."""
    page = oeffne(hash_)
    expect(page.locator(wo)).to_be_visible()
    expect(page.locator(wo)).to_contain_text(text)


def test_csv_ohne_formeln(oeffne):
    """CSV-Downloads: Text, den Excel als Formel ausführen würde, bekommt ein ' davor; Zahlen nicht."""
    page = oeffne()
    text = page.evaluate(
        "csvText([['=HYPERLINK(1)', '+x', '@a', '-x', '-5', '+3,5', -2, 'a;b', 'TuS']])"
    )
    assert text == "'=HYPERLINK(1);'+x;'@a;'-x;-5;+3,5;-2;\"a;b\";TuS"


def test_datenstand(oeffne):
    """Oben rechts: das letzte Datenupdate aus daten/datenstand.txt."""
    page = oeffne()
    expect(page.locator("#datenstand")).to_have_text("Letztes Datenupdate: 16.12.2026")
    box_kopf, box = page.locator("#kopf").bounding_box(), page.locator("#datenstand").bounding_box()
    assert box["x"] + box["width"] > box_kopf["x"] + box_kopf["width"] - 40  # rechts


def test_reiter_datenabgleich(oeffne):
    page = oeffne("#ansicht=abgleich")
    reiter = page.locator("#ansichten button").all_inner_texts()
    # Datenabgleich und Analysen vor dem Vorschlag
    assert reiter == [
        "Karte",
        "Datenmodell",
        "Liste",
        "Übersicht",
        "Datenabgleich",
        "Analysen",
        "Vorschlag",
    ]
    expect(page.locator("#ansichten [aria-selected=true]")).to_have_text("Datenabgleich")
    # die Regelverstöße stehen vorn und öffnen sich zuerst, dahinter die Quellen
    expect(page.locator("#seite-abgleich [data-unterseite=regeln]")).to_be_visible()
    expect(page.locator("#abgleichwahl")).to_be_visible()
    assert page.locator("#abgleichwahl button").all_inner_texts() == [
        "Regelverstöße",
        "ALKIS",
        "Schulen",
    ]
    page.click("#abgleichwahl [data-unter=alkis]")
    expect(page.locator(".panel.filter h1")).to_have_text("ALKIS-Abgleich")
    page.click("#ansichten [data-ansicht=liste]")
    expect(page.locator(".panel.filter h1")).to_have_count(0)


def test_alkis_als_liste(oeffne):
    page = oeffne("#ansicht=abgleich&quelle=alkis")
    page.click("[data-alkis-modus=liste]")
    liste = page.locator("#seite-abgleich")
    expect(liste).to_be_visible()
    assert page.evaluate("location.hash") == "#ansicht=abgleich&quelle=alkis&modus=liste"
    # Gruppen mit Zahlen; vorgewählt „Nur in ALKIS“ (die synthetische ALKIS-Sportstätte)
    gruppen = liste.locator(".teile button").all_inner_texts()
    assert [g.split()[0] for g in gruppen] == [
        "Bestätigt",
        "Bestätigt",  # – aber nicht aktuell (im Atlas stillgelegt)
        "Lage",
        "Nicht",
        "Nur",
        "Fehler",
        "Unklar",
    ]
    assert "aber nicht aktuell" in gruppen[1]
    # eine ALKIS-Sportstätte, deren Atlas-Eintrag stillgelegt ist, kommt in diese Gruppe
    z = page.evaluate(
        """alkisZeilen({features: [{type: "Feature", geometry: null, properties: {sportstaette_id: "a9",
        lat: 50.1, lon: 7.6, typ: "Sporthalle", atlas_name: "Alte Halle", atlas_id: "s9",
        verifikation_stufe: "bestätigt – aber nicht aktuell"}}]}, {features: []})[0]"""
    )
    assert (z["gruppe"], z["name"], z["atlas"]) == ("nichtaktuell", "Alte Halle", "s9")
    assert z["hinweis"] == "im Atlas stillgelegt; ALKIS: Sporthalle"
    zeile = liste.locator("tbody tr").first
    expect(zeile).to_contain_text("Sportplatz")
    expect(zeile).to_contain_text("Bergland")  # Gemeinde
    expect(zeile.locator("[data-vorschlag-alkis]")).to_have_text("als neue Sportstätte vorschlagen")
    # Suche ohne Treffer, dann zurück
    page.fill("#seite-abgleich [data-f=q]", "gibt es nicht")
    expect(liste.locator("tbody")).to_contain_text("Keine Einträge.")
    page.fill("#seite-abgleich [data-f=q]", "")
    # CSV der Auswahl
    with page.expect_download() as d:
        page.click("#seite-abgleich [data-csv]")
    text = Path(d.value.path()).read_text("utf-8-sig")
    assert text.splitlines()[0] == "gruppe;name;typ;gemeinde;hinweis;lat;lon;alkis_id;atlas_id"
    assert text.splitlines()[1].startswith("Nur in ALKIS;")
    # „Karte“ springt zum Eintrag zurück auf die Karte
    zeile.locator("[data-liste-zeile]").click()
    expect(liste).to_be_hidden()
    expect(page.locator(".panel.filter h1")).to_have_text("ALKIS-Abgleich")
    assert page.evaluate("karte.getZoom()") == 17
    assert page.evaluate("location.hash") == "#ansicht=abgleich&quelle=alkis"
    # Adresse mit Liste und Gruppe öffnet die Liste
    page = oeffne("#ansicht=abgleich&quelle=alkis&modus=liste&gruppe=bestaetigt")
    expect(page.locator("#seite-abgleich .teile [aria-pressed=true]")).to_contain_text("Bestätigt")


def test_alkis_als_neue_sportstaette(oeffne):
    """Der Link in der ALKIS-Liste öffnet das Formular mit Kategorie, Lage und Anmerkung."""
    page = oeffne("#ansicht=abgleich&quelle=alkis&modus=liste&gruppe=nur")
    page.locator("#seite-abgleich [data-vorschlag-alkis=ST000001]").click()
    expect(page.locator("#ansichten [aria-selected=true]")).to_have_text("Vorschlag")
    expect(page.locator("select[name=kategorie]")).to_have_value("Sportplatz")
    expect(page.locator("textarea[name=anmerkung]")).to_have_value(
        re.compile("^Aus ALKIS übernommen")
    )
    page.fill("input[name=name]", "Platz aus ALKIS")
    _senden(page)
    d = _gesendet(page)
    assert modell.pruefe(modell.Vorschlag, d) == []
    assert d["art"] == "neu" and d["sportstaette"]["lage"] == {"lat": 50.3001, "lon": 7.6501}


def test_gemeinde_waehlen(oeffne):
    """Hat ein Kreis mehrere Gemeinden, steht dahinter ihre Auswahl; bei einer bleibt sie weg."""
    page = oeffne()
    page.select_option("#g-kreis", "07137")
    expect(page.locator("#g-kommune")).to_be_hidden()

    def zweite_gemeinde(route):
        d = route.fetch().json()
        (eine,) = [e for e in d["eintraege"] if e["e"] == "gemeinde"]
        d["eintraege"].append({**eine, "s": "071375001002", "n": "Talland"})
        route.fulfill(json=d)

    page.route("**/daten/gebiete.json*", zweite_gemeinde)
    page.goto(page.url.split("#")[0])
    page.reload()
    page.wait_for_selector("#laden", state="hidden")
    page.select_option("#g-kreis", "07137")
    gemeinden = page.locator("#g-kommune")
    expect(gemeinden).to_be_visible()
    expect(gemeinden.locator("option")).to_have_text(
        ["alle Gemeinden", "VG Berg – gesamt", "Bergland (Ortsgemeinde)", "Talland (Ortsgemeinde)"]
    )
    gemeinden.select_option("071375001002")
    expect(page.locator("#b-zahl")).to_have_text("0 Sportstätten")
    gemeinden.select_option("071375001001")
    expect(page.locator("#b-zahl")).to_have_text("3 Sportstätten")


def test_fehler_in_alkis_melden(oeffne):
    page = oeffne("#ansicht=abgleich&quelle=alkis&modus=liste&gruppe=fehler")
    liste = page.locator("#seite-abgleich")
    expect(liste.locator("tbody tr")).to_have_count(1)
    expect(liste.locator("tbody tr")).to_contain_text("Befund: keine Sportstätte (2026-01-02)")
    # aus der Gruppe „Nur in ALKIS“ melden; im Formular nur Befund und Lage
    liste.locator(".teile [data-gruppe=nur]").click()
    liste.locator("tbody tr").first.locator("[data-alkis-befund]").click()
    expect(page.locator("#ansichten [aria-selected=true]")).to_have_text("Vorschlag")
    teil = page.locator("#v-teil-quelle")
    expect(teil).to_be_visible()
    expect(page.locator("#v-teil-staette")).to_be_hidden()
    expect(page.locator("#v-karte-teil")).to_be_hidden()
    expect(teil).to_contain_text("50.30010, 7.65010")
    page.click(".knopf-gross")
    assert "Befund: bitte wählen" in page.inner_text("#v-fehler")
    page.check("input[name=quelle-befund][value='gehört zu Sportstätte']")
    page.click(".knopf-gross")
    assert "die Sportstätte im Atlas wählen" in page.inner_text("#v-fehler")
    page.fill("#v-quelle-suche", "Sportplatz Berg")
    page.click("#v-quelle-treffer li[data-st]")
    page.click(".knopf-gross")
    expect(page.locator("#v-pruefschritt ul.saetze")).to_contain_text(
        "gehört zur Sportstätte „Sportplatz Berg“ im Atlas."
    )
    expect(page.locator("#v-regelfolgen")).to_contain_text("keine neuen Auffälligkeiten")
    page.click("#v-uebergeben")
    d = _gesendet(page)
    assert modell.pruefe(modell.Vorschlag, d) == []
    assert d["art"] == "quelle" and d["quelle"] == "alkis"
    assert d["befund"] == "gehört zu Sportstätte" and d["bezugspunkt"] == {
        "lat": 50.3001,
        "lon": 7.6501,
    }
    assert d["sportstaette_id"] == BESTAND[0]["id"]
    # zurück zur Auswahl: die Art „Befund“ verschwindet beim Wechsel
    page.check("input[name=art][value=neu]")
    expect(teil).to_be_hidden()
    expect(page.locator("#v-art-quelle")).to_be_hidden()


def test_schulen_karte_und_liste(oeffne):
    page = oeffne("#ansicht=abgleich&quelle=schulen")
    expect(page.locator(".panel.filter h1")).to_have_text("Schulen")
    assert page.evaluate("location.hash") == "#ansicht=abgleich&quelle=schulen"
    legende = page.locator(".panel.filter")
    expect(legende.locator("[data-n='s:ohne_halle']")).to_have_text("1")
    expect(legende.locator("[data-n='s:fehlt']")).to_have_text("1")
    expect(legende.locator("[data-n='s:nah']")).to_have_text("0")
    page.click("[data-schulen-modus=liste]")
    liste = page.locator("#seite-abgleich [data-unterseite=schulen]")
    expect(liste).to_be_visible()
    expect(page.locator("#seite-abgleich [data-unterseite=alkis]")).to_be_hidden()
    # vorgewählt: keine Sportstätte im Umkreis
    expect(liste.locator("tbody tr")).to_have_count(1)
    expect(liste.locator("tbody tr")).to_contain_text("Grundschule Einöde")
    expect(liste.locator("tbody tr")).to_contain_text("nächste: Sportplatz Berg")
    liste.locator(".teile [data-gruppe=ohne_halle]").click()
    expect(liste.locator("tbody tr")).to_contain_text("Grundschule Berg")
    expect(liste.locator("tbody tr")).to_contain_text("keine Halle in 5 km")
    liste.locator(".teile [data-gruppe=ohne_lage]").click()
    expect(liste.locator("tbody tr")).to_contain_text("Grundschule Ohneort")
    assert "gruppe=ohne_lage" in page.evaluate("location.hash")
    # Wechsel zur ALKIS-Liste: deren Klicks treffen die Schulliste nicht
    page.click("#abgleichwahl [data-unter=alkis]")
    expect(liste).to_be_hidden()


def test_unterreiter_beginnen_ohne_zustand_der_anderen(oeffne):
    """Die Adresse beim Laden gilt nur für den Unterreiter, den sie nennt: Liste, Gruppe und
    Suche der ALKIS-Liste kommen nicht in die Schulen oder die Regelverstöße."""
    page = oeffne("#ansicht=abgleich&quelle=alkis&modus=liste&gruppe=unklar&q=xyz")
    expect(page.locator("#seite-abgleich [data-unterseite=alkis]")).to_be_visible()
    page.click("#abgleichwahl [data-unter=schulen]")
    expect(page.locator(".panel.filter h1")).to_have_text("Schulen")  # Karte, nicht Liste
    assert page.evaluate("location.hash") == "#ansicht=abgleich&quelle=schulen"
    page.click("#abgleichwahl [data-unter=regeln]")
    expect(page.locator("#seite-abgleich [data-unterseite=regeln] [data-f=q]")).to_have_value("")
    # auch ein anderer Reiter vorher gibt nichts weiter
    page = oeffne("#ansicht=liste&q=xyz")
    page.click("#ansichten [data-ansicht=abgleich]")
    expect(page.locator("#seite-abgleich [data-unterseite=regeln] [data-f=q]")).to_have_value("")
    assert "q=" not in page.evaluate("location.hash")


def test_schule_ausnahme_melden(oeffne):
    page = oeffne("#ansicht=abgleich&quelle=schulen&modus=liste")
    page.locator("#seite-abgleich [data-unterseite=schulen] [data-schule-ausnahme]").first.click()
    teil = page.locator("#v-teil-quelle")
    expect(teil).to_be_visible()
    expect(teil).to_contain_text("90002")
    expect(page.locator("#v-quelle-titel")).to_have_text("Ausnahme für eine Schule melden")
    expect(page.locator("#v-karte-teil")).to_be_hidden()
    # Lage korrigieren: die Karte erscheint, vorbelegt mit der bisherigen Lage
    page.check("input[name=quelle-befund][value='Lage korrigiert']")
    expect(page.locator("#v-karte-teil")).to_be_visible()
    page.check("input[name=quelle-befund][value='nutzt Sportstätte']")
    expect(page.locator("#v-karte-teil")).to_be_hidden()
    page.fill("#v-quelle-suche", "Sportplatz Berg")
    page.click("#v-quelle-treffer li[data-st]")
    page.click(".knopf-gross")
    expect(page.locator("#v-pruefschritt ul.saetze")).to_contain_text(
        "Ausnahme für die Schule „Grundschule Einöde“: nutzt die Sportstätte „Sportplatz Berg“."
    )
    page.click("#v-uebergeben")
    d = _gesendet(page)
    assert modell.pruefe(modell.Vorschlag, d) == []
    assert d == {
        "version": 1,
        "art": "quelle",
        "quelle": "schulen",
        "befund": "nutzt Sportstätte",
        "eintrag": "90002",
        "sportstaette_id": BESTAND[0]["id"],
    }


def test_versorgung_je_kreis(oeffne):
    page = oeffne("#ansicht=analysen")
    expect(page.locator("#ansichten [aria-selected=true]")).to_have_text("Analysen")
    panel = page.locator(".panel.filter")
    expect(panel.locator("h1")).to_have_text("Versorgung je Kreis")
    n = len(BESTAND)  # alle synthetischen Sportstätten liegen im Kreis Berg
    expect(panel.locator(".landwert")).to_contain_text(f"{n / 2:.2f}".replace(".", ","))
    # Kennzahl wählen, Tabelle zeigen
    panel.locator("[data-kennzahl]").select_option("spielfeld")
    assert "kennzahl=spielfeld" in page.evaluate("location.hash")
    panel.locator("[data-tabelle]").click()
    tabelle = page.locator("#seite-analysen table.versorgung")
    expect(tabelle).to_be_visible()
    kopf = tabelle.locator("thead th").all_inner_texts()
    assert kopf[:3] == ["Kreis", "Einwohner", "Sportstätten"] and kopf[-2] == "Anlagen: Spielfelder"
    zeile = tabelle.locator("tbody tr").first
    expect(zeile).to_contain_text("Kreis Berg")
    expect(zeile).to_contain_text("20.000")
    expect(tabelle.locator("tfoot")).to_contain_text("Land gesamt")
    assert "modus=tabelle" in page.evaluate("location.hash")
    page.click("#seite-analysen [data-versorgung-modus]")
    expect(page.locator("#seite-analysen")).to_be_hidden()
    expect(panel.locator("h1")).to_have_text("Versorgung je Kreis")


def test_erreichbarkeit(oeffne):
    page = oeffne("#ansicht=analysen&analyse=erreichbarkeit&art=grossspielfeld")
    panel = page.locator(".panel.filter")
    expect(panel.locator("h1")).to_have_text("Erreichbarkeit")
    # die einzige Zelle liegt etwa 1 km vom Großspielfeld entfernt
    expect(panel.locator(".landwert")).to_contain_text(
        "im Mittel 1,0 km Luftlinie, 100 % der Einwohner bis 2 km"
    )
    # dunkel heißt „gut“: beim Abstand die kleinste Stufe am dunkelsten, bei der Versorgung die größte
    assert page.evaluate("[farbe(0, 5, true), farbe(4, 5, true), farbe(4, 5)]") == page.evaluate(
        "[STUFEN[4], STUFEN[0], STUFEN[4]]"
    )
    panel.locator("[data-ebene]").select_option("gemeinde")
    assert "ebene=gemeinde" in page.evaluate("location.hash")
    panel.locator("[data-tabelle]").click()
    tabelle = page.locator("#seite-analysen table.erreichbarkeit")
    expect(tabelle).to_be_visible()
    kopf = tabelle.locator("thead th").all_inner_texts()
    assert kopf == [
        "Gemeinde",
        "Einwohner",
        "Ø Abstand (km)",
        "Median (km)",
        "bis 1 km",
        "bis 2 km",
        "bis 5 km",
    ]
    zeile = tabelle.locator("tbody tr").first
    expect(zeile).to_contain_text("Bergland")
    expect(zeile).to_contain_text("120")
    expect(tabelle.locator("tfoot")).to_contain_text("Land gesamt")
    # Hallenbad: keins im Bestand
    page.locator("#seite-analysen [data-art]").select_option("hallenbad")
    expect(tabelle.locator("tbody tr").first.locator("td").nth(2)).to_have_text("–")


def test_alkis_unklar(oeffne):
    page = oeffne("#ansicht=abgleich&quelle=alkis&modus=liste&gruppe=unklar")
    liste = page.locator("#seite-abgleich [data-unterseite=alkis]")
    expect(liste.locator("tbody tr")).to_have_count(1)
    zeile = liste.locator("tbody tr").first
    expect(zeile).to_contain_text("Schulhof")
    expect(zeile).to_contain_text("unklar (2026-01-03)")
    zeile.locator("[data-alkis-befund]").click()
    teil = page.locator("#v-teil-quelle")
    expect(teil).to_be_visible()
    expect(page.locator("#v-quelle-titel")).to_have_text("Befund zu ALKIS melden")
    page.check("input[name=quelle-befund][value='unklar']")
    page.click(".knopf-gross")
    expect(page.locator("#v-pruefschritt ul.saetze")).to_contain_text(
        "ALKIS-Fläche „Schulhof“: unklar, ob es eine Sportstätte ist."
    )
    page.click("#v-uebergeben")
    d = _gesendet(page)
    assert modell.pruefe(modell.Vorschlag, d) == []
    assert d["befund"] == "unklar" and d["bezugspunkt"] == {"lat": 50.3201, "lon": 7.6701}


def test_alkis_karte_filter_befund(oeffne):
    """Auf der Karte lassen sich die Einträge nach Befund filtern (wie die Gruppen der Liste)."""
    page = oeffne("#ansicht=abgleich&quelle=alkis")
    panel = page.locator(".panel.filter")
    expect(panel.locator("h2", has_text="Befund")).to_be_visible()
    for k, text in (("", "ohne Befund"), ("unklar", "unklar (geprüft)"),
                    ("fehler", "Fehler in ALKIS (geprüft)")):  # fmt: skip
        label = panel.locator(f'label:has(input[data-b="{k}"])')
        expect(label).to_contain_text(text)
        expect(label).to_contain_text("1")  # je eine Anlage
    # nur die unklaren: die anderen ausblenden
    panel.locator('input[data-b=""]').uncheck()
    panel.locator('input[data-b="fehler"]').uncheck()
    assert panel.locator('input[data-b="unklar"]').is_checked()


def test_regelverstoesse(oeffne):
    page = oeffne("#ansicht=abgleich&quelle=regeln")
    seite = page.locator("#seite-abgleich [data-unterseite=regeln]")
    expect(seite).to_be_visible()
    # die Sportstätte außerhalb des Landes fehlt
    expect(seite.locator("table.regelverstoesse tbody tr")).to_have_count(4)
    expect(seite).to_contain_text("4 Auffälligkeiten (Stand 2026-12-07)")
    # Filter nach Prüfung: mit der Beschreibung der Regel
    seite.locator('[data-f="pruefung"]').select_option("Ort")
    expect(seite.locator("table.regelverstoesse tbody tr")).to_have_count(1)
    expect(seite).to_contain_text("Die Koordinate liegt in der Gemeinde aus adresse.ort")
    assert "pruefung=Ort" in page.evaluate("location.hash")
    seite.locator('[data-f="pruefung"]').select_option("")
    # je Zeile der passende Link ins Formular; außerhalb des Landes keiner
    links = {
        z.locator("td").nth(1).inner_text().split("\n")[0]: z.locator("td").last.inner_text()
        for z in seite.locator("table.regelverstoesse tbody tr").all()
    }
    assert links == {
        "Sportplatz Berg": "ändern",
        "Großspielfeld – Sportplatz Berg": "Sportanlagen ändern",
        "TuS Berg": "Organisation ändern",
        "Sportzentrum Berg": "Sportkomplex ändern",
    }
    # je Zeile Links in Liste und Karte; für Organisationen keine
    ansehen = {
        z.locator("td").nth(1).inner_text().split("\n")[0]: z.locator("td.ansehen").inner_text()
        for z in seite.locator("table.regelverstoesse tbody tr").all()
    }
    assert ansehen == {
        "Sportplatz Berg": "Liste · Karte",
        "Großspielfeld – Sportplatz Berg": "Liste · Karte",
        "TuS Berg": "",
        "Sportzentrum Berg": "Liste · Karte",
    }
    zeile = seite.locator("table.regelverstoesse tbody tr", has_text="Großspielfeld")
    zeile.locator("[data-zur-liste]").click()
    expect(page.locator("#ansichten [aria-selected=true]")).to_have_text("Liste")
    expect(page.locator("#seite-liste aside.details")).to_contain_text("Sportplatz Berg")
    # die Angaben stehen links neben der Tabelle
    box_d = page.locator("#seite-liste aside.details").bounding_box()
    box_t = page.locator("#seite-liste table.liste").bounding_box()
    assert box_d["x"] + box_d["width"] <= box_t["x"]
    expect(page.locator("#seite-liste details.anlage-details[open]")).to_have_count(1)
    page = oeffne("#ansicht=abgleich&quelle=regeln")
    seite = page.locator("#seite-abgleich [data-unterseite=regeln]")
    seite.locator("table.regelverstoesse tbody tr", has_text="Sportplatz Berg").first.locator(
        "[data-zur-karte]"
    ).click()
    expect(page.locator(".leaflet-popup")).to_contain_text("Sportplatz Berg")
    page = oeffne("#ansicht=abgleich&quelle=regeln")
    seite = page.locator("#seite-abgleich [data-unterseite=regeln]")
    zeile = seite.locator("table.regelverstoesse tbody tr", has_text="Sportzentrum Berg")
    zeile.locator("[data-zur-karte]").click()
    expect(page.locator("#b-zahl")).to_have_text("2 von 3 Sportstätten")
    page = oeffne("#ansicht=abgleich&quelle=regeln")
    seite = page.locator("#seite-abgleich [data-unterseite=regeln]")
    zeile = seite.locator("table.regelverstoesse tbody tr", has_text="Sportzentrum Berg")
    zeile.locator("[data-zur-liste]").click()
    expect(page.locator("#ansichten [aria-selected=true]")).to_have_text("Liste")
    expect(page.locator("#seite-liste table.liste tbody tr.zeile")).to_have_count(2)
    page = oeffne("#ansicht=abgleich&quelle=regeln")
    seite = page.locator("#seite-abgleich [data-unterseite=regeln]")
    seite.locator("[data-komplex-aendern]").click()
    expect(page.locator("#ansichten [aria-selected=true]")).to_have_text("Vorschlag")
    expect(page.locator("input[name=art][value=sportkomplex]")).to_be_checked()
    page = oeffne("#ansicht=abgleich&quelle=regeln")
    page.locator("#seite-abgleich [data-unterseite=regeln] [data-bearbeiten]").first.click()
    expect(page.locator("input[name=art][value=aenderung]")).to_be_checked()
    expect(page.locator("#v-form [name=name]")).to_have_value("Sportplatz Berg")


def test_regelverstoesse_sortieren_und_filtern(oeffne):
    """Spaltenköpfe sortieren (zweiter Klick: absteigend), eine Prüfung in der Zeile filtert;
    beides steht in der Adresse."""
    page = oeffne("#ansicht=abgleich&quelle=regeln")
    seite = page.locator("#seite-abgleich [data-unterseite=regeln]")
    zeilen = seite.locator("table.regelverstoesse tbody tr")
    spalte = lambda i: [z.locator("td").nth(i).inner_text().split("\n")[0] for z in zeilen.all()]
    kopf = seite.locator("th[data-sort=pruefung]")
    expect(kopf).to_have_attribute("aria-sort", "none")
    alle = zeilen.count()
    kopf.locator("button").click()
    expect(kopf).to_have_attribute("aria-sort", "ascending")
    auf = spalte(0)
    assert auf == sorted(auf, key=str.lower) and len(set(auf)) > 1
    page.keyboard.press("Enter")  # der Kopf behält den Fokus
    expect(kopf).to_have_attribute("aria-sort", "descending")
    assert spalte(0) == sorted(auf, key=str.lower, reverse=True)
    seite.locator("th[data-sort=name] button").click()
    assert spalte(1) == sorted(spalte(1), key=str.lower)
    # Filter aus der Zeile
    name = spalte(0)[0]
    zeilen.first.locator("[data-pruefung]").click()
    assert set(spalte(0)) == {name}
    assert seite.locator("select[data-f=pruefung]").input_value() == name
    adresse = page.evaluate("location.hash")
    assert "pruefung=" in adresse and "rsort=name" in adresse
    # dieselbe Ansicht über die Adresse
    page = oeffne(adresse)
    seite = page.locator("#seite-abgleich [data-unterseite=regeln]")
    zeilen = seite.locator("table.regelverstoesse tbody tr")
    expect(seite.locator("th[data-sort=name]")).to_have_attribute("aria-sort", "ascending")
    assert set(spalte(0)) == {name}
    seite.locator("button", has_text="alle Prüfungen zeigen").click()
    expect(zeilen).to_have_count(alle)


def test_keine_regelverstoesse(oeffne):
    """Ohne Verstöße: die Liste der geprüften Regeln."""
    page = oeffne()
    page.route(
        "**/abgleich/regeln/regelverstoesse.json",
        lambda r: r.fulfill(
            json={
                "stand": "2026-12-07",
                "verstoesse": [],
                "regeln": [
                    {
                        "name": "Datenmodell",
                        "beschreibung": "Pflichtfelder, `braucht`",
                        "modell": True,
                    },
                    {
                        "name": "Ort",
                        "beschreibung": "Die Koordinate liegt in der Gemeinde.",
                        "modell": False,
                    },
                ],
            }
        ),
    )
    page.evaluate("location.hash = '#ansicht=abgleich&quelle=regeln'")
    page.reload()
    seite = page.locator("#seite-abgleich [data-unterseite=regeln]")
    expect(seite).to_contain_text(
        "Keine Regelverstöße (Stand 2026-12-07). Geprüft werden diese 2 Regeln:"
    )
    expect(seite.locator("table.regeln tbody tr")).to_have_count(2)
    expect(seite.locator("table.regeln code")).to_have_text("braucht")


def test_befund_im_popup(oeffne):
    page = oeffne("#ansicht=abgleich&quelle=alkis")
    page.evaluate("karte.setView([50.3101, 7.6601], 17)")
    _karte_ruhig(page)
    texte = page.evaluate(
        """() => { const out = []; karte.eachLayer(l => { const p = l.getPopup && l.getPopup();
          const t = l.getTooltip && l.getTooltip(); for (const x of [p, t]) if (x) {
            let c = x.getContent(); if (typeof c === "function") c = c(l);
            out.push(typeof c === "string" ? c : c.outerHTML || ""); } });
          return out; }"""
    )
    fehler = [t for t in texte if "Fehler in ALKIS: keine Sportstätte" in t]
    assert fehler and "2026-01-02" in fehler[0] and "data-alkis-befund" not in fehler[0]
    offen = [t for t in texte if "data-alkis-befund" in t]
    assert offen and "Befund zu ALKIS melden" in offen[0]


def test_koordinaten_mit_google_maps_und_luftbild(oeffne):
    page = oeffne()
    zeile = page.evaluate("koord(50.4555, 7.2885)")
    assert "google.com/maps?q=50.455500%2C%207.288500" in zeile and ">Luftbild</a>" in zeile
    assert ">Umgebung</a>" in zeile
    # Umgebung: fünfmal so groß wie das nahe Luftbild, gleiche Mitte
    breite = [
        float(b[3]) - float(b[1])
        for b in (
            urllib.parse.parse_qs(
                urllib.parse.urlsplit(page.evaluate(f"luftbildUrl(50.4555, 7.2885{m})")).query
            )["BBOX"][0].split(",")
            for m in ("", ", 500")
        )
    ]
    assert abs(breite[1] / breite[0] - 5) < 1e-2  # BBOX mit 6 Nachkommastellen
    url = page.evaluate("luftbildUrl(50.4555, 7.2885)")
    assert url.startswith("https://geo4.service24.rlp.de/wms/rp_dop20.fcgi?")
    bbox = [
        float(x)
        for x in urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)["BBOX"][0].split(",")
    ]
    assert (
        abs((bbox[0] + bbox[2]) / 2 - 7.2885) < 1e-6
        and abs((bbox[1] + bbox[3]) / 2 - 50.4555) < 1e-6
    )
    assert round((bbox[3] - bbox[1]) * 111320) == 200  # etwa 200 m hoch


def test_sportkomplex_im_popup_und_formular(oeffne):
    page = oeffne()
    zeile = page.evaluate(f"komplexZeile('{KOMPLEX['id']}', '{SID}')")
    assert "<b>Sportzentrum Berg</b>" in zeile and 'data-details="22222222' in zeile
    assert "Sportplatz Berg" not in zeile  # die Sportstätte selbst steht nicht in der Liste
    page.evaluate(f"ANSICHTEN.vorschlag.bearbeite('{SID}')")
    feld = page.locator('#seite-vorschlag select[name="sportkomplex"]')
    assert feld.input_value() == KOMPLEX["id"]
    assert feld.locator("option:checked").inner_text().startswith("Sportzentrum Berg")
    # neue Sportstätte mitten im Komplex: er steht zur Auswahl, gewählt ist keiner
    page.evaluate("ANSICHTEN.vorschlag.neu({ lage: { lat: 50.3773, lon: 7.6475 } })")
    assert feld.input_value() == ""
    assert [o.split(" (")[0] for o in feld.locator("option").all_inner_texts()] == [
        "kein Sportkomplex",
        "Sportzentrum Berg",
        "+ neuer Sportkomplex …",
    ]


def test_uebersicht_zeigt_bestand_und_befuellung(oeffne):
    page = oeffne("#ansicht=uebersicht")
    titel = page.locator("#seite-uebersicht h2.teil-titel").all_inner_texts()
    assert titel == ["Bestand", "Befüllung"]
    kacheln = dict(
        zip(
            page.locator("#seite-uebersicht .kachel .label").all_inner_texts(),
            page.locator("#seite-uebersicht .kachel .wert").all_inner_texts(),
            strict=True,
        )
    )
    assert kacheln["Sportstätten"] == "3" and kacheln["Sportanlagen"] == "3"
    assert kacheln["Sportkomplexe"] == "1"
    assert (
        kacheln["Olympiastützpunkte"],
        kacheln["Bundesstützpunkte"],
        kacheln["Landesstützpunkte"],
    ) == ("0", "1", "1")
    page.select_option("[data-u-sport]", "Tennis")
    expect(
        page.locator("#seite-uebersicht .kachel:has(.label:text-is('Sportstätten')) .wert")
    ).to_have_text("1")
    kacheln = dict(
        zip(
            page.locator("#seite-uebersicht .kachel .label").all_inner_texts(),
            page.locator("#seite-uebersicht .kachel .wert").all_inner_texts(),
            strict=True,
        )
    )
    assert kacheln["Sportstätten"] == "1" and kacheln["Bundesstützpunkte"] == "1"
    assert kacheln["Landesstützpunkte"] == "0"
    # Befüllung auch der Sportkomplexe und Organisationen (mit Sportart: nur die der Auswahl)
    assert kacheln["Angaben Sportkomplexe"] == "20 %"  # nur der Name von fünf Feldern
    org = page.locator(".kachel:has(.label:text-is('Angaben Organisationen')) .zusatz")
    assert org.inner_text() == "keine zu dieser Auswahl"  # die Tennisanlage ohne Betreiber
    page.select_option("[data-u-sport]", "Fußball")
    expect(org).to_contain_text("bei 1 Organisation,")  # TuS Berg betreibt den Sportplatz
    page.select_option("[data-u-sport]", "")
    expect(org).to_contain_text("bei 4 Organisationen")  # das ganze Verzeichnis
    h3 = page.locator("#seite-uebersicht section.teil:nth-of-type(2) h3").all_inner_texts()
    assert h3[:4] == ["Sportstätten", "Sportanlagen", "Sportkomplexe", "Organisationen"]
    # auch ohne Sportkomplexe: Auswahl in der Liste und Kachel bleiben
    page.evaluate("SPORTKOMPLEXE.clear()")
    assert 'data-f="komplex"' in page.evaluate("komplexAuswahlHtml('')")


def test_uebersicht_themen_des_bestands(oeffne):
    page = oeffne("#ansicht=uebersicht")
    themen = page.locator("#seite-uebersicht .themen")
    titel = themen.locator(".thema > h3").all_inner_texts()
    # keine Hallen und keine Bäder im Testbestand: diese Themen fehlen
    assert titel == [
        "Baujahr und Sanierung",
        "Spielfelder",
        "Betreiber und Eigentümer",
        "Sportarten",
        "Sportkomplexe und Stützpunkte",
    ]
    expect(themen).to_contain_text("Basis: 0 von 3 Sportanlagen mit Angabe „Baujahr“")
    expect(themen).to_contain_text("Basis: 0 von 1 Spielfeldern mit Angabe „Bodenbelag“")
    # Art des Betreibers je Kategorie: TuS Berg (Verein) betreibt den Sportplatz
    betreiber = themen.locator(".thema:has(h3:text-is('Betreiber und Eigentümer')) .legende").first
    expect(betreiber).to_contain_text("Vereine 1 (33 %)")
    expect(betreiber).to_contain_text("ohne Angabe 2 (67 %)")
    expect(themen).to_contain_text("Fußball")
    # Stützpunkte nach Sportart, die Legende zählt je Ebene
    stp = themen.locator(".thema:has(h3:text-is('Sportkomplexe und Stützpunkte'))")
    expect(stp.locator(".legende")).to_contain_text("Bundesstützpunkte 1")
    expect(stp).to_contain_text("Sportzentrum Berg")
    # Sportart wählen: die Themen folgen
    page.select_option("[data-u-sport]", "Tennis")
    expect(betreiber).to_contain_text("ohne Angabe 1 (100 %)")


def test_liste_filtert_nach_sportart(oeffne):
    page = oeffne("#ansicht=liste")
    assert page.locator("table.liste tr.zeile").count() == 3
    page.select_option('[data-f="sportart"]', "Tennis")
    expect(page.locator("table.liste tr.zeile")).to_have_count(1)
    zeilen = page.locator("table.liste tr.zeile").all_inner_texts()
    assert len(zeilen) == 1 and "Tennisanlage Bergen" in zeilen[0]


def test_liste_zeigt_letzte_aenderung(oeffne):
    """Tag der letzten Änderung aus Git, als Link auf den Ordner bei GitHub (versionen.py)."""
    page = oeffne("#ansicht=liste")
    link = page.locator(f'table.liste tr[data-id="{BESTAND[0]["id"]}"] a[target=_blank]')
    expect(link).to_have_text("01.03.2026")
    assert link.get_attribute("href") == (
        f"https://github.com/beispiel/atlas/tree/main/daten/RP/k1/{BESTAND[0]['id']}"
    )
    # ohne Git-Angabe: leer
    zelle = page.locator(f'table.liste tr[data-id="{BESTAND[1]["id"]}"] td').nth(6)
    expect(zelle).to_have_text("")
    page.click('th[data-sort="geaendert"]')  # sortierbar
    assert "sort=geaendert" in page.evaluate("location.hash")


def test_link_oeffnet_sportstaette_auf_der_karte(oeffne):
    """#id=<ID> zoomt auf die Sportstätte und öffnet ihr Fenster; ein offenes Fenster steht
    umgekehrt in der Adresse."""
    sid = BESTAND[0]["id"]
    page = oeffne(f"#id={sid[:8]}")  # auch die Kurz-ID
    expect(page.locator(".leaflet-popup")).to_contain_text(BESTAND[0]["name"])
    # ein Link ins Formular (Angaben und Sportanlagen im selben Vorschlag)
    expect(page.locator(".leaflet-popup")).to_contain_text(
        "Angaben ändern · Sportkomplex · Stützpunkt"
    )
    assert f"id={sid}" in page.evaluate("location.hash")
    page.locator(".leaflet-popup-close-button").dispatch_event("click")  # Fenster bewegt sich noch
    expect(page.locator(".leaflet-popup")).to_have_count(0)
    assert "id=" not in page.evaluate("location.hash")


def test_nach_sportkomplex_filtern(oeffne):
    page = oeffne("#ansicht=liste")
    page.select_option('[data-f="komplex"]', "*")
    expect(page.locator("table.liste tr.zeile")).to_have_count(2)
    page.select_option('[data-f="komplex"]', KOMPLEX["id"])
    expect(page.locator("table.liste tr.zeile")).to_have_count(2)
    namen = page.locator("table.liste tr.zeile td:first-child").all_inner_texts()
    assert sorted(namen) == ["Sportplatz Berg", "Tennisanlage Bergen"]
    assert "komplex=dddddddd" in page.evaluate("location.hash")
    # Teil „Sportkomplexe“: Klick auf eine Zeile zeigt ihre Sportstätten
    page.click('[data-teil="komplexe"]')
    zeilen = page.locator("table.liste tr.zeile").all_inner_texts()
    assert len(zeilen) == 1 and "Sportzentrum Berg" in zeilen[0] and "\t2\t" in zeilen[0]
    page.click("table.liste tr[data-komplex]")
    assert page.locator("table.liste tr.zeile").count() == 2
    assert page.input_value('[data-f="komplex"]') == KOMPLEX["id"]

    page = oeffne()  # Karte
    page.locator("details:has(#b-ko-n) summary").click()
    page.locator('input[data-ko="*"]').check()
    assert page.locator("#b-zahl").inner_text() == "2 von 3 Sportstätten"
    # gewählte Sportkomplexe: schwarzer Umriss um ihre Sportstätten, mit Namen
    umriss = page.locator('path[stroke="#111"]')
    expect(umriss).to_have_count(1)
    umriss.hover()
    expect(page.locator(".leaflet-tooltip")).to_contain_text("Sportzentrum Berg")
    page.locator('input[data-ko=""]').check()
    assert page.locator("#b-zahl").inner_text() == "3 Sportstätten"
    expect(umriss).to_have_count(0)
    # im Popup: „alle auf der Karte“ zeigt nur die Sportstätten des Komplexes
    page.evaluate(
        f"ANSICHTEN.bestand.zeigeEintrag(ANSICHTEN.bestand.eintraege.find(e => e.p.id === '{SID}'))"
    )
    page.locator(".leaflet-popup [data-nur-komplex]").click()
    assert page.locator("#b-zahl").inner_text() == "2 von 3 Sportstätten"
    assert page.locator('input[data-ko="dddddddd-4444-4444-8444-444444444444"]').is_checked()


def test_stuetzpunkte(oeffne):
    page = oeffne()
    assert "Bundesstützpunkt Tennis Berg" in page.evaluate(f"stpZeile('{SID}')")
    assert "(bis 31.12.2098)" in page.evaluate(f"stpZeile('{SID}')")
    page.locator("details:has(#b-stp-n) summary").click()
    page.locator('input[data-sp="e:Bund"]').check()
    assert page.locator("#b-zahl").inner_text() == "2 von 3 Sportstätten"
    page.locator('input[data-sp="e:Land"]').check()
    assert page.locator("#b-zahl").inner_text() == "1 von 3 Sportstätten"

    page = oeffne("#ansicht=liste&teil=stuetzpunkte")
    zeilen = page.locator("table.liste tr.zeile")
    assert zeilen.count() == 2
    assert page.locator("td.abgelaufen").inner_text() == "31.12.2020"
    page.click('tr[data-stp="eeeeeeee-5555-4555-8555-555555555555"]')
    assert sorted(page.locator("table.liste tr.zeile td:first-child").all_inner_texts()) == [
        "Sportplatz Berg",
        "Tennisanlage Bergen",
    ]
    assert page.input_value('[data-f="stp"]') == "eeeeeeee-5555-4555-8555-555555555555"


def test_stuetzpunkt_vorschlagen(oeffne):
    page = oeffne("#ansicht=vorschlag")
    # von einer Sportstätte mit genau einem Stützpunkt: dieser zum Ändern
    page.evaluate(f"ANSICHTEN.vorschlag.stuetzpunktVon('{T3}')")
    expect(page.locator("#v-teil-stp")).to_be_visible()
    assert page.input_value("input[name='sp.name']") == "Landesstützpunkt Fußball Tal"
    expect(page.locator("#v-stp-gewaehlt .v-id")).to_have_text(
        "eeeeeeee-6666-4666-8666-666666666666"
    )
    page.fill("input[name='sp.gueltig_bis']", "2099-12-31")
    _senden(page)
    d = _gesendet(page)
    assert modell.pruefe(modell.Vorschlag, d) == []
    assert d["stuetzpunkt_id"] == "eeeeeeee-6666-4666-8666-666666666666" and d["geaendert"] == [
        "gueltig_bis"
    ]
    # neu: Sportkomplex statt einzelner Sportstätten
    page.evaluate("window.__url = null")
    page.evaluate("ANSICHTEN.vorschlag.stuetzpunkt(null)")
    page.fill("input[name='sp.name']", "Olympiastützpunkt Berg")
    page.select_option("select[name='sp.art']", "Olympiastützpunkt")
    _senden(page)
    assert "mindestens eine Sportstätte" in page.inner_text("#v-fehler")
    page.fill("#v-stp-staette-suche", "Sportzentrum")
    page.click("#v-stp-staette-treffer li[data-ko]")
    _senden(page)
    d = _gesendet(page)
    assert modell.pruefe(modell.Vorschlag, d) == []
    assert d["stuetzpunkt"] == {
        "name": "Olympiastützpunkt Berg",
        "art": "Olympiastützpunkt",
        "sportkomplexe": [KOMPLEX["id"]],
    }


# --- Vorschläge: was das Formular sendet, muss das Modell annehmen --------------------------


def test_neue_sportstaette(oeffne):
    page = oeffne("#ansicht=vorschlag")
    page.evaluate("ANSICHTEN.vorschlag.neu({ lage: { lat: 50.0012, lon: 7.0034 } })")
    page.fill("input[name=name]", "Neue Halle")
    page.select_option("select[name=kategorie]", "Sporthalle")
    page.click("#v-anlage-dazu")
    page.locator("#v-anlagen tr.anlage").last.locator("input[data-f=typ]").fill("Einfeldhalle")
    _senden(page)
    d = _gesendet(page)
    assert modell.pruefe(modell.Vorschlag, d) == []
    assert d["art"] == "neu" and d["sportstaette"]["name"] == "Neue Halle"
    assert [a["typ"] for a in d["anlagen"]] == ["Einfeldhalle"]


def test_doppelung_bei_neuer_sportstaette(oeffne):
    """Steht schon eine ähnliche Sportstätte daneben, warnt das Formular; übergeben wird erst
    nach der Bestätigung, dass es eine andere ist."""
    page = oeffne("#ansicht=vorschlag")
    page.evaluate("ANSICHTEN.vorschlag.neu({ lage: { lat: 50.2047, lon: 7.8023 } })")  # 22 m
    page.fill("input[name=name]", "Bolzplatz Tal")
    page.select_option("select[name=kategorie]", "Sportplatz")
    warnung = page.locator("#v-dubletten .warnung")
    expect(warnung).to_contain_text("Mögliche Doppelung")
    expect(warnung.locator("li")).to_have_count(1)
    expect(warnung.locator("li")).to_contain_text("Bolzplatz Tal")
    expect(warnung.locator(".grund")).to_have_text("nur 22 m entfernt · gleicher Name")
    _senden(page)
    assert "Mögliche Doppelung prüfen" in page.inner_text("#v-fehler")
    assert page.evaluate("window.__url") is None
    page.check("#v-keine-doppelung")
    _senden(page)
    d = _gesendet(page)
    assert modell.pruefe(modell.Vorschlag, d) == []
    assert d["dubletten_geprueft"] == [T3]
    # weit weg und mit anderem Namen: keine Warnung
    page.evaluate("ANSICHTEN.vorschlag.neu({ lage: { lat: 50.0012, lon: 7.0034 } })")
    page.fill("input[name=name]", "Neue Halle")
    expect(page.locator("#v-dubletten")).to_contain_text("Keine ähnliche Sportstätte")


def test_angaben_aendern(oeffne):
    page = oeffne("#ansicht=vorschlag")
    page.evaluate(f"ANSICHTEN.vorschlag.bearbeite('{SID}')")
    page.fill("input[name=zuschauerplaetze]", "120")
    _senden(page)
    d = _gesendet(page)
    assert modell.pruefe(modell.Vorschlag, d) == []
    assert (d["art"], d["sportstaette_id"]) == ("aenderung", SID)
    assert d["geaendert"] == ["zuschauerplaetze"] and d["sportstaette"]["zuschauerplaetze"] == 120


def test_gebaeude_und_energie_felder(oeffne):
    """Funktionsräume (Zähler) und die Objektlisten Energieträger und Jahresverbräuche."""
    page = oeffne("#ansicht=vorschlag")
    page.evaluate("ANSICHTEN.vorschlag.neu({ lage: { lat: 50.0012, lon: 7.0034 } })")
    page.fill("input[name=name]", "Neue Halle")
    page.select_option("select[name=kategorie]", "Sporthalle")
    page.click("#v-anlage-dazu")
    page.locator("#v-anlagen tr.anlage").last.locator("input[data-f=typ]").fill("Einfeldhalle")
    page.fill(
        ".zaehler-feld[data-feld=funktionsraeume] "
        'input[data-wert="Umkleide- und Sanitärräume - Sporttreibende"]',
        "4",
    )
    page.click(".objektliste[data-feld=energietraeger] .ol-dazu")
    et = page.locator(".objektliste[data-feld=energietraeger] .ol-zeile").last
    et.locator("select[data-k=bereich]").select_option("Heizung")
    et.locator("select[data-k=art]").select_option("Erdgas")
    et.locator("input[data-k=einbaujahr]").fill("2015")
    page.click(".objektliste[data-feld=verbraeuche] .ol-dazu")
    vb = page.locator(".objektliste[data-feld=verbraeuche] .ol-zeile").last
    vb.locator("select[data-k=art]").select_option("Erdgas")
    vb.locator("input[data-k=menge]").fill("1000")
    vb.locator("select[data-k=einheit]").select_option("kWh")
    _senden(page)
    d = _gesendet(page)
    assert modell.pruefe(modell.Vorschlag, d) == []
    s = d["sportstaette"]
    assert s["funktionsraeume"] == {"Umkleide- und Sanitärräume - Sporttreibende": 4}
    assert s["energietraeger"] == [{"bereich": "Heizung", "art": "Erdgas", "einbaujahr": 2015}]
    assert s["verbraeuche"] == [{"art": "Erdgas", "menge": 1000, "einheit": "kWh"}]


def test_sanierungen_und_foerderungen(oeffne):
    """Sanierungen und Förderungen als Objektliste – an der Sportstätte und an einer Sportanlage."""
    page = oeffne("#ansicht=vorschlag")
    page.evaluate("ANSICHTEN.vorschlag.neu({ lage: { lat: 50.0012, lon: 7.0034 } })")
    page.fill("input[name=name]", "Neue Halle")
    page.select_option("select[name=kategorie]", "Sporthalle")
    page.click(".objektliste[data-feld=sanierungen] .ol-dazu")
    san = page.locator(".objektliste[data-feld=sanierungen] .ol-zeile").last
    expect(san).to_contain_text("Sanierungskosten (€)")
    san.locator("input[data-k=objekt]").fill("Dach der Halle")
    san.locator("input[data-k=kosten]").fill("120000")
    san.locator("input[data-k=jahr]").fill("2021")
    san.locator("input[data-k=kommentar]").fill("Dämmung und Abdichtung")
    page.click(".objektliste[data-feld=foerderungen] .ol-dazu")
    fo = page.locator(".objektliste[data-feld=foerderungen] .ol-zeile").last
    fo.locator("input[data-k=objekt]").fill("Dach der Halle")
    fo.locator("input[data-k=hoehe]").fill("60000")
    fo.locator("input[data-k=jahr]").fill("2021")
    fo.locator("input[data-k=programm]").fill("Sportstättenförderung")
    # an einer neuen Sportanlage
    page.click("#v-anlage-dazu")
    zeile = page.locator("#v-anlagen tr.anlage").last
    zeile.locator("input[data-f=typ]").fill("Einfachsporthalle")
    zeile.locator("button.mehr").click()
    box = page.locator("#v-anlagen tr.anlage-mehr").last.locator(".ol-anlage").first
    expect(box).to_contain_text("Sanierungen")
    box.locator(".ol-dazu").click()
    box.locator(".ol-zeile input[data-k=objekt]").fill("Sportboden")
    box.locator(".ol-zeile input[data-k=jahr]").fill("2022")
    _senden(page)
    d = _gesendet(page)
    assert modell.pruefe(modell.Vorschlag, d) == []
    s = d["sportstaette"]
    assert s["sanierungen"] == [
        {
            "objekt": "Dach der Halle",
            "kosten": 120000,
            "jahr": 2021,
            "kommentar": "Dämmung und Abdichtung",
        }
    ]
    assert s["foerderungen"] == [
        {
            "objekt": "Dach der Halle",
            "hoehe": 60000,
            "jahr": 2021,
            "programm": "Sportstättenförderung",
        }
    ]
    assert d["anlagen"][0]["sanierungen"] == [{"objekt": "Sportboden", "jahr": 2022}]


def test_sportanlagen_aendern(oeffne):
    page = oeffne("#ansicht=vorschlag")
    page.evaluate(f"ANSICHTEN.vorschlag.bearbeite('{SID}', 'anlagen')")
    page.click("#v-anlage-dazu")
    page.locator("#v-anlagen tr.anlage").last.locator("input[data-f=typ]").fill("Kleinspielfeld")
    _senden(page)
    d = _gesendet(page)
    assert modell.pruefe(modell.Vorschlag, d) == []
    # nur Anlagen geändert: ohne die Angaben der Sportstätte, nur die neue Anlage
    assert d["art"] == "anlagen" and d["sportstaette_id"] == SID and "sportstaette" not in d
    assert d["anlagen"] == [{"typ": "Kleinspielfeld"}]


def test_angaben_und_anlagen_zusammen(oeffne):
    page = oeffne("#ansicht=vorschlag")
    page.evaluate(f"ANSICHTEN.vorschlag.bearbeite('{SID}')")
    expect(page.locator("#v-teil-anlagen")).to_be_visible()
    page.fill("input[name=zuschauerplaetze]", "120")
    page.locator("#v-anlagen tr.anlage").last.locator(".weg").click()  # Rundlaufbahn entfernen
    _senden(page)
    d = _gesendet(page)
    assert modell.pruefe(modell.Vorschlag, d) == []
    assert (d["art"], d["geaendert"]) == ("aenderung", ["zuschauerplaetze"])
    assert d["anlagen"] == [] and d["entfernte_anlagen"] == ["bbbbbbbb"]


def test_neue_organisation_mit_warnung(oeffne):
    page = oeffne("#ansicht=vorschlag")
    page.evaluate("ANSICHTEN.vorschlag.neu({ lage: { lat: 50.0012, lon: 7.0034 } })")
    page.fill("input[name=name]", "Neue Halle")
    page.select_option("select[name=kategorie]", "Sporthalle")
    page.fill("input[name=betreiber]", "TuS Berg 1")
    page.fill("input[name=eigentuemer]", "Stadtwerke Tal")
    neu = page.locator("#v-teil-neue-orgs")
    expect(neu).to_be_visible()
    expect(neu).to_contain_text("TuS Berg 1")
    expect(page.locator('.neue-org[data-k="stadtwerke tal"]')).to_be_visible()
    assert "Mögliche Doppelung" in page.locator('.neue-org[data-k="tus berg 1"]').inner_text()
    assert (
        "Mögliche Doppelung" not in page.locator('.neue-org[data-k="stadtwerke tal"]').inner_text()
    )
    page.locator('.neue-org[data-k="stadtwerke tal"] select[data-no=typ]').select_option(
        "Kommunales Unternehmen"
    )
    _senden(page)
    assert "Organisation „TuS Berg 1“ prüfen" in page.inner_text("#v-fehler")
    page.check('.neue-org[data-k="tus berg 1"] input[data-no=geprueft]')
    _senden(page)
    d = _gesendet(page)
    assert modell.pruefe(modell.Vorschlag, d) == []
    assert d["neue_organisationen"] == [  # in der Reihenfolge der Felder: Eigentümer, Betreiber
        {"name": "Stadtwerke Tal", "typ": "Kommunales Unternehmen"},
        {"name": "TuS Berg 1"},
    ]
    # „stattdessen diese“: der vorhandene Name ersetzt den neuen
    page.evaluate("window.__url = null")
    page.click('.neue-org[data-k="tus berg 1"] [data-org-statt="TuS Berg"]')
    assert page.input_value("input[name=betreiber]") == "TuS Berg"
    _senden(page)
    d = _gesendet(page)
    assert [o["name"] for o in d["neue_organisationen"]] == ["Stadtwerke Tal"]


def test_neuer_sportkomplex_bei_sportstaette(oeffne):
    page = oeffne("#ansicht=vorschlag")
    page.evaluate(f"ANSICHTEN.vorschlag.bearbeite('{T3}')")
    page.select_option("select[name=sportkomplex]", "__neu")
    page.fill("input[name='nk.name']", "Sportpark Tal")
    _senden(page)
    assert "mindestens eine weitere Sportstätte" in page.inner_text("#v-fehler")
    page.fill("#v-nk-suche", "Tennisanlage")
    page.click("#v-nk-treffer li[data-st]")
    _senden(page)
    d = _gesendet(page)
    assert modell.pruefe(modell.Vorschlag, d) == []
    assert d["art"] == "aenderung" and d["sportstaette_id"] == T3
    assert d["neuer_sportkomplex"] == {"name": "Sportpark Tal"}
    assert d["sportstaetten"] == ["22222222-2222-4222-8222-222222222222"]


def test_neue_sportstaette_im_sportkomplex(oeffne):
    page = oeffne("#ansicht=vorschlag")
    page.evaluate(f"ANSICHTEN.vorschlag.komplexVon('{T3}')")
    page.fill("input[name='ko.name']", "Sportpark Tal")
    page.click('[data-neue-staette="sportkomplex"]')
    expect(page.locator("#v-unter")).to_be_visible()
    expect(page.locator("#v-teil-komplex")).to_be_hidden()
    page.fill("input[name=name]", "Halle Tal")
    page.select_option("select[name=kategorie]", "Sporthalle")
    page.evaluate("ANSICHTEN.vorschlag.lage(50.2051, 7.8031)")
    page.fill("input[name=betreiber]", "Hallenverein Tal")
    page.click("#v-anlage-dazu")
    page.locator("#v-anlagen tr.anlage").last.locator("input[data-f=typ]").fill("Einfeldhalle")
    _senden(page)  # übernimmt die Sportstätte in den Komplex
    expect(page.locator("#v-teil-komplex")).to_be_visible()
    assert page.input_value("input[name='ko.name']") == "Sportpark Tal"
    assert "Halle Tal (neu)" in page.inner_text("#v-ko-staetten")
    assert "Hallenverein Tal" in page.inner_text("#v-teil-neue-orgs")
    _senden(page)
    d = _gesendet(page)
    assert modell.pruefe(modell.Vorschlag, d) == []
    assert d["sportstaetten"] == [T3, "neu-1"]
    [n] = d["neue_sportstaetten"]
    assert n["ref"] == "neu-1" and n["sportstaette"]["name"] == "Halle Tal"
    assert n["anlagen"] == [{"typ": "Einfeldhalle"}]
    assert d["neue_organisationen"] == [{"name": "Hallenverein Tal"}]


def test_aenderungsliste_und_markierungen(oeffne):
    page = oeffne("#ansicht=vorschlag")
    page.evaluate(f"ANSICHTEN.vorschlag.bearbeite('{SID}')")
    expect(page.locator("#v-aenderungen")).to_contain_text("noch keine")
    page.fill("input[name=zuschauerplaetze]", "120")
    page.locator("#v-anlagen tr.anlage").last.locator(".weg").click()  # Rundlaufbahn entfernen
    page.click("#v-anlage-dazu")
    page.locator("#v-anlagen tr.anlage").last.locator("input[data-f=typ]").fill("Kleinspielfeld")
    liste = page.locator("#v-aenderungen")
    expect(liste.locator("li.k.tilde").first).to_contain_text("Sportplatz Berg")
    expect(liste).to_contain_text("Zuschauerplätze:")
    expect(liste.locator("li.k.minus")).to_contain_text("Rundlaufbahn")
    expect(liste.locator("li.k.plus")).to_contain_text("Kleinspielfeld")
    expect(liste.locator("li.k.gleich")).to_contain_text("1 weitere unverändert")
    # im Formular: geändertes Feld mit dem bisherigen Wert, Anlagen farbig
    feld = page.locator(".geaendert-feld", has=page.locator("input[name=zuschauerplaetze]"))
    expect(feld.locator(".vorher")).to_contain_text("bisher:")
    expect(page.locator("#v-anlagen tr.anlage.neu")).to_have_count(1)
    expect(page.locator("#v-anlagen tr.anlage.entfernt")).to_have_count(1)
    # zurücksetzen: der alte Wert, Markierung und Eintrag in der Liste verschwinden
    feld.locator("[data-zuruecksetzen]").click()
    assert page.input_value("input[name=zuschauerplaetze]") == ""
    expect(page.locator(".geaendert-feld input[name=zuschauerplaetze]")).to_have_count(0)
    expect(liste).not_to_contain_text("Zuschauerplätze:")
    # Klick in der Liste springt zum Feld
    page.fill("input[name=name]", "Sportplatz Berg Nord")
    liste.locator('[data-feld="name"]').click()
    expect(page.locator("input[name=name]")).to_be_focused()


def test_pruefschritt_vor_der_uebergabe(oeffne):
    page = oeffne("#ansicht=vorschlag")
    page.evaluate("ANSICHTEN.vorschlag.neu({ lage: { lat: 50.0012, lon: 7.0034 } })")
    page.fill("input[name=name]", "Neue Halle")
    page.select_option("select[name=kategorie]", "Sporthalle")
    page.click("#v-anlage-dazu")
    page.locator("#v-anlagen tr.anlage").last.locator("input[data-f=typ]").fill("Einfeldhalle")
    page.fill("textarea[name=anmerkung]", "Quelle: Gemeindeblatt")
    page.click(".knopf-gross")
    schritt = page.locator("#v-pruefschritt")
    expect(schritt).to_be_visible()
    expect(page.locator("#v-form")).to_be_hidden()
    expect(schritt.locator("ul.saetze")).to_contain_text(
        "Sportstätte „Neue Halle“ neu eintragen mit 1 Sportanlage"
    )
    expect(schritt).to_contain_text("Quelle: Gemeindeblatt")
    assert page.evaluate("window.__url") is None  # noch nichts übergeben
    page.click("#v-zurueck")
    expect(page.locator("#v-form")).to_be_visible()
    assert page.input_value("input[name=name]") == "Neue Halle"
    page.click(".knopf-gross")
    page.click("#v-uebergeben")
    d = _gesendet(page)
    assert d["sportstaette"]["name"] == "Neue Halle"
    expect(page.locator("#v-form")).to_be_visible()
    expect(page.locator("#v-ausgabe")).to_contain_text("in einem neuen Tab geöffnet")


def _kommentar(page) -> str:
    u = page.evaluate("window.__url")
    return dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(u).query)).get("kommentar", "")


def test_neue_regelverstoesse_im_pruefschritt(oeffne):
    page = oeffne("#ansicht=vorschlag")
    page.evaluate(f"ANSICHTEN.vorschlag.bearbeite('{SID}')")
    # nur der Name: keine neue Auffälligkeit (die vorhandene Ausdehnung des Komplexes zählt nicht)
    page.fill("input[name=name]", "Sportplatz Berg-Süd")
    page.click(".knopf-gross")
    expect(page.locator("#v-regelfolgen")).to_contain_text("keine neuen Auffälligkeiten")
    expect(page.locator("#v-begruendung")).to_have_count(0)
    page.click("#v-zurueck")
    # PLZ außerhalb des Landes und raus aus dem Sportkomplex: zwei neue Hinweise
    page.fill("input[name='adresse.plz']", "10115")
    page.select_option("select[name=sportkomplex]", "")
    page.fill("textarea[name=anmerkung]", "Quelle: Ortsbegehung")
    page.click(".knopf-gross")
    folgen = page.locator("#v-regelfolgen")
    expect(folgen).to_contain_text("2 neue Auffälligkeiten")
    expect(folgen).to_contain_text(
        "PLZ · Sportstätte „Sportplatz Berg-Süd“: 10115 ist keine Postleitzahl"
    )
    expect(folgen).to_contain_text("Kleiner Sportkomplex · Sportkomplex „Sportzentrum Berg“")
    assert "Ausdehnung" not in folgen.inner_text()
    page.click("#v-uebergeben")  # ohne Begründung: nicht übergeben
    expect(page.locator("#v-begruendung-fehler")).to_be_visible()
    assert page.evaluate("window.__url") is None
    page.fill("#v-begruendung", "Die Anlage liegt in Berlin, der Komplex wird aufgelöst.")
    page.click("#v-uebergeben")
    assert _kommentar(page) == (
        "Quelle: Ortsbegehung\n\nBegründung zu neuen Auffälligkeiten (PLZ, Kleiner Sportkomplex): "
        "Die Anlage liegt in Berlin, der Komplex wird aufgelöst."
    )
    d = _gesendet(page)  # der Vorschlag selbst bleibt, wie er ist
    assert d["sportstaette"]["adresse"]["plz"] == "10115"


def test_neue_sportstaette_mit_sanierung_vor_baujahr(oeffne):
    page = oeffne("#ansicht=vorschlag")
    page.evaluate("ANSICHTEN.vorschlag.neu({ lage: { lat: 50.0012, lon: 7.0034 } })")
    page.fill("input[name=name]", "Neue Halle")
    page.select_option("select[name=kategorie]", "Sporthalle")
    page.fill("input[name=baujahr]", "2000")
    page.fill("input[name=letzte_sanierung]", "1999")
    page.click(".knopf-gross")
    expect(page.locator("#v-regelfolgen")).to_contain_text(
        "Sanierung · Neue Sportstätte „Neue Halle“: 1999 liegt vor dem Baujahr 2000"
    )


def test_vorschlag_ort_passt_nicht_zur_koordinate(oeffne):
    """Prüfung „Ort“ schon im Prüfschritt: Ort der Adresse ↔ Gemeinde an der Koordinate."""
    page = oeffne("#ansicht=vorschlag")
    page.evaluate("ANSICHTEN.vorschlag.neu({ lage: { lat: 50.3012, lon: 7.7034 } })")
    expect(page.locator("#v-gemeinde")).to_contain_text("Bergland")
    expect(page.locator("input[name='adresse.ort']")).to_have_value("Bergland")  # vorbefüllt
    page.fill("input[name=name]", "Neue Halle")
    page.select_option("select[name=kategorie]", "Sporthalle")
    # Regel „Typische Anlage“: Warnung ohne Sportanlage und ohne eine typische
    page.click(".knopf-gross")
    folgen, warnung = (
        page.locator("#v-regelfolgen"),
        "Typische Anlage · Neue Sportstätte „Neue Halle“",
    )
    expect(folgen).to_contain_text(f"{warnung}: keine Sportanlage eingetragen")
    page.click("#v-zurueck")
    page.click("#v-anlage-dazu")
    typ = page.locator("#v-anlagen tr.anlage").last.locator("input[data-f=typ]")
    typ.fill("Tennisplatz")
    page.click(".knopf-gross")
    expect(folgen).to_contain_text(f"{warnung}: keine ist typisch für die Kategorie „Sporthalle“")
    page.click("#v-zurueck")
    typ.fill("Einfachsporthalle")
    page.click(".knopf-gross")
    expect(page.locator("#v-regelfolgen")).to_contain_text("keine neuen Auffälligkeiten")
    page.click("#v-zurueck")
    page.fill("input[name='adresse.ort']", "Musterstadt")
    page.click(".knopf-gross")
    expect(page.locator("#v-regelfolgen")).to_contain_text(
        "Ort · Neue Sportstätte „Neue Halle“: „Musterstadt“ ist keine Gemeinde, "
        "die Koordinate liegt in Bergland"
    )


def test_neue_regelverstoesse_anlagen_und_organisation(oeffne):
    page = oeffne("#ansicht=vorschlag")
    page.evaluate(f"ANSICHTEN.vorschlag.bearbeite('{SID}')")
    # Anlage: Sportart, die die Sportstätte nicht hat; Lux ohne Flutlicht
    zeile = page.locator("#v-anlagen tr.anlage").first
    zeile.locator("button.mehr").click()
    mehr = page.locator("#v-anlagen tr.anlage-mehr").first
    mehr.locator("input[data-f=sportarten]").fill("Fußball, Rugby")
    mehr.locator("select[data-f=flutlicht]").select_option("nein")
    mehr.locator("select[data-f=lux]").select_option("200")
    page.click(".knopf-gross")
    folgen = page.locator("#v-regelfolgen")
    expect(folgen).to_contain_text(
        "Sportarten · Sportstätte „Sportplatz Berg“ – Sportanlage „Großspielfeld“: Rugby fehlt"
    )
    expect(folgen).to_contain_text("Licht")
    page.click("#v-zurueck")

    # Organisation löschen, die eine Sportstätte als Betreiber nennt
    page.evaluate("ANSICHTEN.vorschlag.organisation('TuS Berg')")
    page.locator("#v-wechsel button[value=verwerfen]").click()  # die Anlage-Änderung verwerfen
    page.check("input[name='org-loeschen']")
    page.click(".knopf-gross")
    expect(page.locator("#v-regelfolgen")).to_contain_text(
        "Organisation · Sportstätte „Sportplatz Berg“: „TuS Berg“ steht nicht im Verzeichnis"
    )
    page.click("#v-zurueck")
    # umbenennen mit dem alten Namen als weitere Schreibweise: nichts Neues
    page.uncheck("input[name='org-loeschen']")
    page.fill("input[name='org.name']", "TuS Berg 1920")
    page.fill("input[name='org.weitere_namen']", "TuS Berg")
    page.click(".knopf-gross")
    expect(page.locator("#v-regelfolgen")).to_contain_text("keine neuen Auffälligkeiten")


def test_sportstaette_loeschen(oeffne):
    page = oeffne("#ansicht=vorschlag")
    weg = page.locator("#v-teil-weg")
    expect(weg).to_be_hidden()  # nur beim Ändern einer vorhandenen Sportstätte
    page.evaluate(f"ANSICHTEN.vorschlag.bearbeite('{T3}')")
    expect(weg).to_be_visible()
    page.check("input[name=st-loeschen]")
    expect(page.locator("#v-teil-staette")).to_be_hidden()
    expect(page.locator("#v-teil-anlagen")).to_be_hidden()
    page.click(".knopf-gross")
    assert "Grund des Löschens: bitte wählen" in page.inner_text("#v-fehler")
    page.select_option("select[name=st-loeschgrund]", "Doppelung")
    expect(page.locator("#v-weg-seit")).to_be_hidden()  # Jahr nur bei „abgerissen“
    page.click(".knopf-gross")
    assert "die Sportstätte wählen, die bleibt" in page.inner_text("#v-fehler")
    page.fill("#v-weg-suche", "Sportplatz Berg")
    # Treffer und Auswahl mit ID, damit gleichnamige Sportstätten unterscheidbar sind
    expect(page.locator("#v-weg-treffer li[data-st] .v-id").first).to_have_text(SID)
    page.click("#v-weg-treffer li[data-st]")
    expect(page.locator("#v-weg-ziel")).to_contain_text("Sportplatz Berg")
    expect(page.locator("#v-weg-ziel .v-id")).to_have_text(SID)
    page.click(".knopf-gross")
    expect(page.locator("#v-pruefschritt ul.saetze")).to_contain_text(
        "Sportstätte „Bolzplatz Tal“ löschen (Doppelung – „Sportplatz Berg“ bleibt)."
    )
    expect(page.locator("#v-regelfolgen")).to_contain_text("keine neuen Auffälligkeiten")
    page.click("#v-uebergeben")
    d = _gesendet(page)
    assert modell.pruefe(modell.Vorschlag, d) == []
    assert d == {
        "version": 1,
        "art": "aenderung",
        "sportstaette_id": T3,
        "loeschen": True,
        "loeschgrund": "Doppelung",
        "doppelung_von": SID,
    }
    # abgerissen, im Sportkomplex: der Komplex hat danach nur noch eine Sportstätte
    page.evaluate("window.__url = null")
    page.evaluate(f"ANSICHTEN.vorschlag.bearbeite('{SID}')")
    page.check("input[name=st-loeschen]")
    page.select_option("select[name=st-loeschgrund]", "abgerissen oder aufgegeben")
    expect(page.locator("#v-weg-doppelung")).to_be_hidden()
    expect(page.locator("#v-weg-seit")).to_be_visible()
    page.fill("input[name=st-stillgelegt-seit]", "20255")
    page.click(".knopf-gross")
    assert "Stillgelegt seit: bitte eine Jahreszahl" in page.inner_text("#v-fehler")
    page.fill("input[name=st-stillgelegt-seit]", "2025")
    page.click(".knopf-gross")
    expect(page.locator("#v-regelfolgen")).to_contain_text("Kleiner Sportkomplex")
    page.fill("#v-begruendung", "Abgerissen 2025")
    page.click("#v-uebergeben")
    d = _gesendet(page)
    assert (d["loeschgrund"], "doppelung_von" in d) == ("abgerissen oder aufgegeben", False)
    assert d["stillgelegt_seit"] == 2025 and modell.pruefe(modell.Vorschlag, d) == []
    # Häkchen weg: wieder ein normales Ändern
    page.uncheck("input[name=st-loeschen]")
    expect(page.locator("#v-teil-staette")).to_be_visible()


def test_neue_sportstaetten_wechseln_ohne_verlust(oeffne):
    page = oeffne("#ansicht=vorschlag")
    page.evaluate(f"ANSICHTEN.vorschlag.komplexVon('{T3}')")
    page.fill("input[name='ko.name']", "Sportpark Tal")
    page.click('[data-neue-staette="sportkomplex"]')
    pfad = page.locator("#v-unter")
    expect(pfad).to_contain_text("Sportkomplex „Sportpark Tal“")
    page.fill("input[name=name]", "Halle Tal")  # noch ohne Kategorie und Lage
    page.click("#v-unter [data-noch-eine]")  # zur nächsten, die erste bleibt als Entwurf
    expect(pfad.locator("[data-neu-bearbeiten]")).to_contain_text("Halle Tal")
    page.fill("input[name=name]", "Bad Tal")
    expect(page.locator("#v-aenderungen li.k.aktiv")).to_contain_text("Bad Tal")
    page.click("#v-unter [data-zurueck-oben]")
    expect(page.locator("#v-teil-komplex")).to_be_visible()
    staetten = page.locator("#v-ko-staetten")
    expect(staetten).to_contain_text("Halle Tal (neu)")
    expect(staetten).to_contain_text("Bad Tal (neu)")
    expect(staetten.locator(".unvollstaendig")).to_have_count(2)
    _senden(page)
    assert "„Halle Tal“ ist noch unvollständig" in page.inner_text("#v-fehler")
    assert page.evaluate("window.__url") is None
    # ergänzen: aus der Änderungsliste öffnen, Kategorie und Lage, übernehmen
    for name, lage in (("Halle Tal", "50.2051, 7.8031"), ("Bad Tal", "50.2155, 7.8163")):
        page.locator("#v-aenderungen [data-neu-bearbeiten]", has_text=name).click()
        assert page.input_value("input[name=name]") == name
        page.select_option("select[name=kategorie]", "Sporthalle")
        page.evaluate(f"ANSICHTEN.vorschlag.lage({lage})")
        page.click(".knopf-gross")  # übernehmen
        expect(page.locator("#v-teil-komplex")).to_be_visible()
    expect(staetten.locator(".unvollstaendig")).to_have_count(0)
    _senden(page)
    d = _gesendet(page)
    assert modell.pruefe(modell.Vorschlag, d) == []
    assert [n["sportstaette"]["name"] for n in d["neue_sportstaetten"]] == ["Halle Tal", "Bad Tal"]
    assert d["sportstaetten"] == [T3, "neu-1", "neu-2"]


def test_rueckfrage_vor_dem_wechsel(oeffne):
    page = oeffne("#ansicht=vorschlag")
    dialog = page.locator("#v-wechsel")
    # ohne Eingaben: kein Nachfragen
    page.evaluate(f"ANSICHTEN.vorschlag.bearbeite('{SID}')")
    expect(page.locator("#v-gewaehlt")).to_contain_text("Sportplatz Berg")
    expect(page.locator("#v-gewaehlt .v-id")).to_have_text(SID)  # mit ihrer ID
    expect(dialog).to_be_hidden()
    page.fill("input[name=zuschauerplaetze]", "120")
    # Link von außen (Karte, Liste): fragen; „Hier bleiben“ behält alles
    page.evaluate(f"ANSICHTEN.vorschlag.bearbeite('{T3}')")
    expect(dialog).to_be_visible()
    expect(dialog).to_contain_text("„Bolzplatz Tal“")
    dialog.locator("button[value=bleiben]").click()
    expect(dialog).to_be_hidden()
    assert page.input_value("input[name=zuschauerplaetze]") == "120"
    expect(page.locator("#v-gewaehlt")).to_contain_text("Sportplatz Berg")
    # andere Art: fragen, bei „Hier bleiben“ bleibt auch die Auswahl
    page.click("input[name=art][value=organisation]")
    expect(dialog).to_contain_text("„Organisation“")
    dialog.locator("button[value=bleiben]").click()
    assert page.is_checked("input[name=art][value=aenderung]")
    expect(page.locator("#v-teil-org")).to_be_hidden()
    # „Verwerfen und wechseln“
    page.click("input[name=art][value=organisation]")
    dialog.locator("button[value=verwerfen]").click()
    expect(page.locator("#v-teil-org")).to_be_visible()
    # nach dem Übergeben: kein Nachfragen mehr
    page.fill("input[name='org.name']", "Turnverein Tal")
    page.select_option("select[name='org.typ']", index=1)
    _senden(page)
    _gesendet(page)
    page.evaluate("ANSICHTEN.vorschlag.neu()")
    expect(dialog).to_be_hidden()
    expect(page.locator("#v-teil-staette")).to_be_visible()


def test_organisation_aendern(oeffne):
    page = oeffne("#ansicht=vorschlag")
    page.evaluate("ANSICHTEN.vorschlag.organisation('TuS Berg')")
    page.fill("input[name='org.website']", "https://tus-berg.example")
    page.fill("input[name='org.lsb_nummer']", "1234567")  # Vereinsnummer im LSB: auch im Formular
    _senden(page)
    d = _gesendet(page)
    assert modell.pruefe(modell.Vorschlag, d) == []
    assert (d["art"], d["organisation_id"]) == ("organisation", "o-tus")
    assert d["geaendert"] == ["website", "lsb_nummer"]
    assert d["organisation"]["lsb_nummer"] == "1234567"


def test_sportkomplex_vorschlagen(oeffne):
    page = oeffne("#ansicht=vorschlag")
    # neu, von einer Sportstätte ohne Komplex aus: sie ist vorbelegt, eine zweite dazu suchen
    page.evaluate("ANSICHTEN.vorschlag.komplexVon('33333333-3333-4333-8333-333333333333')")
    expect(page.locator("#v-teil-komplex")).to_be_visible()
    expect(page.locator("#v-teil-staette")).to_be_hidden()
    page.fill("input[name='ko.name']", "Sportpark Tal")
    _senden(page)
    assert "mindestens zwei" in page.inner_text("#v-fehler")
    page.fill("#v-ko-staette-suche", "Sportplatz Berg")
    page.click("#v-ko-staette-treffer li[data-st]")
    assert "(bisher in Sportzentrum Berg)" in page.inner_text("#v-ko-staetten")
    _senden(page)
    d = _gesendet(page)
    assert modell.pruefe(modell.Vorschlag, d) == []
    assert d["art"] == "sportkomplex" and "sportkomplex_id" not in d
    assert d["sportkomplex"] == {"name": "Sportpark Tal"}
    assert d["sportstaetten"] == ["33333333-3333-4333-8333-333333333333", SID]

    # vorhandenen ändern: die Sportstätten sind vorbelegt
    page.evaluate("window.__url = null")
    page.evaluate(f"ANSICHTEN.vorschlag.komplex('{KOMPLEX['id']}')")
    assert page.input_value("input[name='ko.name']") == "Sportzentrum Berg"
    expect(page.locator("#v-ko-gewaehlt .v-id")).to_have_text(KOMPLEX["id"])
    page.fill("input[name='ko.adresse.ort']", "Berg")
    _senden(page)
    d = _gesendet(page)
    assert modell.pruefe(modell.Vorschlag, d) == []
    assert (d["sportkomplex_id"], d["geaendert"]) == (KOMPLEX["id"], ["adresse.ort"])
    assert sorted(d["sportstaetten"]) == [SID, "22222222-2222-4222-8222-222222222222"]
    # auflösen
    page.evaluate("window.__url = null")
    page.check("input[name='ko-loeschen']")
    _senden(page)
    d = _gesendet(page)
    assert d == {
        "version": 1,
        "art": "sportkomplex",
        "sportkomplex_id": KOMPLEX["id"],
        "loeschen": True,
    }


@pytest.mark.parametrize(
    ("feld", "wert"),
    [("adresse.plz", "5606"), ("name", "Halle (info@verein.example)")],
)
def test_formular_lehnt_ab_was_das_modell_ablehnt(oeffne, feld, wert):
    page = oeffne("#ansicht=vorschlag")
    page.evaluate("ANSICHTEN.vorschlag.neu({ lage: { lat: 50.0012, lon: 7.0034 } })")
    page.fill("input[name=name]", "Neue Halle")
    page.select_option("select[name=kategorie]", "Sporthalle")
    page.fill(f"input[name='{feld}']", wert)
    _senden(page)
    assert page.evaluate("window.__url") is None
    assert page.inner_text("#v-fehler").strip()


# --- Organisationssuche --------------------------------------------------------------------


def test_organisationssuche_rangfolge_und_auswahl(oeffne):
    page = oeffne("#ansicht=vorschlag")
    page.evaluate("ANSICHTEN.vorschlag.neu({ lage: { lat: 50.0012, lon: 7.0034 } })")
    liste = page.locator("input[name=betreiber] + ul.org-vorschlaege li")

    page.type("input[name=betreiber]", "berg")
    namen = [t.split("\n")[0] for t in liste.all_inner_texts()]
    assert namen[0] == "Ortsgemeinde Berg (VG Tal)"  # genauer Ortsname vor Wortteilen
    assert set(namen) == {"Ortsgemeinde Berg (VG Tal)", "Ortsgemeinde Bergen", "TuS Berg"}

    page.fill("input[name=betreiber]", "")
    page.type("input[name=betreiber]", "VG Tal")  # weitere Schreibweise
    assert liste.first.inner_text().startswith("Verbandsgemeinde Tal")
    page.keyboard.press("ArrowDown")
    page.keyboard.press("Enter")
    assert page.input_value("input[name=betreiber]") == "Verbandsgemeinde Tal"
    assert (
        page.input_value("select[name=betreiber_typ]") == "Verbandsgemeinde"
    )  # aus dem Verzeichnis


def test_organisationen_auch_ohne_sportstaette(oeffne):
    page = oeffne("#ansicht=liste&teil=betreiber")
    page.wait_for_selector("#seite-liste .betreiber .reiter")
    teil = page.locator("#seite-liste .betreiber")
    assert "Vereine (1)" in teil.inner_text()  # TuS Berg betreibt den Sportplatz Berg
    teil.locator("[data-art=Kommune]").click()
    zeilen = teil.locator("tr.zeile")
    assert zeilen.count() == 3  # die Kommunen des Verzeichnisses, ohne Sportstätte als Betreiber
    assert "Verbandsgemeinde Tal" in teil.inner_text()
    # nach Art sortierbar (zweiter Klick: absteigend)
    teil.locator('th[data-sort="typ"]').click()
    arten = teil.locator("tr.zeile td:nth-child(2)")
    expect(arten).to_have_text(["Ortsgemeinde", "Ortsgemeinde", "Verbandsgemeinde"])
    teil.locator('th[data-sort="typ"]').click()
    expect(arten).to_have_text(["Verbandsgemeinde", "Ortsgemeinde", "Ortsgemeinde"])
    expect(teil.locator('th[data-sort="typ"]')).to_contain_text("▼")
    zeilen.first.click()
    assert "Keine Sportstätte als Betreiber" in teil.inner_text()
    teil.locator("[data-ohne]").uncheck()
    assert "Keine Einträge" in teil.inner_text()


def test_haufen_je_kreis_und_gemeinde(oeffne):
    page = oeffne("")
    _karte_ruhig(page)  # erst die Startansicht (passt die Karte an den Bestand an)
    # außen grau, Grenze des Landes (und, je nach Zoom, dünn die Kreisgrenzen)
    page.wait_for_function(
        "document.querySelectorAll('.leaflet-maske-pane path').length"
        " === 2 + linienEbene.getLayers().length"
    )

    def zoom(z):
        page.evaluate(f"void karte.setView([50.3, 7.7], {z}, {{ animate: false }})")
        _karte_ruhig(page)

    zoom(8)  # Kreise
    page.wait_for_function("linienEbene.getLayers().length === 0")  # noch keine Kreisgrenzen
    kreise = page.locator(".haufen.kreis")
    assert kreise.count() == 1 and kreise.inner_text() == "3"
    assert kreise.get_attribute("title") == "Kreis Berg (Landkreis): 3 Sportstätten – hineinzoomen"
    kreise.hover()  # Umriss des Kreises
    page.wait_for_function("hoverEbene.getLayers().length === 1")
    page.mouse.move(5, 300)
    page.wait_for_function("hoverEbene.getLayers().length === 0")
    kreise.click()  # mindestens bis zu den Gemeinden
    page.wait_for_function("karte.getZoom() >= 12")
    _karte_ruhig(page)
    assert 12 <= page.evaluate("karte.getZoom()") < 14

    zoom(11)  # noch Kreise (Gemeinden erst ab 12)
    assert page.locator(".haufen.kreis").count() == 1
    zoom(13)  # Gemeinden
    assert page.locator(".haufen.kreis").count() == 0
    # den Haufen in die Mitte der Karte schieben (bei Zoom 13 liegt er sonst außerhalb)
    page.evaluate("""() => {
      const h = document.querySelector('.haufen.gemeinde').getBoundingClientRect();
      const k = document.getElementById('karte').getBoundingClientRect();
      karte.panBy([h.x + h.width / 2 - k.x - k.width / 2, h.y + h.height / 2 - k.y - k.height / 2],
        { animate: false });
    }""")
    _karte_ruhig(page)
    gemeinden = page.locator(".haufen.gemeinde")
    assert gemeinden.count() == 1 and gemeinden.inner_text() == "3"
    assert "Bergland (Ortsgemeinde)" in gemeinden.get_attribute("title")
    gemeinden.hover()
    page.wait_for_function("hoverEbene.getLayers().length === 1")
    page.wait_for_function("linienEbene.getLayers().length === 1")  # dünn die Kreisgrenzen
    # nur noch zwei Sportstätten (Filter Sportkomplex): trotzdem ein Haufen (Grenze beim Darüberfahren)
    page.locator("details:has(#b-ko-n) summary").click()
    page.locator('input[data-ko="*"]').check()
    expect(page.locator(".haufen.gemeinde")).to_have_text("2")
    page.locator('input[data-ko=""]').check()
    page.locator(".haufen.gemeinde").click()  # bis zu den Sportstätten
    page.wait_for_function("karte.getZoom() >= 14")
    _karte_ruhig(page)
    expect(page.locator(".haufen")).to_have_count(0)
    page.wait_for_function("linienEbene.getLayers().length === 0")  # Punkte: ohne Kreisgrenzen


def test_punkt_beim_darueberfahren(oeffne):
    page = oeffne("")
    _karte_ruhig(page)
    page.evaluate("void karte.setView([50.3512, 7.5938], 15, { animate: false })")
    _karte_ruhig(page)
    radius = (
        "ANSICHTEN.bestand.eintraege.find(e => e.p.name === 'Sportplatz Berg').layer.getRadius()"
    )
    assert page.evaluate(radius) == 12  # nah herangezoomt: größer, mit Symbol
    mitte = page.evaluate(
        "(() => { const p = karte.latLngToContainerPoint([50.3512, 7.5938]),"
        " r = karte.getContainer().getBoundingClientRect(); return [r.x + p.x, r.y + p.y]; })()"
    )
    _maus_bis(page, mitte, f"{radius} === 14")  # größer, mit hellem Ring
    _maus_bis(page, (5, 300), f"{radius} === 12")
    page.evaluate("void karte.setView([50.3512, 7.5938], 11, { animate: false })")
    _karte_ruhig(page)
    assert page.evaluate(radius) == 4  # weiter weg: kleiner Punkt ohne Symbol


def test_symbole(oeffne):
    page = oeffne("#ansicht=liste")
    assert page.evaluate(
        "[symbolFuerKategorie('Sportplatz'), symbolFuerKategorie('Schwimmsportstätte'),"
        " symbolFuerTyp('Tennisplatz'), symbolFuerTyp('Golfplatz'), symbolFuerTyp('gibt es nicht'),"
        " symbolFuerKategorie(undefined)]"
    ) == ["spielfeld", "bad", "tennis", "golf", "weitere", "weitere"]
    # jedes Symbol ist ein gültiger Pfad (Path2D wirft sonst nichts, zeichnet aber nichts)
    assert page.evaluate(
        "Object.values(PFADE).every(d => /^[MmLlHhVvCcSsQqTtAaZz0-9 .,-]+$/.test(d))"
    )
    zeile = page.locator("table.liste tr.zeile", has_text="Sportplatz Berg")
    expect(zeile.locator("svg.sym")).to_have_count(1)


def test_felder_wie_in_python(oeffne):
    """Dieselben Fälle wie test_regeln_faelle.test_felder: objektFehler beanstandet dieselben
    Felder wie Pydantic beim Übernehmen."""
    faelle = json.loads((Path(__file__).parent / "felder_faelle.json").read_text(encoding="utf-8"))
    page = oeffne("#ansicht=vorschlag")
    ergebnis = page.evaluate(
        "f => f.felder.map(x => [...new Set(objektFehler(x.modell, x.objekt).map(e => e.feld))].sort())",
        faelle,
    )
    for fall, felder in zip(faelle["felder"], ergebnis, strict=True):
        assert felder == fall["fehler"], f"{fall['modell']}: {fall['name']}"


def test_vorschlag_wie_in_python(oeffne):
    """Dieselben Fälle wie test_vorschlaege.test_vorschlag_faelle: aus den Werten des Formulars
    baut vorschlagDaten genau den Vorschlag, den Python so in den Bestand übernimmt."""
    faelle = json.loads((Path(__file__).parent / "vorschlag_faelle.json").read_text("utf-8"))
    page = oeffne("#ansicht=vorschlag")
    ergebnis = page.evaluate(
        """f => f.faelle.map(({ formular: x }) => {
          const vorher = { original: z.original, ars: z.ars, nk: z.nkStaetten };
          z.original = x.original ? { p: { id: x.original } } : null;
          z.ars = x.ars; z.nkStaetten = new Set();
          try { return vorschlagDaten(x.v, x.geaendert, x.geprueft); }
          finally { z.original = vorher.original; z.ars = vorher.ars; z.nkStaetten = vorher.nk; }
        })""",
        faelle,
    )
    for fall, vorschlag in zip(faelle["faelle"], ergebnis, strict=True):
        assert vorschlag == fall["vorschlag"], fall["name"]


def test_regeln_wie_in_python(oeffne):
    """Dieselben Testfälle wie tests/test_regeln_faelle.py, im Formular gerechnet."""
    faelle = json.loads((Path(__file__).parent / "regeln_faelle.json").read_text(encoding="utf-8"))
    page = oeffne("#ansicht=vorschlag")
    ergebnis = page.evaluate(
        """f => ({
          norm_name: f.norm_name.map(([n]) => normName(n)),
          org_kern: f.org_kern.map(([n]) => orgKern(n)),
          aehnlich: f.aehnlich.map(([a, b]) => aehnlich(a, b)),
          abstand_m: f.abstand_m.map(([a, b, c, d]) => abstand(a, b, c, d)),
          zwischen_feldern: f.zwischen_feldern.map(x =>
            regelFunde(x.modell, x.objekt).map(r => [r.regel, r.feld])),
          texte: regelnZwischen("Sportanlage", { typ: "Großspielfeld", baukosten: 1000 }),
          hinweise: f.hinweise.map(({ modell, objekt, kontext: k }) => {
            const schl = n => n.split(" ").filter(Boolean).join(" ").toLowerCase();
            const kontext = { ...k };
            if (k.verzeichnis) kontext.finde = n => k.verzeichnis.find(o => schl(o.name) === schl(n)) || null;
            if (k.komplex_von) {
              kontext.komplex_von = sid => k.komplex_von[sid];
              kontext.komplex_name = kid => (k.komplex_namen || {})[kid] || kid;
            }
            return hinweisFunde(modell, objekt, kontext).map(x => [x.pruefung, x.meldung]).sort();
          }),
          zahl_g: [0.5, 820, 1234.5, 3000000.5, 0.0001234, 123456.7, 1e-5].map(zahlG),
          ort: f.ort.faelle.map(([ort, lon, lat]) =>
            ortMeldung(ort, lon, lat, f.ort.gemeinden, PRUEFUNG().ort_toleranz_m)),
        })""",
        faelle,
    )
    assert ergebnis["norm_name"] == [e for _, e in faelle["norm_name"]]
    assert ergebnis["org_kern"] == [e for _, e in faelle["org_kern"]]
    for wert, (*_, e) in zip(ergebnis["aehnlich"], faelle["aehnlich"], strict=True):
        assert wert == pytest.approx(e, abs=1e-9)
    for wert, (*_, e) in zip(ergebnis["abstand_m"], faelle["abstand_m"], strict=True):
        assert wert == pytest.approx(e, abs=1e-3)
    assert ergebnis["zwischen_feldern"] == [x["funde"] for x in faelle["zwischen_feldern"]]
    assert ergebnis["texte"] == ["Währung: nötig, wenn Baukosten angegeben ist"]  # mit Titeln
    # Hinweis-Regeln: dieselben Funde wie finde_hinweise (sortiert wie in test_regeln_faelle.py)
    for fall, funde in zip(faelle["hinweise"], ergebnis["hinweise"], strict=True):
        assert sorted(funde) == fall["funde"], fall["modell"]
    # Prüfung „Ort“: dieselben Meldungen wie ort_und_land (test_regeln_faelle.test_ort)
    assert ergebnis["ort"] == [f[3] for f in faelle["ort"]["faelle"]]
    zahlen = [0.5, 820, 1234.5, 3000000.5, 0.0001234, 123456.7, 1e-5]
    assert ergebnis["zahl_g"] == [format(x, "g") for x in zahlen]


# --- Leiste rechts: Suche, erweiterte Suche, Trefferliste ----------------------------------------


def test_leiste_rechts_und_titel(oeffne):
    """Links die Karte, rechts die Leiste: erst die Suche, dann der Filter; vor dem Titel drei
    Punkte in Schwarz, Rot, Gold."""
    page = oeffne(erweitert=False)
    karte, leiste = page.locator("#karte").bounding_box(), page.locator("#leiste").bounding_box()
    assert leiste["x"] >= karte["x"] + karte["width"] - 1 and leiste["width"] > 300
    kinder = page.eval_on_selector_all("#leiste > *", "els => els.map(e => e.className)")
    assert "suche" in kinder[0] and "filter" in kinder[1]
    # Kopf wie im alten Atlas: große Punkte, großer fetter Titel
    assert page.locator("#kopf .logo i").first.bounding_box()["width"] >= 20
    assert page.eval_on_selector("#kopf h1", "h => parseFloat(getComputedStyle(h).fontSize)") >= 24
    farben = page.eval_on_selector_all(
        "#kopf .logo i", "els => els.map(e => getComputedStyle(e).backgroundColor)"
    )
    assert farben == ["rgb(30, 30, 30)", "rgb(249, 12, 12)", "rgb(249, 183, 12)"]
    assert page.locator("#titel").inner_text() != ""
    # die Legende der Analysen steht ebenfalls in der Leiste
    page = oeffne("#ansicht=analysen", erweitert=False)
    assert page.locator("#leiste .panel").count() >= 1


def test_erweiterte_suche_umschalten(oeffne):
    page = oeffne(erweitert=False)
    knopf = page.locator(".filter button.erweitert")
    expect(knopf).to_have_text("Erweiterte Suche anzeigen")
    expect(page.locator(".filter .erweiterte")).to_be_hidden()
    knopf.click()
    expect(page.locator(".filter .erweiterte")).to_be_visible()
    expect(knopf).to_have_text("Erweiterte Suche ausblenden")
    assert page.evaluate("localStorage.getItem('sportstaettenatlas.erweiterteSuche')") == "1"


def test_suche_mit_enter_filtert_und_listet(oeffne):
    """Enter im Suchfeld: nur passende Sportstätten, darunter die Liste (erst nur Namen, mit
    „Mehr Details anzeigen“ auch Kategorie, Ort, Zahl der Sportanlagen und ID)."""
    page = oeffne(erweitert=False)
    expect(page.locator("#b-ergebnis")).to_be_hidden()  # ohne Filter keine Liste
    feld = page.locator(".suche input")
    feld.fill("fußball")
    feld.press("Enter")
    expect(page.locator("#b-zahl")).to_have_text("1 von 3 Sportstätten")
    expect(page.locator("#b-chip")).to_contain_text("Suche: fußball")
    expect(page.locator(".suche")).not_to_contain_text("Nichts in den Daten")
    # gezoomt auf den einen Treffer (höchstens Stufe 16), der Punkt ist zu sehen
    page.wait_for_function("karte.getZoom() === 16")
    lage = BESTAND[0]["lage"]
    assert page.evaluate(f"karte.getBounds().contains(L.latLng({lage['lat']}, {lage['lon']}))")
    treffer = page.locator("#b-ergebnis ul.ergebnis li")
    expect(treffer).to_have_count(1)
    expect(treffer).to_have_text("Sportplatz Berg")
    page.locator("#b-ergebnis [data-details-umschalten]").click()
    text = treffer.inner_text()
    assert "Sportplatz" in text and "Berg" in text and "2 Sportanlagen" in text and SID in text
    treffer.locator("button").click()  # öffnet die Sportstätte auf der Karte
    expect(page.locator(".leaflet-popup")).to_contain_text("Sportplatz Berg")
    # Liste nach Namen; zwei Wörter müssen beide passen
    feld.fill("berg")
    feld.press("Enter")
    expect(page.locator("#b-ergebnis ul.ergebnis li button")).to_have_text(
        ["Sportplatz Berg", "Tennisanlage Bergen"]
    )
    page.wait_for_function(  # beide Treffer im Bild
        "ANSICHTEN.bestand.eintraege.filter(e => e.an)"
        ".every(e => karte.getBounds().contains([e.lat, e.lon]))"
    )
    feld.fill("berg tennis")
    feld.press("Enter")
    expect(page.locator("#b-ergebnis ul.ergebnis li button")).to_have_text(["Tennisanlage Bergen"])
    feld.fill("berg")
    feld.press("Enter")
    expect(page.locator("#b-ergebnis ul.ergebnis li button")).to_have_text(
        ["Sportplatz Berg", "Tennisanlage Bergen"]
    )
    # Suche aufheben (Chip): alle wieder, keine Liste, Feld leer
    page.locator("#b-chip button[data-weg=text]").click()
    expect(page.locator("#b-zahl")).to_have_text("3 Sportstätten")
    expect(page.locator("#b-ergebnis")).to_be_hidden()
    # wieder alle im Bild
    page.wait_for_function(
        "ANSICHTEN.bestand.eintraege.every(e => karte.getBounds().contains([e.lat, e.lon]))"
    )
    breite = page.locator("#karte").bounding_box()["width"]
    assert abs(page.evaluate("karte.getSize().x") - breite) < 2  # Leaflet kennt die Breite
    assert feld.input_value() == ""


def test_filter_mit_enter(oeffne):
    """Filter mit der Tastatur: Enter auf einem Häkchen schaltet es; die Liste zeigt die Treffer."""
    page = oeffne()
    page.locator("details:has(#b-ko-n) summary").click()
    page.locator('input[data-ko="*"]').focus()
    page.keyboard.press("Enter")
    expect(page.locator("#b-zahl")).to_have_text("2 von 3 Sportstätten")
    expect(page.locator("#b-ergebnis ul.ergebnis li")).to_have_count(2)


def test_vorschlaege_beim_tippen(oeffne):
    """Beim Tippen: Gebiete und Sportstätten zum Anspringen, schwebend über dem Filter (der
    bleibt, wo er ist); Escape leert; Enter ohne Treffer in den Daten fragt nach Orten."""
    page = oeffne()
    filter_y = page.locator(".panel.filter").bounding_box()["y"]
    feld = page.locator(".suche input")
    feld.fill("ber")
    vorschlaege = page.locator("#such-vorschlaege li[data-i]")
    expect(vorschlaege).to_contain_text(["Kreis Berg", "Sportplatz Berg"])
    assert page.locator(".panel.filter").bounding_box()["y"] == filter_y
    # Sportstätte anspringen: Fenster offen, Vorschläge zu
    vorschlaege.filter(has_text="Sportplatz Berg").click()
    expect(page.locator(".leaflet-popup")).to_contain_text("Sportplatz Berg")
    expect(vorschlaege).to_have_count(0)
    # Gebiet anspringen
    feld.fill("Kreis Berg")
    page.locator("#such-vorschlaege li[data-i]", has_text="Kreis Berg").click()
    expect(page.locator("#b-zahl")).to_contain_text("Sportstätten")
    assert page.input_value("#g-kreis") != ""
    # Escape leert Feld und Vorschläge
    feld.fill("ber")
    expect(vorschlaege.first).to_be_visible()
    feld.press("Escape")
    assert feld.input_value() == ""
    expect(vorschlaege).to_have_count(0)
    # nichts in den Daten: Enter fragt Nominatim (hier nachgestellt), ein Ort wird angesprungen
    page.route(
        "https://nominatim.openstreetmap.org/**",
        lambda r: r.fulfill(
            json=[
                {
                    "name": "Irgendwo",
                    "display_name": "Irgendwo, Deutschland",
                    "boundingbox": ["50.30", "50.31", "7.60", "7.61"],
                }
            ]
        ),
    )
    feld.fill("irgendwo")
    expect(page.locator("#such-vorschlaege")).to_contain_text("Nichts in den Daten")
    feld.press("Enter")
    expect(page.locator(".leaflet-tooltip")).to_contain_text("Irgendwo")
    expect(page.locator("#b-zahl")).not_to_contain_text("von")  # Bestand bleibt ungefiltert


def test_suche_bleibt_beim_reiterwechsel(oeffne):
    """Die Suche der Karte bleibt beim Wechsel in einen anderen Reiter; dort passt der Hinweis."""
    page = oeffne()
    feld = page.locator(".suche input")
    feld.fill("tennis")
    feld.press("Enter")
    expect(page.locator("#b-zahl")).to_have_text("1 von 3 Sportstätten")
    expect(page.locator("#such-hilfe")).to_contain_text("Enter zeigt die passenden Sportstätten")
    page.click("#ansichten [data-ansicht=analysen]")
    expect(page.locator("#such-hilfe")).to_contain_text("Enter sucht Orte")
    assert feld.input_value() == ""
    page.click("#ansichten [data-ansicht=bestand]")
    expect(page.locator("#b-zahl")).to_have_text("1 von 3 Sportstätten")
    assert feld.input_value() == "tennis"
    expect(page.locator("#such-hilfe")).to_contain_text("Enter zeigt die passenden Sportstätten")


def test_versteckter_filter_klappt_auf(oeffne):
    """Setzt ein Link einen Filter der erweiterten Suche (hier: Sportkomplex), klappt sie auf."""
    page = oeffne(erweitert=False)
    expect(page.locator(".filter .erweiterte")).to_be_hidden()
    page.evaluate(f"ANSICHTEN.bestand.zeigeKomplex('{KOMPLEX['id']}')")
    expect(page.locator("#b-zahl")).to_have_text("2 von 3 Sportstätten")
    expect(page.locator(".filter .erweiterte")).to_be_visible()
    # gemerkt wird das nicht: die Wahl im Browser bleibt „zu“
    assert page.evaluate("localStorage.getItem('sportstaettenatlas.erweiterteSuche')") == "0"


def test_filter_suchfeld_mit_enter(oeffne):
    """Enter im Suchfeld einer Filtergruppe (Sportarten) wählt den ersten Treffer."""
    page = oeffne()
    page.locator("details:has(#b-sp-n) summary").click()
    such = page.locator('input[aria-label="Sportart suchen"]')
    such.fill("tenn")
    such.press("Enter")
    expect(page.locator("#b-zahl")).to_have_text("1 von 3 Sportstätten")
    assert page.locator('input[data-s="Tennis"]').is_checked()


def test_trefferliste_gebiet_weitere_und_markierung(oeffne):
    """Liste auch nur mit Gebiet; „weitere anzeigen“; Treffer unter der Maus: Ring auf der
    Karte, Punkt unter der Maus: Eintrag markiert."""
    page = oeffne()
    page.select_option("#g-kreis", index=1)
    expect(page.locator("#b-ergebnis ul.ergebnis li")).not_to_have_count(0)
    page.evaluate("ANSICHTEN.bestand.listeSchritt(1)")
    expect(page.locator("#b-ergebnis ul.ergebnis li")).to_have_count(1)
    weitere = page.locator("#b-ergebnis button[data-weitere]")
    expect(weitere).to_contain_text("weitere 1 von")
    weitere.click()
    expect(page.locator("#b-ergebnis ul.ergebnis li")).to_have_count(2)
    page.locator("#b-ergebnis ul.ergebnis li").first.hover()
    assert page.evaluate(
        "Object.values(karte._layers).some(l => l instanceof L.CircleMarker && l.options.radius === 13)"
    )
    # Punkt unter der Maus → Eintrag markiert
    page.evaluate(
        f"ANSICHTEN.bestand.eintraege.find(e => e.p.id === '{SID}').layer.fire('mouseover')"
    )
    expect(page.locator(f'#b-treffer li[data-id="{SID}"]')).to_have_class("aktiv")


def test_leiste_einklappen(oeffne):
    """Der Knopf oben rechts in der Karte blendet die Leiste aus; die Karte wird breiter, Leaflet
    kennt die neue Breite; der Browser merkt es sich."""
    page = oeffne()
    breit_vorher = page.locator("#karte").bounding_box()["width"]
    knopf = page.locator(".leiste-knopf")
    expect(knopf).to_have_attribute("aria-expanded", "true")
    knopf.click()
    expect(page.locator("#leiste")).to_be_hidden()
    expect(knopf).to_have_text("‹ Suche und Filter")
    page.wait_for_function(f"karte.getSize().x > {breit_vorher + 300}")
    assert page.evaluate("localStorage.getItem('sportstaettenatlas.leisteZu')") == "1"
    page.reload(wait_until="domcontentloaded")
    page.wait_for_selector("#laden", state="hidden")
    expect(page.locator("#leiste")).to_be_hidden()
    page.locator(".leiste-knopf").click()
    expect(page.locator("#leiste")).to_be_visible()


def test_leiste_auf_dem_handy(oeffne):
    """Schmaler Bildschirm: die Leiste steht unter der Karte, beide sichtbar."""
    page = oeffne()
    page.set_viewport_size({"width": 390, "height": 800})
    karte, leiste = page.locator("#karte").bounding_box(), page.locator("#leiste").bounding_box()
    assert leiste["y"] >= karte["y"] + karte["height"] - 1
    assert karte["height"] > 200 and leiste["height"] > 200
    assert leiste["width"] > 350


def test_zoom_laesst_knoepfe_und_quellen_frei(oeffne):
    """Zoom auf Treffer: kein Punkt unter der Quellenzeile unten oder den Knöpfen oben links."""
    page = oeffne()
    feld = page.locator(".suche input")
    feld.fill("berg")
    feld.press("Enter")
    page.wait_for_function("ANSICHTEN.bestand.eintraege.filter(e => e.an).length === 2")
    _karte_ruhig(page)
    frei = page.evaluate("""() => {
      const q = karte.attributionControl.getContainer().getBoundingClientRect();
      const tl = karte._controlCorners.topleft.getBoundingClientRect();
      const k = document.getElementById('karte').getBoundingClientRect();
      return ANSICHTEN.bestand.eintraege.filter(e => e.an).map(e => {
        const p = karte.latLngToContainerPoint([e.lat, e.lon]);
        const x = k.x + p.x, y = k.y + p.y;
        return y < q.top - 5 && x > tl.right + 5;
      });
    }""")
    assert frei == [True, True]


def test_zahlen_im_filter_folgen_suche_und_filtern(oeffne):
    """Die Zahlen hinter den Einstellungen zählen nur Sportstätten, die zur Suche und zu den
    übrigen Filtern passen; die eigene Gruppe zählt ohne ihren Filter."""
    page = oeffne()
    n = lambda k: page.locator(f'[data-n="{k}"]').first.text_content()
    assert (n("k:Sportplatz"), n("k:Tennissportstätte"), n("s:Tennis")) == ("2", "1", "1")
    feld = page.locator(".suche input")
    feld.fill("fußball")
    feld.press("Enter")
    page.wait_for_function(
        "document.querySelector('[data-n=\"k:Sportplatz\"]').textContent === '1'"
    )
    assert (n("k:Tennissportstätte"), n("s:Tennis"), n("s:Fußball")) == ("0", "0", "1")
    assert "null" in page.locator('label:has([data-n="s:Tennis"])').first.get_attribute("class")
    page.locator("#b-chip button[data-weg=text]").click()
    # nur Sportplätze: die Kategorien zählen weiter alle, die Sportarten nur Sportplätze
    page.locator("details:has(input[data-k]) summary").first.click()
    page.locator('input[data-k="Tennissportstätte"]').uncheck()
    page.wait_for_function("document.querySelector('[data-n=\"s:Tennis\"]').textContent === '0'")
    assert (n("k:Sportplatz"), n("k:Tennissportstätte")) == ("2", "1")


def test_keine_vorschau_bei_offenem_fenster(oeffne):
    """Ist das Fenster einer Sportstätte offen, zeigt das Darüberfahren keine Vorschau."""
    page = oeffne()
    zweite = BESTAND[1]["id"]
    # erst weg (schließt eine noch offene Vorschau), dann darüber
    ueber = (
        "(() => { const e = ANSICHTEN.bestand.eintraege.find(x => x.p.id === '%s');"
        " e.layer.fire('mouseout'); e.layer.fire('mouseover', { latlng: L.latLng(e.lat, e.lon) }); })()"
    )
    lage = BESTAND[1]["lage"]

    def zeige_zweite():
        page.evaluate(f"karte.setView([{lage['lat']}, {lage['lon']}], 15, {{ animate: false }})")
        _karte_ruhig(page)

    _karte_ruhig(page)  # erst die Startansicht, sonst überschreibt ihr Zoom den neuen
    zeige_zweite()
    page.evaluate(ueber % zweite)
    vorschau = page.locator(".leaflet-tooltip.vorschau")
    expect(vorschau).to_be_visible()
    # die Vorschau nur zum Lesen: keine Links, keine ID, Koordinaten, Angaben oder Vorschlag
    expect(vorschau).to_contain_text("Tennisanlage Bergen")
    expect(vorschau).to_contain_text("Klicken für alle Angaben")
    assert vorschau.locator("a").count() == 0
    text = vorschau.inner_text()
    assert zweite not in text and "Koordinaten" not in text and "Vorschlag" not in text
    assert "alle Angaben ansehen" not in text
    page.evaluate(f"ANSICHTEN.bestand.oeffneId('{SID}')")
    expect(page.locator(f'.leaflet-popup a[data-details="{SID}"]')).to_have_count(
        1
    )  # Fenster: alles
    expect(page.locator(".leaflet-popup")).to_contain_text("Sportplatz Berg")
    # das Fenster hat die Karte verschoben: zurück zur zweiten, die alte Vorschau ist ganz weg –
    # sonst prüfte das Folgende nur ihr Ausblenden
    zeige_zweite()
    expect(page.locator(".leaflet-popup")).to_have_count(1)
    expect(vorschau).to_have_count(0)
    page.evaluate(ueber % zweite)
    expect(vorschau).to_have_count(1)  # da, aber unsichtbar (stil.css: .fenster-offen)
    expect(vorschau).to_be_hidden()
    page.evaluate("karte.closePopup()")
    _karte_ruhig(page)
    page.evaluate(ueber % zweite)
    expect(vorschau).to_be_visible()


# --- Reiter „Datenmodell“ -------------------------------------------------------------------------


def test_datenmodell_begriffe(oeffne):
    """Reiter zwischen Karte und Liste; Begriffe mit Definition, Suche, Navigation."""
    page = oeffne()
    page.click("#ansichten [data-ansicht=datenmodell]")
    unter = page.locator("#datenmodellwahl button")
    expect(unter).to_have_text(["Begriffe", "Diagramm", "Attribute", "Vorschläge"])
    bad = page.locator("#typ-hallenbad")
    expect(bad).to_contain_text("dauerhaft überdachten Wasserflächen")
    expect(page.locator("#dm-gruppe-bad .dm-karte")).to_have_count(10)
    expect(page.locator("#seite-datenmodell a[href*=opencode]")).to_have_count(0)
    # ein Typ kann für mehrere Kategorien typisch sein; an der Kategorie stehen ihre Typen
    golf = page.locator("#typ-bahnengolf")
    expect(golf).to_contain_text(
        "Typisch für: Öffentlicher Sport- und Bewegungsraum, Golfsportstätte"
    )
    kategorie = page.locator("#kategorie-golfsportstaette")
    expect(kategorie).to_contain_text("Typische Anlagentypen: Bahnengolf, Golfplatz")
    golf.locator("a", has_text="Golfsportstätte").click()
    expect(kategorie).to_be_in_viewport()
    # Merkmale je Typ; ein Merkmal führt zu den Attributen und dort ein Typ zurück
    expect(golf).to_contain_text("Merkmale: Bahnen")
    expect(page.locator("#typ-ballwand")).to_contain_text("Merkmale: nur die allgemeinen")
    expect(page.locator("#typ-spielplatz")).to_contain_text("Merkmale: Beschreibung")
    expect(page.locator("#dm-typen > .dm-text")).to_contain_text("Baujahr")
    golf.locator("a", has_text="Bahnen").click()
    expect(page.locator("#dm-feld-Sportanlage-bahnen")).to_be_in_viewport()
    page.locator("#dm-merkmale a", has_text="Bahnengolf").click()
    expect(golf).to_be_in_viewport()
    # Suche: nur passende Begriffe, leere Gruppen verschwinden
    such = page.locator("#seite-datenmodell .dm-leiste input:visible")
    such.fill("rehabilitation")
    expect(page.locator("#typ-klinikbad")).to_be_visible()
    expect(bad).to_be_hidden()
    expect(page.locator("#dm-gruppe-reiten")).to_be_hidden()
    # Navigation hebt die Suche auf und springt
    page.locator(".dm-nav [data-ziel=dm-gruppe-luft]:visible").click()
    expect(page.locator("#dm-gruppe-luft h4").first).to_be_in_viewport()
    assert such.input_value() == ""
    # zurück zur Karte
    page.click("#ansichten [data-ansicht=bestand]")
    expect(page.locator("#seite-datenmodell")).to_be_hidden()
    expect(page.locator("#datenmodellwahl")).to_be_hidden()


def test_datenmodell_link_auf_begriff(oeffne):
    page = oeffne("#ansicht=datenmodell&modell=begriffe&begriff=typ-reithalle")
    expect(page.locator("#typ-reithalle")).to_be_in_viewport()
    expect(page.locator("#typ-reithalle")).to_have_class(re.compile("ziel"))


def test_datenmodell_diagramm(oeffne):
    """Klassendiagramm: alle Klassen, Linien, lange Klassen aufklappen (auch mit Enter)."""
    page = oeffne("#ansicht=datenmodell&modell=diagramm")
    titel = page.locator(".dm-klasse .titel")
    expect(titel).to_have_count(11)
    assert {"Sportstätte", "Sportanlage", "Stützpunkt"} <= set(titel.all_text_contents())
    assert page.locator(".dm-linie").count() >= 15
    assert page.locator(".dm-linie.verweis").count() >= 7
    text = page.locator(".dm-klasse text")
    expect(text.filter(has_text="sprungtuerme_10m")).to_have_count(0)
    mehr = page.locator("[data-mehr=Sportanlage]")
    mehr.focus()
    page.keyboard.press("Enter")
    expect(text.filter(has_text="sprungtuerme_10m")).to_have_count(1)
    expect(mehr).to_have_text("weniger anzeigen")
    # typabhängige Merkmale kursiv; darunter der Baum mit allen Typen
    expect(page.locator(".dm-klasse text.je-typ", has_text="sprungtuerme_10m")).to_have_count(1)
    expect(page.locator(".dm-baum > ul > li")).to_have_count(14)
    expect(page.locator(".dm-wurzel")).to_contain_text("Baujahr")
    blatt = page.locator(".dm-blatt", has_text="Tennishalle")
    expect(blatt.locator(".dm-marken a")).to_have_text(
        ["Länge", "Breite", "Höhe", "Felder je Belag"]
    )
    typen = page.locator(".dm-blatt > div:first-child a").all_text_contents()
    assert len(typen) == len(set(typen)) == len(modell.ANLAGENGRUPPE_VON)
    # keine Klasse überdeckt eine andere
    kaesten = page.eval_on_selector_all(
        ".dm-klasse rect",
        "els => els.map(e => [e.x, e.y, e.width, e.height].map(v => v.baseVal.value))",
    )
    for i, (x, y, b, h) in enumerate(kaesten):
        for x2, y2, b2, h2 in kaesten[i + 1 :]:
            assert x + b <= x2 or x2 + b2 <= x or y + h <= y2 or y2 + h2 <= y
    blatt.locator("a", has_text="Felder je Belag").click()
    expect(page.locator("#dm-feld-Sportanlage-felder_je_belag")).to_be_in_viewport()


def test_diagramm_pfeile_enden_am_kopf(oeffne):
    """Jeder Pfeil zeigt auf den Namen einer Klasse, nicht zufällig auf eines ihrer Felder – auch
    der einer Organisation auf ihre übergeordnete Organisation."""
    page = oeffne("#ansicht=datenmodell&modell=diagramm")
    enden = page.evaluate("""() => [...document.querySelectorAll(".dm-bez")].map(g => {
      const p = g.querySelector(".dm-linie"), e = p.getPointAtLength(p.getTotalLength());
      const ziel = [...document.querySelectorAll(".dm-klasse")].find(k => {
        const b = k.querySelector(".kopf").getBBox();
        return e.y > b.y && e.y < b.y + b.height && (Math.abs(e.x - b.x) < 4 || Math.abs(e.x - b.x - b.width) < 4);
      });
      return [g.querySelector("title").textContent, ziel ? ziel.querySelector(".titel").textContent : null];
    })""")
    assert len(enden) >= 15
    assert [t for t, ziel in enden if t.split(" → ")[1].split(" (")[0] != ziel] == []
    assert ["Organisation → Organisation (uebergeordnet, 0..1)", "Organisation"] in enden


def test_diagramm_hebt_pfeile_hervor(oeffne):
    """Maus über einem Pfeil oder seinem Feld: der Pfeil mit beiden Enden; über dem Kopf einer
    Klasse: alle ihre Pfeile; daneben: nichts."""
    page = oeffne("#ansicht=datenmodell&modell=diagramm")
    page.set_viewport_size({"width": 1500, "height": 1400})  # das ganze Diagramm im Bild
    pfeile = page.locator(".dm-bez.an")
    kaesten = page.locator(".dm-klasse.an .titel")
    pfeil = page.locator(".dm-bez", has_text="Sportstätte → Sportanlage")
    # ein Punkt auf der Linie, 5 px daneben: die Trefferfläche ist breiter als die Linie
    x, y = pfeil.locator(".dm-treffer").evaluate("""p => {
      const l = p.getPointAtLength(p.getTotalLength() * 0.6), m = p.getScreenCTM();
      return [l.x * m.a + m.e, l.y * m.d + m.f + 5]; }""")
    page.mouse.move(x, y)
    expect(pfeile).to_have_count(1)
    expect(pfeile.locator("title")).to_have_text("Sportstätte → Sportanlage (anlagen, 0..n)")
    expect(kaesten).to_have_text(["Sportstätte", "Sportanlage"])
    expect(page.locator(".dm-klasse text.an")).to_contain_text(["anlagen"])
    page.locator("[data-klasse=Sportanlage] [data-feld=sanierungen]").hover()
    expect(pfeile.locator("title")).to_have_text("Sportanlage → Sanierung (sanierungen, 0..n)")
    page.locator("[data-klasse=Sanierung] .titel").hover()
    expect(pfeile).to_have_count(2)  # von der Sportstätte und von der Sportanlage
    expect(kaesten).to_have_count(3)
    page.locator("[data-klasse=Adresse] [data-feld=plz]").hover()  # Feld ohne Pfeil
    expect(pfeile).to_have_count(0)
    page.locator("[data-klasse=Sanierung] .titel").hover()
    page.locator("#seite-datenmodell h2:visible").hover()
    expect(page.locator(".dm-diagramm svg.hebt")).to_have_count(0)


def test_datenmodell_links_haben_ein_ziel(oeffne):
    """Jeder Link in den vier Unterreitern führt zu etwas, das es gibt."""
    ziele, ids = set(), set()
    for unter in ("begriffe", "diagramm", "attribute", "vorschlaege"):
        page = oeffne(f"#ansicht=datenmodell&modell={unter}")
        page.wait_for_selector("#seite-datenmodell [data-ziel]")
        teil = page.evaluate("""() => { const s = document.getElementById("seite-datenmodell");
          return [[...s.querySelectorAll("[data-ziel]")].map(a => a.dataset.ziel),
            [...s.querySelectorAll("[id]")].map(e => e.id)]; }""")
        ziele |= set(teil[0])
        ids |= set(teil[1])
    assert len(ziele) > 150 and ziele - ids == set()


def test_datenmodell_attribute(oeffne):
    """Alle Felder je Klasse; ein Typ führt zu seiner Auswahlliste."""
    page = oeffne("#ansicht=datenmodell&modell=attribute")
    plz = page.locator("#dm-klasse-Adresse tr", has_text="PLZ")
    expect(plz).to_contain_text("fünf Ziffern")
    kategorie = page.locator("#dm-klasse-Sportstaette tr", has_text="Sportstättenkategorie")
    kategorie.locator("a", has_text="Auswahl").click()
    expect(page.locator("#dm-liste-Sportstaettenkategorie")).to_be_in_viewport()
    expect(page.locator("#dm-liste-Sportstaettenkategorie")).to_contain_text("Schwimmsportstätte")
    # der Link nennt seine Liste; sie ist nach dem Sprung hervorgehoben, nur sie
    belag = page.locator("#dm-feld-Sportanlage-bodenbelag a")
    expect(belag).to_have_text("Auswahl: Bodenbelag")
    belag.click()
    expect(page.locator("#dm-liste-Bodenbelag")).to_be_in_viewport()
    expect(page.locator("#seite-datenmodell .ziel")).to_have_attribute("id", "dm-liste-Bodenbelag")
    # Ja/Nein: kein Link, keine eigene Liste
    zugang = page.locator("#dm-feld-Sportstaette-oeffentlicher_zugang")
    expect(zugang).to_contain_text("Bool (Ja/Nein)")
    expect(zugang.locator("a")).to_have_count(0)
    expect(page.locator("#dm-liste-JaNein")).to_have_count(0)
    expect(page.locator("#dm-klasse-Vorschlag")).to_have_count(0)


def test_datenmodell_vorschlaege(oeffne):
    """Das Format der Vorschläge steht für sich; Klassen des Modells führen zu den Attributen."""
    page = oeffne("#ansicht=datenmodell&modell=vorschlaege")
    klassen = page.locator("#seite-datenmodell section h3")
    expect(klassen).to_have_text(["Vorschlag", "Neue Sportstätte", "Bezugspunkt", "Auswahllisten"])
    tabelle = page.locator("#dm-klasse-Vorschlag")
    tabelle.locator("tr", has_text="Grund des Löschens").locator("a").click()
    expect(page.locator("#dm-liste-Loeschgrund")).to_be_in_viewport()
    tabelle.locator("tr", has_text="Angaben des Stützpunkts").locator("a").click()
    gedrueckt = page.locator("#datenmodellwahl [aria-pressed=true]")
    expect(gedrueckt).to_have_text("Attribute")
    expect(page.locator("#dm-klasse-Stuetzpunkt h3")).to_be_in_viewport()
    assert "modell=attribute" in page.evaluate("location.hash")
