"""Befehl `sportstaettenatlas alkis`: ALKIS laden, Sportstätten bauen, mit daten/ abgleichen.

Zwischenergebnis in results/out/ (sportstaetten.gpkg, abgleich_altbestand.csv,
QUELLENVERMERK.txt), für die Webseite gespeichert in webseite/abgleich/alkis/ (`speichere`, im
Git). `sportstaettenatlas seite` wendet mit `auf_seite` bei jedem Lauf die Befunde aus
daten/abgleich/alkis.csv an (befunde.py).
"""

from __future__ import annotations

import csv
from pathlib import Path

from ...hilfen import ERGEBNISSE, Kontext, land
from .quellen import GEBIETE, RP

ZIEL = ERGEBNISSE / "out"
BEREICH, NAME = "abgleich", "alkis"  # Ort des Ergebnisses: webseite/abgleich/alkis/
BEFEHL = "alkis"  # erzeugt das gespeicherte Ergebnis
NEU_SPALTEN = ("sportstaette_id", "name", "typ", "lat", "lon", "verifikation_stufe")


def cmd_alkis(args):
    """ALKIS laden (Cache in results/raw) → Sportstätten bauen → mit daten/ abgleichen."""
    if not land().alkis:
        raise SystemExit(f"Den ALKIS-Abgleich gibt es für {land().name} noch nicht.")
    from ...bestand import OUTSIDE, lies_bestand, lies_stillgelegte
    from . import vor_ort, wfs
    from .klassifikation import Regelwerk
    from .pipeline import baue, schreibe
    from .zuordnung import anreichern, aus_bestand

    # zuerst den Bestand lesen: ein Fehler darin soll nicht erst nach dem Download auffallen
    try:
        # ALKIS deckt nur das eigene Land ab: ohne daten/outside/
        # mit den stillgelegten (daten/stillgelegt/): ALKIS führt sie oft noch; auf_seite zeigt
        # solche Flächen als „bestätigt – aber nicht aktuell“
        bestand = [
            d
            for d in [*lies_bestand(Path(args.bestand)), *lies_stillgelegte(Path(args.bestand))]
            if d["_land"] != OUTSIDE
        ]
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
    ziel = speichere()
    print(f"\nErgebnis in {ziel}/ (ins Git); auf die Webseite: uv run sportstaettenatlas seite")


def _befunde() -> list[dict]:
    from ...bestand import lies_befunde
    from ...hilfen import DATEN

    try:
        return lies_befunde(DATEN, "alkis")
    except ValueError as exc:
        raise SystemExit(f"Befunde: {exc}") from None


def vergleiche(vorher: dict | None, jetzt: dict, befunde: list[dict]) -> None:
    """Neue ALKIS-Flächen seit dem vorigen Ergebnis nach results/out/alkis_neu.csv (ohne neue:
    die Datei weg), verschwundene zählen, Warnung bei neuen Flächen nah an einem Befund."""
    from . import befunde as bf

    dazu, weg = bf.neu_seit(vorher, jetzt)
    liste = ZIEL / "alkis_neu.csv"
    if dazu:
        ZIEL.mkdir(parents=True, exist_ok=True)
        with liste.open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter=";", lineterminator="\n")
            w.writerow(NEU_SPALTEN)
            w.writerows([[x["properties"].get(s) for s in NEU_SPALTEN] for x in dazu])
        print(f"ALKIS: {len(dazu)} neue Sportflächen seit dem letzten Ergebnis (Liste: {liste})")
    else:
        liste.unlink(missing_ok=True)
    if weg:
        print(f"ALKIS: {weg} Sportflächen des letzten Ergebnisses gibt es nicht mehr")
    for text in bf.nahe_befunden(dazu, befunde):
        print(f"WARNUNG: ALKIS: {text}")


def speichere() -> Path:
    """Das Ergebnis aus results/out/ für die Webseite nach webseite/abgleich/alkis/ (ohne
    Befunde, die wendet auf_seite an). Verglichen mit dem vorigen Ergebnis dort: neue Flächen
    kommen nach results/out/alkis_neu.csv, Hinweise ins Log."""
    vermerk_datei = ZIEL / "QUELLENVERMERK.txt"
    if not vermerk_datei.exists():
        raise SystemExit(f"{vermerk_datei} fehlt – `sportstaettenatlas alkis` erneut ausführen.")
    import geopandas as gpd
    import pandas as pd

    from ...bestand import gebiete as gb
    from ...bestand.cli import lade_gebiete
    from ...bestand.ergebnisse import lade_datei, speichere_ergebnis
    from . import webdaten

    gpkg = ZIEL / "sportstaetten.gpkg"
    altbestand = ZIEL / "abgleich_altbestand.csv"
    bericht = pd.read_csv(altbestand) if altbestand.exists() else None
    staetten = gpd.read_file(gpkg, layer="sportstaetten")
    anlagen = gpd.read_file(gpkg, layer="sportanlagen")
    ars_von = gb.Zuordnung(lade_gebiete()["gemeinde"]).ars
    dateien = webdaten.webdaten(staetten, anlagen, bericht, ars_von)
    vorher = lade_datei(BEREICH, NAME, "sportstaetten.geojson")
    vergleiche(vorher, dateien["sportstaetten.geojson"], _befunde())
    zeilen_vermerk = vermerk_datei.read_text("utf-8").splitlines()
    vermerk = " | ".join(z for z in zeilen_vermerk if z and not z.startswith("Lizenz:"))
    return speichere_ergebnis(BEREICH, NAME, webdaten.TITEL, dateien, webdaten.DATEIEN, vermerk)


def auf_seite(k: Kontext, inhalte: dict) -> tuple[dict, dict]:
    """Das gespeicherte Ergebnis mit den Befunden aus daten/abgleich/alkis.csv (befunde.py);
    ändert `inhalte`."""
    from ...bestand import OUTSIDE, lies_stillgelegte
    from ...hilfen import DATEN
    from . import befunde as bf
    from . import webdaten

    namen = {str(d.get("id")): d.get("name") for d in k.bestand if d.get("name")}
    still = lies_stillgelegte(DATEN)
    namen |= {str(d["id"]): d["name"] for d in still if d.get("name")}
    im_land = {str(d["id"]) for d in k.bestand if d.get("_land") != OUTSIDE and d.get("lage")}
    fehlen, weg = bf.veraltet(inhalte, im_land, {str(d["id"]) for d in still})
    if fehlen or weg:
        print(
            f"Hinweis: ALKIS-Abgleich älter als der Bestand ({fehlen} Sportstätten fehlen darin, "
            f"{weg} gibt es nicht mehr) – uv run sportstaettenatlas -v alkis"
        )
    for w in bf.wende_an(inhalte, _befunde(), namen):
        print(f"WARNUNG: ALKIS: {w}")
    lagen = {
        str(d["id"]): (float(la["lon"]), float(la["lat"]))
        if (la := d.get("lage") or {}).get("lon") is not None and la.get("lat") is not None
        else None
        for d in still
    }
    bf.stillgelegte(inhalte, lagen, {str(d.get("id")) for d in k.bestand}, k.ars_von)
    return inhalte, webdaten.DATEIEN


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
