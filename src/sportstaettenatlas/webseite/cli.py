"""Befehl `seite`: die Webseite für GitHub Pages (docs/) bauen."""

from __future__ import annotations

import contextlib
import datetime as dt
import functools
from pathlib import Path

from ..abgleich.alkis import cli as alkis_cli
from ..abgleich.schulen import cli as schulen_cli
from ..analysen import erreichbarkeit, versorgung
from ..bestand.cli import lade_gebiete, lies_daten, pruefe_und_melde
from ..bestand.ergebnisse import lade_ergebnisse
from ..bestand.pruefung import fuer_webseite as regeln_fuer_webseite
from ..hilfen import DATEN, DOCS, WEBSEITE, Kontext, land

# Ergebnisse des Datenabgleichs und der Analysen (hilfen.Kontext); eine neue Quelle oder
# Analyse kommt hier dazu (im Browser: abgleich.js bzw. analysen.js)
ERGEBNISSE = (alkis_cli, schulen_cli, versorgung, erreichbarkeit)


def baue_ergebnisse(
    bestand: list, ars_von, regelverstoesse: list, ordner: Path = WEBSEITE
) -> tuple[dict, dict, list[str]]:
    """Ergebnisse für docs/: ({Name: (Titel, Inhalte, Texte)} für Datenabgleich und Analysen,
    Quellenvermerke). Aus dem, was die Befehle der Quellen in webseite/ gespeichert haben,
    rechnet auf_seite mit dem aktuellen Bestand, was auf die Seite kommt – bei jedem Lauf, auch
    in CI. Schreibt nichts."""
    k = Kontext(bestand, ars_von, land().kuerzel)
    bereiche: dict[str, dict] = {}
    vermerke: list[str] = []
    for bereich in ("abgleich", "analysen"):
        bereiche[bereich], v = lade_ergebnisse(bereich, ordner)
        vermerke += v
    for teil in ERGEBNISSE:
        gespeichert = bereiche[teil.BEREICH].get(teil.NAME)
        if gespeichert is None:
            print(
                f"Hinweis: kein Ergebnis in {ordner / teil.BEREICH / teil.NAME}/ – "
                f"uv run sportstaettenatlas {teil.BEFEHL}"
            )
            continue
        titel, inhalte, _ = gespeichert
        bereiche[teil.BEREICH][teil.NAME] = (titel, *teil.auf_seite(k, inhalte))
    # Regelverstöße: bei jedem Lauf neu (die Liste im Git: `pruefen`, daten/erzeugt/)
    stand = dt.datetime.now().astimezone().date().isoformat()
    bereiche["abgleich"]["regeln"] = (
        "Regelverstöße",
        {"regelverstoesse.json": regeln_fuer_webseite(regelverstoesse, stand)},
        {
            "regelverstoesse.json": "Auffälligkeiten im Bestand (wie daten/erzeugt/regelverstoesse.csv) und die geprüften Regeln"
        },
    )
    return bereiche["abgleich"], bereiche["analysen"], vermerke


def cmd_seite(args):
    """Statische Webseite für GitHub Pages (Ordner docs/) erzeugen."""
    from ..bestand import gebiete as gb
    from ..bestand import lies_datenstand, lies_sportkomplexe, lies_stuetzpunkte
    from .bauen import schreibe_webseite
    from .versionen import je_sportstaette

    bestand, organisationen, verstoesse = lies_daten()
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
        konfig=WEBSEITE / "konfig.js",
        sportkomplexe=lies_sportkomplexe(DATEN),
        stuetzpunkte=lies_stuetzpunkte(DATEN),
        versionen=(versionen := je_sportstaette(bestand, DATEN)),
        datenstand=lies_datenstand(DATEN),
    )
    if not versionen[0]:
        print(
            "Hinweis: ohne Git-Historie (oder flacher Klon) – die Liste zeigt kein Änderungsdatum."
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
            f"verschieben; Liste im Reiter Datenabgleich → Regelverstöße)."
        )
    if not info["leaflet_lokal"]:
        print("Hinweis: Leaflet nicht heruntergeladen – die Seite lädt es von unpkg.com.")
    if info["konfig_vorlage"]:
        print(
            f"Hinweis: {WEBSEITE}/konfig.js fehlt – die Seite nutzt die Vorlage. Für eigene "
            f"Einstellungen {DOCS}/konfig.js nach {WEBSEITE}/ kopieren und anpassen."
        )
    if args.vorschau:
        _vorschau(DOCS)


def _vorschau(ordner: Path, port: int = 8000) -> None:
    """Seite lokal über einen kleinen Webserver zeigen (wie später auf GitHub Pages)."""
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
