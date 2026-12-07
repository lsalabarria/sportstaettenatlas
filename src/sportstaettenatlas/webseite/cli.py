"""Befehl `seite`: die Webseite für GitHub Pages (docs/) bauen."""

from __future__ import annotations

import contextlib
import datetime as dt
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
from ..hilfen import DATEN, DOCS, WEBSEITE, land


def cmd_seite(args):
    """Statische Webseite für GitHub Pages (Ordner docs/) erzeugen."""
    from ..bestand import gebiete as gb
    from ..bestand import lies_sportkomplexe, lies_stuetzpunkte
    from ..modell import schreibe_doku
    from .bauen import lade_ergebnisse, schreibe_webseite, speichere_ergebnis

    bestand, organisationen, verstoesse = lies_daten()
    for hinweis in schreibe_doku(DATEN):
        print(hinweis)
    gebiete = lade_gebiete()
    pruefe_und_melde(bestand, organisationen, verstoesse, gebiete)
    ars_von = gb.Zuordnung(gebiete["gemeinde"]).ars
    vorher_pfad = WEBSEITE / "abgleich" / "alkis" / "sportstaetten.geojson"
    vorher = json.loads(vorher_pfad.read_text("utf-8")) if vorher_pfad.exists() else None
    namen = {str(d.get("id")): d.get("name") for d in bestand if d.get("name")}
    if alkis := alkis_cli.fuer_webseite(ars_von, namen, vorher):
        titel, dateien, texte, vermerk = alkis
        speichere_ergebnis(WEBSEITE / "abgleich", "alkis", titel, dateien, texte, vermerk)
        print(f"ALKIS-Ergebnis aus results/out nach {WEBSEITE}/abgleich/alkis/ (ins Git).")
    if schulen := schulen_cli.fuer_webseite(bestand, ars_von):
        speichere_ergebnis(WEBSEITE / "abgleich", "schulen", *schulen)
        print(f"Schulen aus results/out nach {WEBSEITE}/abgleich/schulen/ (ins Git).")
    if (WEBSEITE / "analysen" / "alkis").exists():
        print(
            f"Hinweis: {WEBSEITE}/analysen/alkis/ gehört jetzt nach {WEBSEITE}/abgleich/alkis/ "
            f"(git mv {WEBSEITE}/analysen/alkis {WEBSEITE}/abgleich/alkis)"
        )
    vorher_v = WEBSEITE / "analysen" / versorgung.NAME / "kreise.json"
    vorher = json.loads(vorher_v.read_text("utf-8")) if vorher_v.exists() else None
    if v := versorgung.fuer_webseite(bestand, ars_von, land().kuerzel, vorher):
        speichere_ergebnis(WEBSEITE / "analysen", versorgung.NAME, *v)
        print(f"Versorgung je Kreis nach {WEBSEITE}/analysen/{versorgung.NAME}/ (ins Git).")
    else:
        print(
            "Hinweis: keine Einwohner – für die Versorgung je Kreis: uv run sportstaettenatlas einwohner"
        )
    abgleich, vermerke = lade_ergebnisse(WEBSEITE / "abgleich")
    analysen, vermerke_analysen = lade_ergebnisse(WEBSEITE / "analysen")
    analysen.pop("alkis", None)  # alter Ort, siehe Hinweis
    vermerke += vermerke_analysen
    vermerke.append(gb.QUELLENVERMERK.format(jahr=dt.datetime.now(dt.UTC).year))
    if not abgleich:
        print(f"Hinweis: kein Ergebnis in {WEBSEITE}/abgleich – der ALKIS-Abgleich fehlt.")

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
