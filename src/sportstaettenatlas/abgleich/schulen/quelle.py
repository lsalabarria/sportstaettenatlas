"""CSV-Export der Schuldatenbank lesen (Bildungsserver RLP).

Spalten: Schulart; Schulnummer; Name; Straße; PLZ; Ort; Telefon; URL. Die Kopfzeile ist UTF-8,
die Zeilen sind Windows-1252 – darum wird jede Zeile für sich dekodiert. Die Telefonnummer wird
nicht übernommen.
"""

from __future__ import annotations

import csv
import io
import unicodedata
from pathlib import Path

QUELLE = "Schuldatenbank, Bildungsserver Rheinland-Pfalz"
QUELLE_URL = "https://bildung.rlp.de/schulen/service"
# Kürzel der Schularten im Export → Name (Anzeige)
SCHULARTEN = {
    "GS": "Grundschule",
    "GRS+": "Grund- und Realschule plus",
    "GHS": "Grund- und Hauptschule",
    "HS": "Hauptschule",
    "RS": "Realschule",
    "RS+": "Realschule plus",
    "RS+FOS": "Realschule plus mit Fachoberschule",
    "IGS": "Integrierte Gesamtschule",
    "GY": "Gymnasium",
    "FOES": "Förderschule",
    "FWS": "Freie Waldorfschule",
    "BBS": "Berufsbildende Schule",
    "KOLL": "Kolleg",
    "KOLL/AGY": "Kolleg / Abendgymnasium",
    "STUDSEM": "Studienseminar",
}
FELDER = ("schulnummer", "name", "schulart", "strasse", "plz", "ort", "url")


def _zeile(b: bytes) -> str:
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        return b.decode("cp1252")


def _schluessel(k: str) -> str:
    k = unicodedata.normalize("NFKD", k.strip().lower().replace("ß", "ss"))
    return "".join(c for c in k if c.isalnum())


_SPALTEN = {
    "schulnummer": "schulnummer",
    "name": "name",
    "schulart": "schulart",
    "strasse": "strasse",
    "plz": "plz",
    "ort": "ort",
    "url": "url",
}


def lies_export(pfad: Path) -> list[dict]:
    """Schulen des Exports: [{schulnummer, name, schulart, strasse, plz, ort, url}], ohne
    Telefon; Zeilen ohne Schulnummer fallen weg."""
    roh = Path(pfad).read_bytes().removeprefix(b"\xef\xbb\xbf")
    text = "\n".join(_zeile(z) for z in roh.splitlines())
    leser = csv.DictReader(io.StringIO(text), delimiter=";")
    kopf = {k: _SPALTEN[n] for k in (leser.fieldnames or []) if (n := _schluessel(k)) in _SPALTEN}
    if "schulnummer" not in kopf.values():
        raise ValueError(f"{Path(pfad).name}: Spalte „Schulnummer“ nicht gefunden")
    out = []
    for z in leser:
        werte = {feld: (z.get(k) or "").strip() for k, feld in kopf.items()}
        if werte.get("schulnummer"):
            out.append({f: werte.get(f, "") for f in FELDER})
    return out
