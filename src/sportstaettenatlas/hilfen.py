"""Kleine Hilfen für alle Teile: Ordner, User-Agent, Datum als Text. Importiert nichts aus
dem Paket."""

from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

# Arbeitsordner, nicht im Git: raw/ (Downloads), cache/, out/ (Zwischenergebnisse des
# Datenabgleichs: ALKIS, Schulen).
# Nicht zu verwechseln mit daten/, dem gepflegten Datenbestand.
ERGEBNISSE = Path("results")

# Ordner im Repository (Befehle laufen im Wurzelordner)
DATEN = Path("daten")  # der gepflegte Datenbestand, im Git
DOCS = Path("docs")  # erzeugt, nicht im Git (baut die GitHub Action)
# von Hand gepflegte Dateien (Impressum …) und die gespeicherten Ergebnisse des Datenabgleichs
# und der Analysen (webseite/abgleich/, webseite/analysen/), im Git
WEBSEITE = Path("webseite")


# --- Bundesland -------------------------------------------------------------------------


@dataclass(frozen=True)
class Land:
    """Alles, was am Bundesland hängt. Die Befehle arbeiten für ein Land (`--land`, Vorgabe
    SPORTSTAETTENATLAS_LAND oder "rp"); Code liest es über land(), nie als festen Wert."""

    kuerzel: str  # "rp": --land, Cache-Dateien
    name: str  # "Rheinland-Pfalz": Meldungen, Titel, Webseite
    schluessel: str  # "07": Anfang von ARS und Gemeindeschlüssel
    iso: str  # "DE-RP": ISO 3166-2 (OpenStreetMap)
    plz: tuple[str, ...]  # so beginnen die Postleitzahlen (mit den Rändern zu den Nachbarn)
    ausschnitt: tuple[int, int, int, int]  # Rechteck (EPSG:25832), etwas größer als das Land
    alkis: bool = False  # gibt es den ALKIS-Abgleich (abgleich/alkis) für das Land?

    @property
    def ordner(self) -> str:
        """Ordner unter daten/ und daten/organisationen/ ("RP")."""
        return self.kuerzel.upper()

    @property
    def titel(self) -> str:
        return f"Sportstättenatlas {self.name}"


# Postleitzahlen in Rheinland-Pfalz beginnen so (mit den Rändern zu NRW, Hessen, Saarland, Baden)
_PLZ_RP = ("515", "534", "535", "536", "54", "55", "56", "575", "576", "655", "656", "664", "665",
           "668", "669", "67", "767", "768")  # fmt: skip

LAENDER = {
    "rp": Land(
        kuerzel="rp",
        name="Rheinland-Pfalz",
        schluessel="07",
        iso="DE-RP",
        plz=_PLZ_RP,
        ausschnitt=(285_000, 5_420_000, 470_000, 5_650_000),
        alkis=True,
    ),
}
# ein unbekanntes Kürzel in der Umgebung weist erst die Kommandozeile ab (--land)
_land = LAENDER.get(os.environ.get("SPORTSTAETTENATLAS_LAND", ""), LAENDER["rp"])


def land() -> Land:
    """Das Land, für das die Befehle gerade arbeiten."""
    return _land


def setze_land(kuerzel: str) -> Land:
    """Land wählen (Kommandozeile: --land); unbekannte Kürzel sind ein Fehler."""
    global _land
    if kuerzel not in LAENDER:
        raise ValueError(f"Unbekanntes Land: {kuerzel} (bekannt: {', '.join(sorted(LAENDER))})")
    _land = LAENDER[kuerzel]
    return _land


# Kontakt im User-Agent für Abfragen bei BKG und LVermGeo (freiwillig):
#   export SPORTSTAETTENATLAS_KONTAKT="name@example.org"
# Nur druckbare ASCII-Zeichen (HTTP-Header); ein Platzhalter wie „…“ zählt nicht als Kontakt.
_ROH = os.environ.get("SPORTSTAETTENATLAS_KONTAKT", "")
KONTAKT = "".join(c for c in _ROH if 32 <= ord(c) < 127).strip()
KONTAKT = KONTAKT if any(c.isalnum() for c in KONTAKT) else ""
USER_AGENT = "sportstaettenatlas/0.1 (Sportstaettenatlas" + (f"; {KONTAKT})" if KONTAKT else ")")


def datum_text(s):
    """Datum/Zeitstempel → "JJJJ-MM-TT" als Text.

    Gemischte Spalten (Datum und leer) kann pyogrio nicht als GeoPackage schreiben.
    """
    import pandas as pd

    werte = pd.to_datetime(s, errors="coerce", utc=True)
    text = werte.dt.strftime("%Y-%m-%d")
    # Werte, die kein Datum sind, unverändert als Text behalten
    roh = s.where(werte.isna()).map(lambda v: None if pd.isna(v) else str(v))
    erg = text.where(werte.notna(), roh).astype("object")
    return pd.Series([None if pd.isna(v) else v for v in erg], index=s.index, dtype="object")


# --- Ergebnisse für die Webseite ----------------------------------------------------------


def _nichts_vorher(datei: str) -> dict | None:
    return None


@dataclass
class Kontext:
    """Was `seite` jedem Ergebnis des Datenabgleichs und der Analysen mitgibt: den Bestand, die
    Gemeinde zu einer Lage (lon, lat → ARS oder None), das Land und das vorige gespeicherte
    Ergebnis (Dateiname → Inhalt aus webseite/<bereich>/<name>/ oder None)."""

    bestand: list
    ars_von: Callable[[float, float], str | None]
    land: str
    vorher: Callable[[str], dict | None] = _nichts_vorher


# Jedes Ergebnis (abgleich/<quelle>/cli.py, analysen/<name>.py) hat
# - BEREICH ("abgleich" oder "analysen") und NAME (Ordner unter webseite/<bereich>/),
# - fuer_webseite(kontext) → (Titel, {Datei: Inhalt}, {Datei: Beschreibung}, Quellenvermerk)
#   oder None: was gespeichert wird (webseite/<bereich>/<name>/, im Git) – nur, wo die Daten
#   der Quelle vorliegen (results/, nicht im Git; in CI also meist None),
# - optional auf_seite(kontext, {Datei: Inhalt}) → ({Datei: Inhalt}, {Datei: Beschreibung}):
#   aus dem gespeicherten Ergebnis, was nach docs/ kommt. Was vom Bestand und den Befunden
#   (daten/abgleich/) abhängt, gehört hierher – es wird bei jedem `seite` neu gerechnet, auch in CI.
