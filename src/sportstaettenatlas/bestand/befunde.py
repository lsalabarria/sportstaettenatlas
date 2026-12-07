"""Befunde zu Einträgen einer Datenquelle: daten/abgleich/<quelle>.csv (alkis.csv, schulen.csv).

Ein Befund hält fest, was an einem Eintrag der Quelle nicht stimmt oder wozu er gehört; welche
es je Quelle gibt, steht im Modell (BEFUNDE_JE_QUELLE). Er kommt über einen Vorschlag (Art
„quelle“, `vorschlaege`) oder von Hand dazu. Der Abgleich (abgleich/) liest die Datei und wendet
die Befunde an; er ändert sie nie.

Spalten (Semikolon, UTF-8, wie daten/entfernt.csv), je Quelle (SPALTEN):
- alkis:   datum; befund; lat; lon (Bezugspunkt des Eintrags in ALKIS – ALKIS-IDs ändern sich);
           sportstaette_id (nur bei „gehört zu Sportstätte“); vorschlag
- schulen: datum; schulnummer; befund; sportstaette_id (nur bei „nutzt Sportstätte“); lat; lon
           (nur bei „Lage korrigiert“: die richtige Lage); vorschlag
`vorschlag` ist die ID der Antwort in LimeSurvey, leer bei Befunden von Hand. Keine Freitexte –
die Datei ist öffentlich. Jede Zeile wird wie ein Vorschlag gegen das Modell geprüft.
"""

from __future__ import annotations

import csv
from pathlib import Path

from .. import modell

ABGLEICH = "abgleich"  # Ordner in daten/
SPALTEN = {
    "alkis": ("datum", "befund", "lat", "lon", "sportstaette_id", "vorschlag"),
    "schulen": ("datum", "schulnummer", "befund", "sportstaette_id", "lat", "lon", "vorschlag"),
}
EINTRAG = {"schulen": "schulnummer"}  # Spalte mit der ID des Eintrags (Vorschlag.eintrag)


def befunde_pfad(daten: Path, quelle: str) -> Path:
    return Path(daten) / ABGLEICH / f"{quelle}.csv"


def als_vorschlag(quelle: str, z: dict) -> dict:
    """Zeile der Datei → Vorschlag der Art „quelle“ (für die Prüfung gegen das Modell)."""
    v: dict = {"version": 1, "art": "quelle", "quelle": quelle, "befund": z.get("befund")}
    if z.get("sportstaette_id"):
        v["sportstaette_id"] = z["sportstaette_id"]
    if z.get("lat") not in (None, "") and z.get("lon") not in (None, ""):
        v["bezugspunkt"] = {"lat": z["lat"], "lon": z["lon"]}
    if (k := EINTRAG.get(quelle)) and z.get(k):
        v["eintrag"] = z[k]
    return v


def lies_befunde(daten: Path, quelle: str) -> list[dict]:
    """Befunde einer Quelle in der Reihenfolge der Datei (spätere gelten bei Widerspruch);
    leer ohne Datei. Ein Fehler in einer Zeile bricht ab (ValueError mit Zeilennummer).
    lat/lon sind Zahlen bzw. None."""
    pfad = befunde_pfad(daten, quelle)
    if not pfad.exists():
        return []
    spalten = SPALTEN[quelle]
    out = []
    with pfad.open(encoding="utf-8-sig", newline="") as f:
        for nr, roh in enumerate(csv.DictReader(f, delimiter=";"), start=2):
            z: dict = {k: (roh.get(k) or "").strip() for k in spalten}
            try:
                for k in ("lat", "lon"):
                    z[k] = float(z[k]) if z[k] else None
                if fehler := modell.pruefe(modell.Vorschlag, als_vorschlag(quelle, z)):
                    raise ValueError("; ".join(fehler))
            except ValueError as exc:
                raise ValueError(f"{pfad}, Zeile {nr}: {exc}") from None
            out.append(z)
    return out


def ergaenze_befunde(daten: Path, quelle: str, zeilen: list[dict]) -> None:
    """Befunde anhängen (die Datei mit Kopfzeile anlegen, wenn sie fehlt)."""
    if not zeilen:
        return
    pfad = befunde_pfad(daten, quelle)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    neu = not pfad.exists() or not pfad.read_text("utf-8").strip()
    spalten = SPALTEN[quelle]
    with pfad.open("a", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";", lineterminator="\n")
        if neu:
            w.writerow(spalten)
        for z in zeilen:
            w.writerow(["" if z.get(k) is None else z.get(k) for k in spalten])
