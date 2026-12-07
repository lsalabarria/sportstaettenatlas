"""Befehl `sportstaettenatlas alkis`: ALKIS laden, Sportstätten bauen, mit daten/ abgleichen.

Ergebnis in results/out/ (sportstaetten.gpkg, abgleich_altbestand.csv, QUELLENVERMERK.txt);
`sportstaettenatlas seite` bringt es mit `fuer_webseite` auf die Webseite – dabei gelten die
Befunde aus daten/abgleich/alkis.csv (befunde.py).
"""

from __future__ import annotations

from pathlib import Path

from ...hilfen import ERGEBNISSE, Kontext, land
from .quellen import GEBIETE, RP

ZIEL = ERGEBNISSE / "out"
BEREICH, NAME = "abgleich", "alkis"  # Ort des Ergebnisses: webseite/abgleich/alkis/


def cmd_alkis(args):
    """ALKIS laden (Cache in results/raw) → Sportstätten bauen → mit daten/ abgleichen."""
    if not land().alkis:
        raise SystemExit(f"Den ALKIS-Abgleich gibt es für {land().name} noch nicht.")
    from ...bestand import OUTSIDE, lies_bestand
    from . import vor_ort, wfs
    from .klassifikation import Regelwerk
    from .pipeline import baue, schreibe
    from .zuordnung import anreichern, aus_bestand

    # zuerst den Bestand lesen: ein Fehler darin soll nicht erst nach dem Download auffallen
    try:
        # ALKIS deckt nur das eigene Land ab: ohne daten/outside/
        bestand = [d for d in lies_bestand(Path(args.bestand)) if d["_land"] != OUTSIDE]
    except ValueError as exc:
        raise SystemExit(f"Datenbestand: {exc}") from None
    if not bestand:
        raise SystemExit(f"Kein Datenbestand unter {args.bestand}/ – zuerst `bestand` ausführen.")

    regeln = Regelwerk.laden()
    bbox = GEBIETE[args.gebiet]
    print("1/3 ALKIS laden …")
    roh = {}
    for typ, typename, feld, muster in (
        ("nutzung", RP.typ_nutzung, "nutzart", [regeln.nutzart]),
        ("gebaeude", RP.typ_gebaeude, "funktion", regeln.stichwoerter_gebaeude()),
    ):
        cache = ERGEBNISSE / "raw" / f"rp_{args.gebiet}_{typ}.gpkg"
        roh[typ] = wfs.lade(RP, typename, bbox, cache, feld=feld, muster=muster, neu=args.neu)

    print("2/3 Sportstätten und Sportanlagen bauen …")
    atlas = aus_bestand(bestand)
    ergebnis = baue(roh["nutzung"], roh["gebaeude"], regeln, atlas)
    print(f"    {len(ergebnis.sportstaetten)} Sportstätten, {len(ergebnis.sportanlagen)} Anlagen")

    print(f"3/3 mit dem Datenbestand abgleichen ({len(bestand)} Sportstätten) …")
    st, an, bericht = anreichern(ergebnis.sportstaetten, ergebnis.sportanlagen, atlas)
    # was ALKIS dort führt, wo es keine Sportstätte gibt (Abfrage je Ort, mit Zwischenspeicher)
    bericht.abgleich_altbestand = vor_ort.ergaenze(bericht.abgleich_altbestand, atlas, RP)
    schreibe(st, an, bericht, ZIEL, RP, bbox)
    print("\n".join(bericht.zeilen))
    print(f"\nErgebnis in {ZIEL}/. Auf die Webseite bringen: uv run sportstaettenatlas seite")


def fuer_webseite(k: Kontext):
    """(Titel, {Datei: Inhalt}, {Datei: Beschreibung}, Quellenvermerk) – None ohne Ergebnis.

    Wendet die Befunde aus daten/abgleich/alkis.csv an (befunde.py) und vergleicht mit dem
    letzten Ergebnis (sportstaetten.geojson): neue Flächen kommen nach results/out/alkis_neu.csv,
    Hinweise ins Log."""
    gpkg = ZIEL / "sportstaetten.gpkg"
    if not gpkg.exists():
        return None
    import geopandas as gpd
    import pandas as pd

    from ...bestand import lies_befunde
    from ...hilfen import DATEN
    from . import befunde as bf
    from . import webdaten

    csv = ZIEL / "abgleich_altbestand.csv"
    bericht = pd.read_csv(csv) if csv.exists() else None
    staetten = gpd.read_file(gpkg, layer="sportstaetten")
    anlagen = gpd.read_file(gpkg, layer="sportanlagen")
    dateien = webdaten.webdaten(staetten, anlagen, bericht, k.ars_von)
    namen = {str(d.get("id")): d.get("name") for d in k.bestand if d.get("name")}
    try:
        befunde = lies_befunde(DATEN, "alkis")
    except ValueError as exc:
        raise SystemExit(f"Befunde: {exc}") from None
    for w in bf.wende_an(dateien, befunde, namen):
        print(f"WARNUNG: ALKIS: {w}")
    dazu, weg = bf.neu_seit(k.vorher("sportstaetten.geojson"), dateien["sportstaetten.geojson"])
    if dazu:
        ziel = ZIEL / "alkis_neu.csv"
        spalten = ["sportstaette_id", "name", "typ", "lat", "lon", "verifikation_stufe"]
        pd.DataFrame([{k: f["properties"].get(k) for k in spalten} for f in dazu]).to_csv(
            ziel, sep=";", index=False
        )
        print(f"ALKIS: {len(dazu)} neue Sportflächen seit dem letzten Ergebnis (Liste: {ziel})")
    if weg:
        print(f"ALKIS: {weg} Sportflächen des letzten Ergebnisses gibt es nicht mehr")
    for w in bf.nahe_befunden(dazu, befunde):
        print(f"WARNUNG: ALKIS: {w}")
    zeilen = (ZIEL / "QUELLENVERMERK.txt").read_text("utf-8").splitlines()
    vermerk = " | ".join(z for z in zeilen if z and not z.startswith("Lizenz:"))
    return webdaten.TITEL, dateien, webdaten.DATEIEN, vermerk


def befehle(sub) -> None:
    sp = sub.add_parser(
        "alkis", help="ALKIS laden, Sportstätten bauen und mit dem Datenbestand abgleichen"
    )
    sp.add_argument(
        "--gebiet",
        default="rlp",
        choices=sorted(GEBIETE),
        help="Ausschnitt (Standard: ganz Rheinland-Pfalz; zum Ausprobieren koblenz-innenstadt)",
    )
    sp.add_argument("--neu", action="store_true", help="ALKIS neu laden statt aus dem Cache")
    sp.add_argument("--bestand", default="daten", help="Ordner des Datenbestands (Standard: daten)")
    sp.set_defaults(func=cmd_alkis)
