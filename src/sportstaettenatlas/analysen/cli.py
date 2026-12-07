"""Befehle der Analysen: die Suche nach Webseiten von Vereinen (`crawler`) und die Einwohner für
die Versorgung je Kreis (`einwohner`). Analysen lesen daten/ nur; ihre Ergebnisse landen in
results/."""

from __future__ import annotations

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
    sp.add_argument("--neu", action="store_true", help="neu laden statt aus dem Zwischenspeicher")
    sp.set_defaults(func=cmd_einwohner)


def cmd_einwohner(args):
    from ..hilfen import land
    from . import versorgung

    try:
        ew = versorgung.lade_einwohner(land().kuerzel, neu=args.neu)
    except Exception as exc:  # noqa: BLE001 – Netz, Dienst geändert …
        raise SystemExit(f"Einwohner nicht verfügbar ({exc}).") from None
    for k, w in sorted(ew["kreise"].items(), key=lambda x: x[1]["name"] or ""):
        print(f"{k}  {w['name']:<32} {w['ewz']:>9,}".replace(",", "."))
    summe = sum(w["ewz"] for w in ew["kreise"].values())
    print(
        f"{len(ew['kreise'])} Kreise, {summe:,} Einwohner (abgerufen {ew['abruf']}). ".replace(
            ",", "."
        )
        + "Auf die Webseite: uv run sportstaettenatlas seite"
    )
