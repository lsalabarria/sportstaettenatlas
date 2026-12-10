"""Welche Regelverstöße eine Übernahme von Vorschlägen neu erzeugt oder behebt.

Das Formular der Webseite prüft die Regeln des Modells, aber nicht alle Prüfungen über den
Bestand (bestand/pruefung.py: Verzeichnis der Organisationen, Größe eines Sportkomplexes,
Doppelungen zwischen Vorschlägen …). Darum hier: alles prüfen wie `pruefen`, die Vorschläge in
eine Kopie von daten/ übernehmen (mit demselben Code wie die echte Übernahme), noch einmal
prüfen und vergleichen – je Datei, Prüfung und Feld:

- neu:       gibt es nur nachher
- behoben:   gibt es nur vorher
- geändert:  dieselbe Stelle mit anderem Text (z. B. eine andere Entfernung)

Eine Meldung gehört zu der Antwort, die ihre Datei (Sportstätte, Anlage, Organisation,
Sportkomplex, Stützpunkt) geändert hat; sonst ist sie eine Folge an anderer Stelle (z. B.
Sportstätten, deren Betreiber gelöscht wurde) – nennt sie den Namen eines Objekts, das eine
Antwort geändert hat, steht diese als „vermutlich“ dabei. daten/ selbst bleibt unberührt.
"""

from __future__ import annotations

import shutil
import tempfile
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from ..bestand.pruefung import alle_meldungen, name_zu
from .vorschlaege import Antwort, Ergebnis, uebernimm


@dataclass
class Folge:
    art: str  # "neu" | "behoben" | "geaendert"
    datei: str  # relativ zu daten/
    name: str  # lesbarer Name der Datei (Sportstätte, Anlage, Organisation …)
    pruefung: str
    meldung: str
    vorher: str = ""  # bei "geaendert": die Meldung vorher
    antworten: list[str] = field(default_factory=list)  # zugeordnete Antworten
    vermutlich: list[str] = field(default_factory=list)  # Folge: Antworten, deren Objekt sie nennt


@dataclass
class Folgen:
    liste: list[Folge]
    ergebnis: Ergebnis  # der Übernahme in die Kopie (wie im Probelauf)

    def zahl(self, art: str) -> int:
        return sum(f.art == art for f in self.liste)

    def mit_neuen(self) -> set[str]:
        """Antworten, denen eine neue Meldung zugeordnet ist."""
        return {a for f in self.liste if f.art == "neu" for a in f.antworten}


def _relativ(datei: str, daten: Path) -> str:
    try:
        return Path(datei).relative_to(daten).as_posix()
    except ValueError:
        return datei


def _feld(meldung: str) -> str:
    """Feld am Anfang der Meldung („adresse.plz: …“) – Schlüssel für „geändert“."""
    kopf, doppelpunkt, _ = meldung.partition(":")
    return kopf if doppelpunkt and " " not in kopf.strip() else ""


def vergleiche(
    vorher: list[tuple[str, str, str]], nachher: list[tuple[str, str, str]]
) -> list[tuple[str, str, str, str, str]]:
    """→ (Art, Datei, Prüfung, Meldung, Meldung vorher). Gleiche Meldungen fallen heraus;
    bleiben an einer Stelle (Datei, Prüfung, Feld) vorher und nachher welche übrig, gelten sie
    paarweise als geändert."""
    stellen: dict[tuple[str, str, str], tuple[list[str], list[str]]] = defaultdict(lambda: ([], []))
    for i, liste in enumerate((vorher, nachher)):
        for d, p, m in liste:
            stellen[(d, p, _feld(m))][i].append(m)
    out = []
    for (d, p, _), (alt, neu) in sorted(stellen.items()):
        gleich = set(alt) & set(neu)
        alt = [m for m in alt if m not in gleich]
        neu = [m for m in neu if m not in gleich]
        for a, b in zip(alt, neu, strict=False):
            out.append(("geaendert", d, p, b, a))
        out += [("neu", d, p, m, "") for m in neu[len(alt) :]]
        out += [("behoben", d, p, m, "") for m in alt[len(neu) :]]
    return out


def _dateien(*wurzeln: Path) -> dict[str, list[Path]]:
    """ID → Dateien (Sportstätte über <id>_meta.json) in allen Wurzeln, mit einem Durchlauf."""
    out: dict[str, list[Path]] = defaultdict(list)
    for w in wurzeln:
        for p in w.rglob("*.json"):
            out[p.stem.removesuffix("_meta")].append(p)
    return out


