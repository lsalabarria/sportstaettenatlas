"""Befunde zu Einträgen einer Datenquelle: daten/abgleich/<quelle>.csv (z. B. alkis.csv).

Ein Befund hält fest, was an einem Eintrag der Quelle nicht stimmt („keine Sportstätte“ – auch
ein falscher Typ –, „gibt es nicht mehr“) oder zu welcher Sportstätte des Atlas er gehört. Er
kommt über einen Vorschlag (Art „quelle“, `vorschlaege`) oder von Hand dazu. Der Abgleich
(abgleich/) liest die Datei und wendet die Befunde an; er ändert sie nie.

Spalten (Semikolon, UTF-8, wie daten/entfernt.csv): datum; befund; lat; lon (Bezugspunkt des
Eintrags in der Quelle); sportstaette_id (nur bei „gehört zu Sportstätte“); vorschlag (ID der
Antwort in LimeSurvey, leer bei Befunden von Hand). Keine Freitexte – die Datei ist öffentlich.
"""

from __future__ import annotations

import csv
from pathlib import Path

from .. import modell

ABGLEICH = "abgleich"  # Ordner in daten/
SPALTEN = ("datum", "befund", "lat", "lon", "sportstaette_id", "vorschlag")


def befunde_pfad(daten: Path, quelle: str) -> Path:
    return Path(daten) / ABGLEICH / f"{quelle}.csv"


def lies_befunde(daten: Path, quelle: str) -> list[dict]:
    """Befunde einer Quelle in der Reihenfolge der Datei (spätere gelten bei Widerspruch);
    leer ohne Datei. Ein Fehler in einer Zeile bricht ab (ValueError mit Zeilennummer)."""
    pfad = befunde_pfad(daten, quelle)
    if not pfad.exists():
        return []
    out = []
    with pfad.open(encoding="utf-8-sig", newline="") as f:
        for nr, z in enumerate(csv.DictReader(f, delimiter=";"), start=2):
            try:
                if z.get("befund") not in modell.BEFUNDE:
                    raise ValueError(f"befund „{z.get('befund')}“ unbekannt")
                zeile = {k: (z.get(k) or "").strip() for k in SPALTEN}
                zeile["lat"], zeile["lon"] = float(zeile["lat"]), float(zeile["lon"])
                if (zeile["befund"] == modell.BEFUNDE[2]) != bool(zeile["sportstaette_id"]):
                    raise ValueError(f"sportstaette_id genau beim Befund „{modell.BEFUNDE[2]}“")
            except ValueError as exc:
                raise ValueError(f"{pfad}, Zeile {nr}: {exc}") from None
            out.append(zeile)
    return out


def ergaenze_befunde(daten: Path, quelle: str, zeilen: list[dict]) -> None:
    """Befunde anhängen (die Datei mit Kopfzeile anlegen, wenn sie fehlt)."""
    if not zeilen:
        return
    pfad = befunde_pfad(daten, quelle)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    neu = not pfad.exists() or not pfad.read_text("utf-8").strip()
    with pfad.open("a", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";", lineterminator="\n")
        if neu:
            w.writerow(SPALTEN)
        for z in zeilen:
            w.writerow([z.get(k, "") for k in SPALTEN])
