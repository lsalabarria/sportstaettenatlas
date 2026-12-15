"""Befehle der Analysen: die Suche nach Webseiten von Vereinen (`crawler`), die Einwohner für
die Versorgung je Kreis (`einwohner`) und das Einwohnergitter für die Erreichbarkeit
(`einwohner-gitter`). Analysen lesen daten/ nur; ihre Ergebnisse landen in
results/ bzw. webseite/analysen/."""

from __future__ import annotations

from pathlib import Path

from . import crawler


def befehle(sub) -> None:
    """Befehle dieses Teils an den Parser von `sportstaettenatlas` hängen."""
    sp = sub.add_parser(
        "crawler",
        help="Webseiten für Vereine ohne Webseite suchen (OSM, Wikidata, Domains raten) → "
        "results/vereinswebseiten.csv",
    )
    crawler.argumente(sp)
    sp.set_defaults(func=lambda a: crawler.ausfuehren(a))
    sp = sub.add_parser(
        "einwohner", help="Einwohner je Kreis (BKG, VG250-EW) für die Versorgung je Kreis laden"
    )
    sp.set_defaults(func=cmd_einwohner)
    sp = sub.add_parser(
        "einwohner-gitter",
        help="Einwohner im 100-m-Gitter (Zensus 2022) für die Erreichbarkeit laden",
    )
    sp.add_argument(
        "--datei",
        type=Path,
        help="ZIP oder CSV des Gitters, schon heruntergeladen (sonst vom Statistischen Bundesamt)",
    )
    sp.set_defaults(func=cmd_einwohner_gitter)


def cmd_einwohner(args):
    from ..hilfen import land
    from . import versorgung

    try:
        ew = versorgung.lade_einwohner(land().kuerzel)
    except Exception as exc:  # noqa: BLE001 – Netz, Dienst geändert …
        raise SystemExit(f"Einwohner nicht verfügbar ({exc}).") from None
    for k, w in sorted(ew["kreise"].items(), key=lambda x: x[1]["name"] or ""):
        print(f"{k}  {w['name']:<32} {w['ewz']:>9,}".replace(",", "."))
    summe = sum(w["ewz"] for w in ew["kreise"].values())
    print(
        f"{len(ew['kreise'])} Kreise, {summe:,} Einwohner (abgerufen {ew['abruf']}). ".replace(
            ",", "."
        )
        + f"Gespeichert in {versorgung.speichere(ew)}/ (ins Git); auf die Webseite: "
        "uv run sportstaettenatlas seite"
    )


def cmd_einwohner_gitter(args):
    from ..bestand.cli import lade_gebiete
    from . import erreichbarkeit as er

    gebiete = lade_gebiete()
    print("Gitter laden und den Gemeinden zuordnen (einige Minuten) …")
    try:
        gitter = er.lade_gitter(gebiete["gemeinde"], args.datei)
    except Exception as exc:  # noqa: BLE001 – Netz, Datei, Format geändert …
        raise SystemExit(f"Einwohnergitter nicht verfügbar ({exc}).") from None
    summe = sum(gitter["ew"])
    print(
        f"{len(gitter['ew']):,} bewohnte Zellen in {len(gitter['gemeinden']):,} Gemeinden, "
        f"{summe:,} Einwohner. ".replace(",", ".")
        + f"Gespeichert in {er.speichere(gitter)}/ (ins Git); auf die Webseite: "
        "uv run sportstaettenatlas seite"
    )
