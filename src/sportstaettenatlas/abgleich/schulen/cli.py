"""Befehl `sportstaettenatlas schulen`: Schulen aus dem Export der Schuldatenbank lesen und ihre
Lage über Nominatim bestimmen (einmalig etwa 30 Minuten, danach aus dem Zwischenspeicher).

Ergebnis: results/out/schulen.csv (ohne Telefon) und results/out/schulen_ohne_lage.csv (zum
Prüfen; eine richtige Lage lässt sich als Ausnahme „Lage korrigiert“ nachtragen). `seite`
speichert die Schulen mit ihrer Lage in webseite/abgleich/schulen/lagen.json (`fuer_webseite`)
und gleicht sie bei jedem Lauf mit dem Bestand ab (`auf_seite`, auch in CI).
"""

from __future__ import annotations

import csv
from pathlib import Path

from ...hilfen import ERGEBNISSE, Kontext
from .quelle import FELDER, QUELLE, QUELLE_URL

ZIEL = ERGEBNISSE / "out"
BEREICH, NAME = "abgleich", "schulen"
EXPORT = ERGEBNISSE / "raw" / "schulen"  # hier liegt der CSV-Export (nicht im Git)
CACHE = ERGEBNISSE / "cache" / "schulen_lage.json"
SPALTEN = (*FELDER, "lat", "lon", "lage_quelle")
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
    ZIEL.mkdir(parents=True, exist_ok=True)
    ohne = []
    with (ZIEL / "schulen.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, SPALTEN, delimiter=";", lineterminator="\n")
        w.writeheader()
        for s in schulen:
            t = lagen.get(lage.schluessel(s)) or {}
            w.writerow({**s, **t})
            if not t:
                ohne.append(s)
    with (ZIEL / "schulen_ohne_lage.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, FELDER, delimiter=";", lineterminator="\n")
        w.writeheader()
        w.writerows(ohne)
    print(
        f"Ergebnis in {ZIEL}/schulen.csv: {len(schulen) - len(ohne)} mit Lage, {len(ohne)} ohne "
        f"(Liste: {ZIEL}/schulen_ohne_lage.csv). Auf die Webseite: uv run sportstaettenatlas seite"
    )


def lies_ergebnis(pfad: Path | None = None) -> list[dict] | None:
    """results/out/schulen.csv → Schulen mit lat/lon (Zahl oder None); None ohne Datei."""
    pfad = pfad or ZIEL / "schulen.csv"
    if not pfad.exists():
        return None
    with pfad.open(encoding="utf-8", newline="") as f:
        out = []
        for z in csv.DictReader(f, delimiter=";"):
            s: dict = {k: z.get(k) or "" for k in SPALTEN}
            for k in ("lat", "lon"):
                s[k] = float(s[k]) if s[k] else None
            out.append(s)
    return out


def fuer_webseite(k: Kontext):
    """(Titel, {Datei: Inhalt}, {Datei: Beschreibung}, Quellenvermerk) – None ohne Ergebnis von
    `schulen`. Gespeichert werden die Schulen mit ihrer Lage (GESPEICHERT); den Abgleich mit
    dem Bestand und die Ausnahmen rechnet auf_seite."""
    schulen = lies_ergebnis()
    if schulen is None:
        return None
    from .lage import QUELLENVERMERK

    vermerk = f"Schulen: {QUELLE} ({QUELLE_URL}) | {QUELLENVERMERK}"
    return TITEL, {GESPEICHERT: schulen}, {GESPEICHERT: GESPEICHERT_TEXT}, vermerk


def auf_seite(k: Kontext, inhalte: dict) -> tuple[dict, dict]:
    """Schulen mit den Sportstätten des Bestands im Umkreis und den Ausnahmen aus
    daten/abgleich/schulen.csv (umkreis.py): schulen.geojson und zusammenfassung.json."""
    if GESPEICHERT not in inhalte:  # Ergebnis von vor dieser Aufteilung: so lassen
        print(
            f"Hinweis: Schulen ohne {GESPEICHERT} – einmal `sportstaettenatlas seite` dort "
            "ausführen, wo results/out/schulen.csv liegt, und das Ergebnis ins Git bringen."
        )
        return inhalte, DATEIEN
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
