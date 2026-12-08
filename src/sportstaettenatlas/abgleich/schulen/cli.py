"""Befehl `sportstaettenatlas schulen`: Schulen aus dem Export der Schuldatenbank lesen und ihre
Lage über Nominatim bestimmen (einmalig etwa 30 Minuten, danach aus dem Zwischenspeicher).

Ergebnis: die Schulen mit ihrer Lage (ohne Telefon) in webseite/abgleich/schulen/lagen.json (im
Git) und results/out/schulen_ohne_lage.csv zum Prüfen (eine richtige Lage lässt sich als
Ausnahme „Lage korrigiert“ nachtragen). `seite` gleicht sie bei jedem Lauf mit dem Bestand ab
(`auf_seite`, auch in CI).
"""

from __future__ import annotations

import csv
from pathlib import Path

from ...hilfen import ERGEBNISSE, Kontext
from .quelle import FELDER, QUELLE, QUELLE_URL

ZIEL = ERGEBNISSE / "out"
BEREICH, NAME = "abgleich", "schulen"
BEFEHL = "schulen"  # erzeugt das gespeicherte Ergebnis
EXPORT = ERGEBNISSE / "raw" / "schulen"  # hier liegt der CSV-Export (nicht im Git)
CACHE = ERGEBNISSE / "cache" / "schulen_lage.json"
TITEL = "Schulen"
GESPEICHERT = "lagen.json"  # in webseite/abgleich/schulen/ (im Git), nicht auf der Seite
GESPEICHERT_TEXT = "Schulen aus der Schuldatenbank mit ihrer Lage (Nominatim)"
DATEIEN = {  # auf der Seite (docs/)
    "schulen.geojson": "Schulen mit den Sportstätten des Atlas im Umkreis",
    "zusammenfassung.json": "Schulen je Gemeinde: mit, ohne Sportstätte im Umkreis, Ausnahmen",
}


def _export(pfad: str | None) -> Path:
    if pfad:
        return Path(pfad)
    kandidaten = sorted(EXPORT.glob("*.csv"))
    if not kandidaten:
        raise SystemExit(
            f"Kein Export unter {EXPORT}/ – die CSV von {QUELLE_URL} dorthin legen "
            "(oder --export DATEI)."
        )
    return kandidaten[-1]


def cmd_schulen(args):
    from . import lage
    from .quelle import lies_export

    pfad = _export(args.export)
    try:
        schulen = lies_export(pfad)
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    print(f"1/2 {len(schulen)} Schulen aus {pfad}")
    print("2/2 Lage über Nominatim (OpenStreetMap), eine Anfrage je Sekunde …")
    lagen = lage.finde_lagen(schulen, CACHE, neu=args.neu, fehlende=args.fehlende, fortschritt=True)
    mit_lage = []
    for s in schulen:
        t = lagen.get(lage.schluessel(s)) or {"lat": None, "lon": None, "lage_quelle": ""}
        mit_lage.append({**{k: s.get(k) or "" for k in FELDER}, **t})
    ohne = [s for s in mit_lage if s["lat"] is None]
    ZIEL.mkdir(parents=True, exist_ok=True)
    with (ZIEL / "schulen_ohne_lage.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, FELDER, delimiter=";", lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(ohne)
    ziel = speichere(mit_lage)
    print(
        f"{len(mit_lage) - len(ohne)} Schulen mit Lage, {len(ohne)} ohne (Liste: "
        f"{ZIEL}/schulen_ohne_lage.csv). Gespeichert in {ziel}/ (ins Git); auf die Webseite: "
        "uv run sportstaettenatlas seite"
    )


def speichere(schulen: list[dict]) -> Path:
    """Die Schulen mit ihrer Lage nach webseite/abgleich/schulen/ (GESPEICHERT); den Abgleich
    mit dem Bestand und die Ausnahmen rechnet auf_seite."""
    from ...bestand.ergebnisse import speichere_ergebnis
    from .lage import QUELLENVERMERK

    vermerk = f"Schulen: {QUELLE} ({QUELLE_URL}) | {QUELLENVERMERK}"
    inhalt, text = {GESPEICHERT: schulen}, {GESPEICHERT: GESPEICHERT_TEXT}
    return speichere_ergebnis(BEREICH, NAME, TITEL, inhalt, text, vermerk)


def auf_seite(k: Kontext, inhalte: dict) -> tuple[dict, dict]:
    """Schulen mit den Sportstätten des Bestands im Umkreis und den Ausnahmen aus
    daten/abgleich/schulen.csv (umkreis.py): schulen.geojson und zusammenfassung.json."""
    from ...bestand import OUTSIDE, lies_befunde
    from ...hilfen import DATEN
    from .umkreis import webdaten

    try:
        befunde = lies_befunde(DATEN, "schulen")
    except ValueError as exc:
        raise SystemExit(f"Ausnahmen: {exc}") from None
    staetten = [d for d in k.bestand if d.get("_land") != OUTSIDE]
    dateien, warnungen = webdaten(inhalte[GESPEICHERT], staetten, befunde, k.ars_von)
    for w in warnungen:
        print(f"WARNUNG: Schulen: {w}")
    z = dateien["zusammenfassung.json"]
    summe = [sum(x) for x in zip(*z["je_gemeinde"].values(), z["ohne_gemeinde"], strict=False)]
    print("Schulen: " + ", ".join(f"{n} {t}" for t, n in zip(z["status"], summe, strict=True)))
    return dateien, DATEIEN


def befehle(sub) -> None:
    sp = sub.add_parser(
        "schulen", help="Schulen aus der Schuldatenbank lesen und ihre Lage bestimmen (Nominatim)"
    )
    sp.add_argument(
        "--export", help=f"CSV-Export der Schuldatenbank (Standard: die neueste in {EXPORT}/)"
    )
    wie = sp.add_mutually_exclusive_group()
    wie.add_argument(
        "--fehlende",
        action="store_true",
        help="auch die Adressen erneut anfragen, die bisher nicht gefunden wurden",
    )
    wie.add_argument(
        "--neu",
        action="store_true",
        help="alle Adressen neu anfragen (dauert für alle Schulen etwa eine halbe Stunde; "
        "der Zwischenspeicher bleibt bis zur jeweils neuen Antwort erhalten)",
    )
    sp.set_defaults(func=cmd_schulen)