def _namen(e: Ergebnis, daten: Path, kopie: Path, cache: dict) -> dict[str, set[str]]:
    """Antwort → Namen der Objekte, die sie geändert hat (vorher und nachher)."""
    dateien = _dateien(daten, kopie)
    out: dict[str, set[str]] = {}
    for a, ids in e.beruehrt.items():
        out[a] = {n for i in ids for p in dateien.get(i, []) if len(n := name_zu(p, cache)) > 3}
    return out


def regelfolgen(
    antworten: list[Antwort],
    daten: Path,
    kreis_von: Callable,
    gebiete: dict | None,
    alle: bool = False,
    melde: Callable[[str], None] = lambda _: None,
    nur: set[str] | None = None,
    ablehnen: set[str] | None = None,
) -> Folgen:
    """Vorschläge probeweise übernehmen und die Regelverstöße vorher und nachher vergleichen.
    `gebiete`: Verwaltungsgebiete (ohne entfallen Ort, Lage im Land, Eigentum, Kreis-Ordner).
    `melde` bekommt kurze Zeilen zum Stand (Standard: still); dabei laufen Balken über die
    Prüfungen, denn das Prüfen des ganzen Bestands dauert. `nur`/`ablehnen` wie in `uebernimm`."""
    daten = Path(daten).resolve()
    melde("Bestand vor der Übernahme prüfen …")
    vorher = [
        (_relativ(d, daten), p, m)
        for d, p, m in alle_meldungen(daten, gebiete, fortschritt=True, desc="Prüfen (vorher)")
    ]
    with tempfile.TemporaryDirectory(prefix="vorschlaege_") as tmp:
        kopie = Path(tmp) / "daten"
        melde("Vorschläge in eine Kopie übernehmen …")
        shutil.copytree(daten, kopie)
        e = uebernimm(antworten, kopie, kreis_von, alle=alle, nur=nur, ablehnen=ablehnen)
        melde("Bestand nach der Übernahme prüfen …")
        nachher = [
            (_relativ(d, kopie), p, m)
            for d, p, m in alle_meldungen(kopie, gebiete, fortschritt=True, desc="Prüfen (nachher)")
        ]
        cache: dict = {}
        namen = _namen(e, daten, kopie, cache)
        liste = []
        for art, d, p, m, alt in vergleiche(vorher, nachher):
            basis = daten if art == "behoben" else kopie  # die Datei gibt es dort sicher
            ids = {Path(d).stem, Path(d).parent.name}
            zu = [a for a, beruehrt in e.beruehrt.items() if ids & beruehrt]
            vermutlich = [] if zu else [a for a, ns in namen.items() if any(n in m for n in ns)]
            liste.append(Folge(art, d, name_zu(basis / d, cache), p, m, alt, zu, vermutlich))
        for a, ns in namen.items():  # Titel ohne Namen (z. B. Löschen nur mit ID): ergänzen
            if "„" not in e.titel.get(a, "„") and ns:
                e.titel[a] += f" „{min(ns)}“"
    return Folgen(liste, e)


def text(f: Folgen) -> list[str]:
    """Die Übersicht für die Konsole: je Antwort ihre Meldungen, dann Folgen an anderer
    Stelle, dann die Zahl der behobenen."""
    zahlen = f"{f.zahl('neu')} neu, {f.zahl('behoben')} behoben, {f.zahl('geaendert')} geändert"
    zeilen = [f"Regelverstöße durch die Übernahme: {zahlen}"]

    def zeile(x: Folge) -> list[str]:
        wo = f"{x.name} ({x.datei})" if x.name else x.datei
        kopf = {"neu": "NEU     ", "geaendert": "GEÄNDERT"}[x.art]
        out = [f"    {kopf} {x.pruefung}: {x.meldung}", f"             bei {wo}"]
        if x.vermutlich:
            out.append(f"             vermutlich durch Antwort {', '.join(x.vermutlich)}")
        if x.art == "geaendert":
            out.insert(1, f"             vorher: {x.vorher}")
        return out

    offen = [x for x in f.liste if x.art != "behoben"]
    for a, titel in f.ergebnis.titel.items():
        seine = [x for x in offen if a in x.antworten]
        if seine:
            zeilen.append(f"  Antwort {a} ({titel}):")
            for x in seine:
                zeilen += zeile(x)
    andere = [x for x in offen if not x.antworten]
    if andere:
        zeilen.append("  Folgen an Stellen, die kein Vorschlag direkt geändert hat:")
        for x in andere:
            zeilen += zeile(x)
    behoben = [x for x in f.liste if x.art == "behoben"]
    if behoben:
        beispiele = "; ".join(f"{x.pruefung} bei {x.name or x.datei}" for x in behoben[:3])
        zeilen.append(f"  behoben: {len(behoben)} (z. B. {beispiele})")
    return zeilen
