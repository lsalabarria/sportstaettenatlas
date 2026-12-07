"""Befehl `seite`: die Webseite für GitHub Pages (docs/) bauen."""

from __future__ import annotations

import contextlib
import datetime as dt
import functools
import json
from pathlib import Path

from ..abgleich.alkis import cli as alkis_cli
from ..abgleich.schulen import cli as schulen_cli
from ..analysen import versorgung
from ..bestand.cli import (
    REGELVERSTOESSE,
    lade_gebiete,
    lies_daten,
    pruefe_und_melde,
)
from ..bestand.pruefung import fuer_webseite as regeln_fuer_webseite
from ..hilfen import DATEN, DOCS, WEBSEITE, Kontext, land

# Ergebnisse des Datenabgleichs und der Analysen (hilfen.Kontext: fuer_webseite, auf_seite);
# eine neue Quelle oder Analyse kommt hier dazu (im Browser: abgleich.js bzw. analysen.js)
ERGEBNISSE = (alkis_cli, schulen_cli, versorgung)


def _vorher(ordner: Path, datei: str) -> dict | None:
    """Datei des vorigen Ergebnisses (JSON) oder None."""
    pfad = ordner / datei
    return json.loads(pfad.read_text("utf-8")) if pfad.exists() else None


def baue_ergebnisse(bestand: list, ars_von, regelverstoesse: list) -> tuple[dict, dict, list[str]]:
    """Ergebnisse für docs/: ({Name: (Titel, Inhalte, Texte)} für Datenabgleich und Analysen,
    Quellenvermerke). Erst speichert jedes Ergebnis, was aus seiner Quelle kommt
    (fuer_webseite, nur wo die Quelle vorliegt), dann rechnet auf_seite daraus mit dem
    aktuellen Bestand, was auf die Seite kommt – bei jedem Lauf, auch in CI."""
    from .bauen import lade_ergebnisse, speichere_ergebnis

    kontexte = {}
    for teil in ERGEBNISSE:
        ordner = WEBSEITE / teil.BEREICH
        kontexte[teil] = k = Kontext(
            bestand, ars_von, land().kuerzel, functools.partial(_vorher, ordner / teil.NAME)
        )
        if ergebnis := teil.fuer_webseite(k):
            speichere_ergebnis(ordner, teil.NAME, *ergebnis)
            print(f"{ergebnis[0]}: Ergebnis nach {ordner / teil.NAME}/ (ins Git).")
    bereiche: dict[str, dict] = {}
    vermerke: list[str] = []
    for bereich in ("abgleich", "analysen"):
        bereiche[bereich], v = lade_ergebnisse(WEBSEITE / bereich)
        vermerke += v
    for teil in ERGEBNISSE:
        gespeichert = bereiche[teil.BEREICH].get(teil.NAME)
        if gespeichert and hasattr(teil, "auf_seite"):
            titel, inhalte, _ = gespeichert
            bereiche[teil.BEREICH][teil.NAME] = (titel, *teil.auf_seite(kontexte[teil], inhalte))
    abgleich = bereiche["abgleich"]
    if not abgleich:
        print(f"Hinweis: kein Ergebnis in {WEBSEITE}/abgleich – der Datenabgleich fehlt.")
    # Regelverstöße: bei jedem Lauf neu, nur in docs/ (die Liste selbst steht in daten/erzeugt/)
    stand = dt.datetime.now().astimezone().date().isoformat()
    abgleich["regeln"] = (
        "Regelverstöße",
        {"regelverstoesse.json": regeln_fuer_webseite(regelverstoesse, stand)},
        {
            "regelverstoesse.json": "Auffälligkeiten im Bestand (wie daten/erzeugt/regelverstoesse.csv) und die geprüften Regeln"
        },
    )
    return abgleich, bereiche["analysen"], vermerke


def cmd_seite(args):
    """Statische Webseite für GitHub Pages (Ordner docs/) erzeugen."""
    from ..bestand import gebiete as gb
    from ..bestand import lies_sportkomplexe, lies_stuetzpunkte
    from ..modell import schreibe_doku
    from .bauen import schreibe_webseite

    bestand, organisationen, verstoesse = lies_daten()
    for hinweis in schreibe_doku(DATEN):
        print(hinweis)
    gebiete = lade_gebiete()
    regelverstoesse = pruefe_und_melde(bestand, organisationen, verstoesse, gebiete)
    ars_von = gb.Zuordnung(gebiete["gemeinde"]).ars
    abgleich, analysen, vermerke = baue_ergebnisse(bestand, ars_von, regelverstoesse)
    vermerke.append(gb.QUELLENVERMERK.format(jahr=dt.datetime.now(dt.UTC).year))

    info = schreibe_webseite(
        DOCS,
        bestand=bestand,
        gebiete=gebiete,
        abgleich=abgleich,
        analysen=analysen,
        ars_von=ars_von,
        quellenvermerk=" | ".join(vermerke),
        titel=land().titel,
        organisationen=organisationen,
        von_hand=WEBSEITE,
        sportkomplexe=lies_sportkomplexe(DATEN),
        stuetzpunkte=lies_stuetzpunkte(DATEN),
    )
    print(f"Webseite: {DOCS}/  ({info['gesamt'] / 1e6:.1f} MB)")
    for name, _, anzahl, groesse in info["dateien"]:
        objekte = "" if anzahl is None else f"{anzahl} Objekte, "
        print(f"  daten/{name}: {objekte}{groesse / 1e6:.1f} MB")
    if info["entfernt"]:
        weg = ", ".join(f"{k}: {v}" for k, v in sorted(info["entfernt"].items()))
        print(f"Nicht veröffentlicht (Kontaktdaten): {weg}")
    if info["ausserhalb"]:
        print(
            f"Nicht auf der Karte: {info['ausserhalb']} Sportstätten, deren Lage in keiner Gemeinde "
            f"von {land().name} liegt (Lage korrigieren oder nach daten/outside/<Land>/ "
            f"verschieben; Liste in daten/{REGELVERSTOESSE})."
        )
    if not info["leaflet_lokal"]:
        print("Hinweis: Leaflet nicht heruntergeladen – die Seite lädt es von unpkg.com.")
    if info["neu_angelegt"]:
        print("Neu angelegt (wird nie überschrieben): " + ", ".join(info["neu_angelegt"]))
        print(f"  → in {WEBSEITE}/ die Platzhalter ausfüllen.")
    if args.vorschau:
        _vorschau(DOCS)


def _vorschau(ordner: Path, port: int = 8000) -> None:
    """Seite lokal über einen kleinen Webserver zeigen (wie später auf GitHub Pages)."""
    import functools
    import http.server
    import webbrowser

    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ordner))
    with http.server.ThreadingHTTPServer(("127.0.0.1", port), handler) as server:
        url = f"http://localhost:{port}/"
        print(f"Vorschau: {url}  (beenden mit Strg+C)")
        webbrowser.open(url)
        with contextlib.suppress(KeyboardInterrupt):
            server.serve_forever()


def befehle(sub) -> None:
    """Befehle dieses Teils an den Parser von `sportstaettenatlas` hängen."""
    sp = sub.add_parser("seite", help="Webseite für GitHub Pages (docs/) erzeugen")
    sp.add_argument("--vorschau", action="store_true", help="danach lokal im Browser zeigen")
    sp.set_defaults(func=cmd_seite)
