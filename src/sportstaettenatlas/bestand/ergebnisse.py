"""Gespeicherte Ergebnisse von Datenabgleich und Analysen in webseite/<bereich>/<name>/ (im Git).

Was aus einer externen Quelle kommt (ALKIS, Schuldatenbank, Einwohner des BKG), speichert der
Befehl, der die Quelle holt (`alkis`, `schulen`, `einwohner`), mit `speichere_ergebnis`; `seite`
liest es mit `lade_ergebnisse` und rechnet daraus mit dem aktuellen Bestand, was auf die Seite
kommt (hilfen.Kontext). Kontaktdaten werden nie gespeichert (`oeffentlich`).
"""

from __future__ import annotations

import json
import shutil
from collections import Counter
from pathlib import Path

from ..hilfen import WEBSEITE
from .ablage import EMAIL, KONTAKT

KOPF = "ergebnis.json"  # Titel, Beschreibungen und Quellenvermerk eines gespeicherten Ergebnisses


def oeffentlich(fc: dict) -> tuple[dict, Counter]:
    """Kontaktdaten und Werte mit E-Mail-Adresse entfernen. Liefert (GeoJSON, entfernt)."""
    entfernt: Counter = Counter()
    for f in fc.get("features", []):
        p = f.get("properties") or {}
        neu = {}
        for k, v in p.items():
            if KONTAKT.search(k):
                if v not in (None, ""):
                    entfernt[k] += 1
                continue
            if isinstance(v, str) and EMAIL.search(v):
                entfernt[f"E-Mail-Adresse in „{k}“"] += 1
                continue
            neu[k] = v
        f["properties"] = neu
    return fc, entfernt


def speichere_ergebnis(
    bereich: str,
    name: str,
    titel: str,
    inhalte: dict,
    texte: dict,
    quellenvermerk: str = "",
    ordner: Path = WEBSEITE,
) -> Path:
    """Ergebnis eines Abgleichs oder einer Analyse nach webseite/<bereich>/<name>/ (im Git).

    Dazu `ergebnis.json` mit Titel, Beschreibungen und Quellenvermerk. Kontaktdaten werden
    vorher entfernt (`oeffentlich`), der Ordner vorher geleert.
    """
    ziel = ordner / bereich / name
    if ziel.exists():
        shutil.rmtree(ziel)
    ziel.mkdir(parents=True)
    for datei, obj in inhalte.items():
        _schreibe(ziel / datei, oeffentlich(obj)[0] if "features" in obj else obj)
    kopf = {"titel": titel, "dateien": texte, "quellenvermerk": quellenvermerk}
    (ziel / KOPF).write_text(json.dumps(kopf, ensure_ascii=False, indent=2) + "\n", "utf-8")
    return ziel


def lade_ergebnisse(
    bereich: str, ordner: Path = WEBSEITE
) -> tuple[dict[str, tuple[str, dict, dict]], list[str]]:
    """Gespeicherte Ergebnisse eines Bereichs (speichere_ergebnis): ({Name: (Titel, Inhalte,
    Texte)}, Vermerke)."""
    ergebnisse, vermerke = {}, []
    for unter in sorted(p for p in (ordner / bereich).glob("*") if p.is_dir()):
        kopf_datei = unter / KOPF
        if not kopf_datei.exists():
            continue
        kopf = json.loads(kopf_datei.read_text("utf-8"))
        inhalte = {
            p.name: json.loads(p.read_text("utf-8"))
            for p in sorted(unter.glob("*.*json"))
            if p.name != KOPF
        }
        ergebnisse[unter.name] = (kopf["titel"], inhalte, kopf.get("dateien", {}))
        if kopf.get("quellenvermerk"):
            vermerke.append(kopf["quellenvermerk"])
    return ergebnisse, vermerke


def lade_datei(bereich: str, name: str, datei: str, ordner: Path = WEBSEITE):
    """Eine Datei eines gespeicherten Ergebnisses (JSON) oder None."""
    pfad = ordner / bereich / name / datei
    return json.loads(pfad.read_text("utf-8")) if pfad.exists() else None


def _schreibe(pfad: Path, obj) -> None:
    pfad.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
