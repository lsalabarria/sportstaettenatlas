"""Datenbestand in daten/: Kreis / Sportstätte / Sportanlagen (Aufbau: daten/README.md).

    daten/RP/07111-koblenz/<id>/<id>_meta.json     die Sportstätte
    daten/RP/07111-koblenz/<id>/<anlage-id>.json   je Sportanlage eine Datei
    daten/RP/07111-koblenz/sportkomplexe/<id>.json je Sportkomplex eine Datei (nur wo es welche gibt)
    daten/organisationen/RP/<art>/<id>.json        je Organisation eine Datei, Ordner = Art

Felder, ihre Reihenfolge in den Dateien und die Regeln kommen aus modell/. Werte mit einer
E-Mail-Adresse entfallen beim Schreiben (`bereinigen`).
"""

from __future__ import annotations

import datetime as dt
import json
import re
import shutil
import uuid
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from pydantic import BaseModel

from ..hilfen import land as aktuelles_land
from ..hilfen import leer as _leer
from ..modell import (
    EMAIL_MUSTER,
    GESCHLOSSEN,
    KONTAKT_NAME,
    UUID_MUSTER,
    Organisation,
    Sportanlage,
    Sportkomplex,
    Sportstaette,
    Stuetzpunkt,
    ordne,
    pruefe,
    werte,
)
from .befunde import ABGLEICH

EMAIL = re.compile(EMAIL_MUSTER)  # Werte mit E-Mail-Adresse
KONTAKT = re.compile(KONTAKT_NAME, re.IGNORECASE)  # Felder bzw. Spalten mit Kontaktdaten
OHNE_KREIS = "ohne-kreis"
# Sportstätten außerhalb des Landes (hilfen.land): daten/outside/<Land>/<id>/,
# nicht auf der Webseite, nicht eingeordnet
OUTSIDE = "outside"
# Stillgelegte und abgerissene Sportstätten: daten/stillgelegt/<LAND>/<Kreis>/<id>/ – gleicher
# Aufbau wie der Bestand, aber nicht im Bestand (nicht auf der Webseite, nicht in den Prüfungen
# und Analysen); die Geschichte bleibt mit derselben ID im Git
STILLGELEGT = "stillgelegt"
STILLGELEGT_STATUS = GESCHLOSSEN[0]  # Betriebsstatus, der dorthin gehört
KreisVon = Callable[[float | None, float | None], str]  # (lon, lat) → Name des Kreis-Ordners
# daten/datenstand.txt: Tag des letzten Datenupdates (JJJJ-MM-TT), oben rechts auf der Webseite;
# setzt `vorschlaege --schreiben`, wenn es Vorschläge übernimmt oder ablehnt
DATENSTAND = "datenstand.txt"


def lies_datenstand(daten: Path) -> str | None:
    """Tag des letzten Datenupdates aus daten/datenstand.txt (JJJJ-MM-TT); None, wenn die Datei
    fehlt oder kein Datum enthält."""
    pfad = Path(daten) / DATENSTAND
    if not pfad.exists():
        return None
    text = pfad.read_text("utf-8").strip()
    try:
        return dt.date.fromisoformat(text).isoformat()
    except ValueError:
        return None


def heute_datum() -> str:
    """Heutiges Datum (JJJJ-MM-TT) in deutscher Zeit."""
    return dt.datetime.now(ZoneInfo("Europe/Berlin")).date().isoformat()


def setze_datenstand(daten: Path, tag: str | None = None) -> str:
    """daten/datenstand.txt auf `tag` (JJJJ-MM-TT) setzen, ohne `tag` auf heute."""
    tag = dt.date.fromisoformat(tag).isoformat() if tag else heute_datum()
    (Path(daten) / DATENSTAND).write_text(tag + "\n", encoding="utf-8")
    return tag


_UUID = re.compile(UUID_MUSTER)


def ist_uuid(i) -> bool:
    """Taugt `i` als ID eines neuen Eintrags? Sie wird zum Datei- bzw. Ordnernamen."""
    return bool(_UUID.fullmatch(str(i or "")))


# feste Basis, damit dieselbe Anlage bei jedem Einlesen dieselbe ID bekommt
_ANLAGEN_NAMENSRAUM = uuid.UUID("5c1e0b8e-6d0a-4c57-9a43-2f1d6b0c7a11")


def adresse_text(a: dict) -> str:
    strasse = " ".join(x for x in (a.get("strasse"), a.get("hausnummer")) if x)
    ort = " ".join(x for x in (a.get("plz"), a.get("ort")) if x)
    return ", ".join(x for x in (strasse, ort) if x)


# --- Kreis-Ordner -----------------------------------------------------------------------


def kreis_ordner(gebiete: dict) -> KreisVon:
    """Aus den Verwaltungsgebieten (gebiete.lade): (lon, lat) → "07111-koblenz".

    Gleichnamige Kreise (Stadt und Landkreis Kaiserslautern) unterscheidet der Schlüssel;
    die kreisfreie Stadt bekommt zusätzlich "-stadt".
    """
    from .gebiete import Zuordnung

    kreise = [f["properties"] for f in gebiete["kreis"]["features"]]
    namen = Counter(k["name"] for k in kreise)
    ordner = {}
    for k in kreise:
        stadt = namen[k["name"]] > 1 and k.get("bez") == "Kreisfreie Stadt"
        ordner[str(k["ars"])[:5]] = f"{str(k['ars'])[:5]}-{werte.slug(k['name'])}" + (
            "-stadt" if stadt else ""
        )
    zuordnung = Zuordnung(gebiete["gemeinde"])

    def kreis_von(lon: float | None, lat: float | None) -> str:
        ars = zuordnung.ars(lon, lat)
        return ordner.get(ars[:5], OHNE_KREIS) if ars else OHNE_KREIS

    return kreis_von


def _kreis(d: dict, kreis_von: KreisVon) -> str:
    lage: dict[str, Any] = d.get("lage") or {}
    return kreis_von(lage.get("lon"), lage.get("lat"))


# --- Schreiben --------------------------------------------------------------------------


def bereinigen(wert, entfernt: Counter, pfad: str = ""):
    """Leere Angaben weglassen; Werte mit E-Mail-Adresse entfernen (und zählen)."""
    if isinstance(wert, dict):
        out = {}
        for k, v in wert.items():
            v = bereinigen(v, entfernt, f"{pfad}.{k}" if pfad else k)
            if not _leer(v):
                out[k] = v
        return out
    if isinstance(wert, list):
        liste = (bereinigen(v, entfernt, pfad) for v in wert)
        return [v for v in liste if not _leer(v)]
    if isinstance(wert, str):
        if EMAIL.search(wert):
            entfernt[re.sub(r"\.\d+$", "", pfad)] += 1
            return None
        return wert.strip()
    return wert


def als_json(d: dict) -> str:
    return json.dumps(d, ensure_ascii=False, indent=2) + "\n"


def anlage_id(staette: str, typ: str, nr: int) -> str:
    """ID einer Sportanlage: aus Sportstätte, Typ und laufender Nummer je Typ (1, 2 …)."""
    return str(uuid.uuid5(_ANLAGEN_NAMENSRAUM, f"{staette}/{typ}/{nr}"))


def aufteilen(d: dict) -> dict[str, str]:
    """Sportstätte mit Liste "anlagen" → {Dateiname: Inhalt} für ihren Ordner."""
    sid = d["id"]
    meta = {k: v for k, v in d.items() if k not in ("anlagen", "_ordner")}
    dateien = {f"{sid}_meta.json": als_json(ordne(meta, Sportstaette))}
    nr: Counter = Counter()
    for a in d.get("anlagen") or []:
        nr[a["typ"]] += 1
        aid = a.get("id") or anlage_id(sid, a["typ"], nr[a["typ"]])
        dateien[f"{aid}.json"] = als_json(ordne({**a, "id": aid}, Sportanlage))
    return dateien


@dataclass
class Ergebnis:
    neu: int = 0
    aktualisiert: int = 0
    unveraendert: int = 0
    behalten: int = 0  # vorhanden, im Modus "neu" nicht angefasst
    ohne_lage: int = 0
    ohne_sportstaette: int = 0  # Sportanlagen zu einer Sportstätte, die es nicht gibt
    unbekannt: int = 0  # Zeilen mit einer ID, die es nicht gibt (und ohne Lage für eine neue)
    doppelt: int = 0
    falsche_id: int = 0  # neue Einträge, deren ID keine UUID ist (nicht angelegt)
    woanders: list[str] = field(default_factory=list)  # Ordner: ID gibt es schon (stillgelegt …)
    nicht_mehr_in_quelle: int = 0
    anlagen_neu: int = 0
    anlagen_geaendert: int = 0
    eintraege_neu: int = 0  # Einträge einer Liste (Sanierungen …), die dazukamen
    ohne_sportanlage: int = 0  # Einträge zu einer Sportanlage, die es nicht (eindeutig) gibt
    zugeordnet: int = 0  # Sportstätten, die einem Sportkomplex zugeordnet wurden
    entfernt: Counter = field(default_factory=Counter)
    regelverstoesse: Counter = field(default_factory=Counter)  # Feld → Anzahl (modell/)


MODI = ("neu", "ergaenzen", "aktualisieren")
NUR_ANLAGEN = "_nur_anlagen"  # Datensatz trägt nur Sportanlagen zu einer vorhandenen Sportstätte
# Datensatz trägt nur Einträge einer Liste (Wert: ihr Feld, z. B. "sanierungen") zu einer
# vorhandenen Sportstätte, unter LISTE_ANLAGEN zu ihren Sportanlagen (ID oder Kurz-ID → Einträge)
NUR_LISTE = "_nur_liste"
LISTE_ANLAGEN = "_liste_anlagen"


def _laender(daten: Path) -> list[Path]:
    """Ordner der Länder in daten/ (RP …), ohne die Verzeichnisse der Organisationen, der
    Stützpunkte, der Befunde zu Datenquellen (abgleich/) und der stillgelegten Sportstätten."""
    return [
        p
        for p in sorted(Path(daten).glob("*"))
        if p.is_dir() and p.name not in (ORGANISATIONEN, STUETZPUNKTE, ABGLEICH, STILLGELEGT)
    ]


STUETZPUNKTE = "stuetzpunkte"  # daten/stuetzpunkte/<id>.json


SPORTKOMPLEXE = "sportkomplexe"  # Ordner der Sportkomplexe in einem Kreis-Ordner


def _staetten_dirs(land_ordner: Path) -> list[Path]:
    """Ordner der Sportstätten eines Landes (<Kreis>/<id>/), ohne die der Sportkomplexe."""
    return [p for p in sorted(land_ordner.glob("*/*")) if p.is_dir() and p.name != SPORTKOMPLEXE]


def _staetten_ordner(land_ordner: Path) -> dict[str, Path]:
    return {p.name: p for p in _staetten_dirs(land_ordner)}


def _lies_ordner(st_ordner: Path) -> dict:
    """Sportstätte aus ihrem Ordner, mit Liste "anlagen"."""
    meta_pfad = st_ordner / f"{st_ordner.name}_meta.json"
    d = _lies_json(meta_pfad) if meta_pfad.exists() else {"id": st_ordner.name}
    d["anlagen"] = [_lies_json(p) for p in sorted(st_ordner.glob("*.json")) if p != meta_pfad]
    return d


def _uebernimm(alt: dict, neu: dict, modus: str) -> dict:
    """Felder aus `neu` in `alt`: "aktualisieren" überschreibt, "ergaenzen" füllt nur leere.
    Leere Werte in `neu` heißen „keine Angabe“ und ändern nichts. Die Adresse wird feldweise
    zusammengeführt."""
    out = dict(alt)
    for k, v in neu.items():
        if _leer(v) or k in ("anlagen", NUR_ANLAGEN):
            continue
        if k == "adresse" and isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _uebernimm(out[k], v, modus)
        elif modus == "aktualisieren" or _leer(out.get(k)):
            out[k] = v
    return out


def _anlagen_zusammen(sid: str, alt: list[dict], neu: list[dict], modus: str, e: Ergebnis):
    """Sportanlagen der Quelle den vorhandenen zuordnen: über die ID (auch die Kurz-ID, den
    Anfang der UUID); ohne ID ist die n-te Anlage eines Typs in der Quelle die mit der ID
    anlage_id(Sportstätte, Typ, n) – so finden sich die Anlagen eines erneut eingelesenen
    Exports wieder. Vorhandene, die in der Quelle fehlen, bleiben."""
    nach_id = {a["id"]: a for a in alt}
    out = {a["id"]: a for a in alt}
    nr: Counter = Counter()
    for a in neu:
        nr[a.get("typ")] += 1
        roh = str(a.get("id") or "")
        treffer = [
            i for i in nach_id if roh and (i == roh or (len(roh) >= 8 and i.startswith(roh)))
        ]
        if len(treffer) == 1:
            aid = treffer[0]
        elif ist_uuid(roh):  # vollständige, neue UUID
            aid = roh
        else:
            aid = anlage_id(sid, a.get("typ", ""), nr[a.get("typ")])
        a = {**a, "id": aid}
        if aid not in out:
            out[aid] = a
            e.anlagen_neu += 1
        elif modus != "neu":
            vorher = out[aid]
            out[aid] = _uebernimm(vorher, a, modus)
            e.anlagen_geaendert += out[aid] != vorher
    return list(out.values())


def _ohne_leere(d: dict) -> dict:
    return {k: v for k, v in d.items() if not _leer(v)}


def _liste_zusammen(alt: list[dict], neu: list[dict], modus: str) -> tuple[list[dict], int]:
    """Einträge einer Liste zusammenführen: "aktualisieren" ersetzt die Liste durch die der
    Quelle, sonst kommen Einträge dazu, die es (mit denselben Angaben) noch nicht gibt.
    → (Liste, Zahl der neuen Einträge)"""
    bekannt = [_ohne_leere(x) for x in alt]
    if modus == "aktualisieren":
        out = list(neu)
    else:
        out = list(alt)
        for x in neu:
            if _ohne_leere(x) not in [_ohne_leere(y) for y in out]:
                out.append(x)
    return out, sum(_ohne_leere(x) not in bekannt for x in out)


def _listen_uebernehmen(alt: dict, d: dict, modus: str, e: Ergebnis) -> dict:
    """Einträge einer Liste (Datensatz mit NUR_LISTE) in eine vorhandene Sportstätte und ihre
    Sportanlagen (über die ID, auch die Kurz-ID) übernehmen."""
    feld = d[NUR_LISTE]
    out = dict(alt)
    if d.get(feld):
        out[feld], n = _liste_zusammen(alt.get(feld) or [], d[feld], modus)
        e.eintraege_neu += n
    anlagen = [dict(a) for a in alt.get("anlagen") or []]
    for roh, eintraege in (d.get(LISTE_ANLAGEN) or {}).items():
        treffer = [
            a for a in anlagen if a["id"] == roh or (len(roh) >= 8 and a["id"].startswith(roh))
        ]
        if len(treffer) != 1:
            e.ohne_sportanlage += len(eintraege)
            continue
        a = treffer[0]
        a[feld], n = _liste_zusammen(a.get(feld) or [], eintraege, modus)
        e.eintraege_neu += n
    out["anlagen"] = anlagen
    return out


def schreibe_bestand(
    datensaetze, ziel: Path, land: str, kreis_von: KreisVon, modus: str = "neu"
) -> Ergebnis:
    """Sportstätten (mit Liste "anlagen") als daten/<LAND>/<Kreis>/<id>/ ablegen.

    modus="neu":           nur fehlende Sportstätten anlegen, vorhandene nie verändern
                           (sie können inzwischen von Hand gepflegt sein)
    modus="ergaenzen":     zusätzlich bei vorhandenen leere Felder füllen und fehlende
                           Sportanlagen anlegen; vorhandene Werte bleiben
    modus="aktualisieren": zusätzlich vorhandene Werte mit denen der Quelle überschreiben;
                           Felder, die die Quelle nicht hat oder leer lässt, bleiben
    Datensätze mit NUR_ANLAGEN (aus einer Tabelle von Sportanlagen) ergänzen die Anlagen
    einer vorhandenen Sportstätte; im Modus "neu" kommen nur neue Anlagen dazu. Datensätze
    mit NUR_LISTE (Sanierungen, Förderungen …) ergänzen diese Liste der Sportstätte bzw. ihrer
    Anlagen; "aktualisieren" ersetzt sie durch die der Quelle (_liste_zusammen).
    Neue Sportstätten brauchen eine UUID als ID, die es in daten/ noch nirgends gibt (auch nicht
    stillgelegt oder unter outside/); sonst übersprungen (falsche_id, woanders).
    Gelöscht wird nie etwas: Sportstätten und Anlagen, die in der Quelle fehlen, bleiben.
    """
    if modus not in MODI:
        raise ValueError(f"Unbekannter Modus: {modus} (erlaubt: {', '.join(MODI)})")
    ordner = ziel / (land if land == OUTSIDE else land.upper())
    ordner.mkdir(parents=True, exist_ok=True)
    vorhanden = _staetten_ordner(ordner)
    woanders = stillgelegte_ordner(ziel)
    for o in _laender(ziel):
        if o != ordner:
            woanders |= _staetten_ordner(o)
    e = Ergebnis()
    gesehen: set[str] = set()
    ganze = False  # stehen ganze Sportstätten in der Quelle (nicht nur Anlagen)?
    for roh in datensaetze:
        d = bereinigen(roh, e.entfernt)
        nur_liste = bool(roh.get(NUR_LISTE))
        nur_anlagen = bool(roh.get(NUR_ANLAGEN)) or nur_liste  # nur ein Teil einer Sportstätte
        ganze |= not nur_anlagen
        kurz = str(d.get("id") or "")
        if kurz and kurz not in vorhanden and 8 <= len(kurz) < 32:  # Kurz-ID von der Webseite
            treffer = [i for i in vorhanden if i.startswith(kurz)]
            if len(treffer) == 1:
                d["id"] = treffer[0]
        st_ordner = vorhanden.get(d.get("id", ""))
        if nur_anlagen and st_ordner is None:
            e.ohne_sportstaette += len(d.get("anlagen") or [])
            if nur_liste:
                e.ohne_sportstaette += len(d.get(d[NUR_LISTE]) or []) + sum(
                    map(len, (d.get(LISTE_ANLAGEN) or {}).values())
                )
            continue
        if not nur_anlagen and st_ordner is None and not d.get("lage"):
            if d.get("id") and not (roh.get("name") and roh.get("kategorie")):
                e.unbekannt += 1  # eine Änderung (nur ID und Felder) für eine unbekannte ID
            else:
                e.ohne_lage += 1
            continue
        if not nur_anlagen and not d.get("id"):
            e.ohne_lage += 1
            continue
        if d["id"] in gesehen and not nur_anlagen:
            e.doppelt += 1
            continue
        if st_ordner is None and not ist_uuid(d["id"]):
            e.falsche_id += 1
            continue
        if st_ordner is None and d["id"] in woanders:
            e.woanders.append(str(woanders[d["id"]]))
            continue
        gesehen.add(d["id"])
        neu = st_ordner is None
        if st_ordner is None:
            st_ordner = ordner / _kreis(d, kreis_von) / d["id"]
            st_ordner.mkdir(parents=True)
            e.neu += 1
            ergebnis = {k: v for k, v in d.items() if k != NUR_ANLAGEN}
        elif modus == "neu" and not nur_anlagen:
            e.behalten += 1
            continue
        else:
            alt = _lies_ordner(st_ordner)
            if nur_liste:
                ergebnis = _listen_uebernehmen(alt, d, modus, e)
            else:
                ergebnis = alt if nur_anlagen else _uebernimm(alt, d, modus)
                ergebnis["anlagen"] = _anlagen_zusammen(
                    d["id"], alt["anlagen"], d.get("anlagen") or [], modus, e
                )
        for meldung in pruefe(Sportstaette, {k: v for k, v in ergebnis.items() if k != "anlagen"}):
            e.regelverstoesse[meldung.split(":")[0]] += 1
        geaendert = False
        for name, text in aufteilen(ergebnis).items():
            pfad = st_ordner / name
            if not pfad.exists() or pfad.read_text(encoding="utf-8") != text:
                pfad.write_text(text, encoding="utf-8")
                geaendert = True
        if not neu:
            if geaendert:
                e.aktualisiert += 1
            else:
                e.unveraendert += 1
    if ganze:
        e.nicht_mehr_in_quelle = len(set(vorhanden) - gesehen)
    return e


def einordnen(ziel: Path, kreis_von: KreisVon) -> int:
    """Ordner von Sportstätten, die nicht im Ordner ihres Kreises liegen (z. B. nach einer
    Änderung der Lage), dorthin verschieben. Liefert die Zahl der verschobenen."""
    n = 0
    for meta in sorted(
        m
        for o in _laender(ziel)
        if o.name != OUTSIDE
        for p in _staetten_dirs(o)
        for m in p.glob("*_meta.json")
    ):
        st_ordner = meta.parent
        soll = st_ordner.parent.parent / _kreis(_lies_json(meta), kreis_von) / st_ordner.name
        if soll == st_ordner:
            continue
        if soll.exists():
            raise ValueError(f"{soll} gibt es schon – {st_ordner} bitte von Hand prüfen.")
        soll.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(st_ordner, soll)
        n += 1
    for leer in (k for o in _laender(ziel) for k in o.glob("*")):  # leer gewordene Kreise
        if leer.is_dir() and not any(leer.iterdir()):
            leer.rmdir()
    return n


# --- Lesen ------------------------------------------------------------------------------


def _lies_json(datei: Path) -> dict:
    try:
        return json.loads(datei.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"{datei}: kein gültiges JSON ({exc})") from exc


# Meldung des Modells, dass die Lage außerhalb des Landes liegt
_AUSSERHALB = re.compile(r"lage\.(lon|lat): zu (groß|klein)")


def lies_bestand(ordner: Path, verstoesse: list | None = None) -> Iterator[dict]:
    """Alle Sportstätten unter daten/<LAND>/<Kreis>/<id>/, jeweils mit ihren Anlagen.

    Prüft den Aufbau: Jeder Ordner hat seine <id>_meta.json; eine Anlage gehört zur
    Sportstätte ihres Ordners (ohne eigenes Feld dafür), Dateiname = id, typ ist gesetzt.
    Ein Fehler im Aufbau bricht ab (ValueError). Verstöße gegen die Regeln des Modells
    (modell/, z. B. PLZ mit sechs Ziffern) brechen nicht ab, sondern landen als
    (Datei, Meldung) in `verstoesse`; unter outside/ zählt nicht, dass die Lage außerhalb
    des Landes liegt. Im Ergebnis stehen zusätzlich "_ordner" (Kreis-Ordner) und
    "_land" (RP, outside …).
    """
    for st_ordner in sorted(p for o in _laender(ordner) for p in _staetten_dirs(o)):
        sid = st_ordner.name
        meta_pfad = st_ordner / f"{sid}_meta.json"
        if not meta_pfad.exists():
            raise ValueError(f"{st_ordner}: {meta_pfad.name} fehlt – Sportanlagen ohne Sportstätte")
        meta = _lies_json(meta_pfad)
        if meta.get("id") != sid:
            raise ValueError(f"{meta_pfad}: id {meta.get('id')!r} passt nicht zum Ordner {sid}")
        anlagen = []
        for pfad in sorted(p for p in st_ordner.glob("*.json") if p != meta_pfad):
            a = _lies_json(pfad)
            if a.get("id") != pfad.stem:
                raise ValueError(f"{pfad}: id {a.get('id')!r} passt nicht zum Dateinamen")
            if not a.get("typ"):
                raise ValueError(f"{pfad}: typ fehlt")
            if verstoesse is not None:
                verstoesse += [(str(pfad), m) for m in pruefe(Sportanlage, a)]
            anlagen.append(a)
        if verstoesse is not None:
            draussen = st_ordner.parent.parent.name == OUTSIDE
            verstoesse += [
                (str(meta_pfad), m)
                for m in pruefe(Sportstaette, meta)
                if not (draussen and _AUSSERHALB.match(m))
            ]
        yield {
            **meta,
            "anlagen": anlagen,
            "_ordner": st_ordner.parent.name,
            "_land": st_ordner.parent.parent.name,
        }


def lies_stillgelegte(daten: Path) -> list[dict]:
    """Die stillgelegten Sportstätten (daten/stillgelegt/), mit Anlagen, "_ordner" und "_land"
    wie lies_bestand; ohne Prüfung der Regeln (ein historischer Stand)."""
    ordner = Path(daten) / STILLGELEGT
    return list(lies_bestand(ordner)) if ordner.is_dir() else []


def stillgelegte_ordner(daten: Path) -> dict[str, Path]:
    """ID → Ordner der stillgelegten Sportstätten."""
    ordner = Path(daten) / STILLGELEGT
    return (
        {p.name: p for o in _laender(ordner) for p in _staetten_dirs(o)} if ordner.is_dir() else {}
    )


def stilllegen(daten: Path, st_ordner: Path, seit: int | None = None) -> Path:
    """Sportstätte mit ihren Anlagen nach daten/stillgelegt/<LAND>/<Kreis>/<id>/ verschieben
    und ihren Betriebsstatus auf „stillgelegt/geschlossen“ setzen, mit `seit` auch das Jahr
    (stillgelegt_seit). Verweise anderer (Stützpunkte) und ihr Feld sportkomplex bleiben – die
    Prüfungen melden sie. Liefert den neuen Ordner."""
    daten, st_ordner = Path(daten), Path(st_ordner)
    meta = st_ordner / f"{st_ordner.name}_meta.json"
    d = _lies_json(meta)
    if d.get("betriebsstatus") != STILLGELEGT_STATUS or (
        seit and d.get("stillgelegt_seit") != seit
    ):
        d["betriebsstatus"] = STILLGELEGT_STATUS
        if seit:
            d["stillgelegt_seit"] = seit
        meta.write_text(als_json(ordne(d, Sportstaette)), encoding="utf-8")
    ziel = daten / STILLGELEGT / st_ordner.relative_to(daten)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(st_ordner), str(ziel))
    _weg_wenn_leer(st_ordner.parent)
    return ziel


def _weg_wenn_leer(ordner: Path, bis: Path | None = None) -> None:
    """Leeren Ordner entfernen, mit `bis` auch leere Ordner darüber bis einschließlich `bis`."""
    while ordner.is_dir() and not any(ordner.iterdir()):
        ordner.rmdir()
        if bis is None or ordner == bis:
            break
        ordner = ordner.parent


def stillgelegte_einordnen(daten: Path) -> tuple[list[str], list[str]]:
    """Sportstätten mit Betriebsstatus „stillgelegt/geschlossen“ nach daten/stillgelegt/,
    solche mit einem anderen Status von dort zurück in den Bestand. Liefert (stillgelegt,
    zurück) als Listen der IDs."""
    daten = Path(daten)
    hin, zurueck = [], []
    for o in _laender(daten):
        for st_ordner in _staetten_dirs(o):
            meta = st_ordner / f"{st_ordner.name}_meta.json"
            if meta.exists() and _lies_json(meta).get("betriebsstatus") == STILLGELEGT_STATUS:
                stilllegen(daten, st_ordner)
                hin.append(st_ordner.name)
    for sid, st_ordner in stillgelegte_ordner(daten).items():
        meta = st_ordner / f"{sid}_meta.json"
        if meta.exists() and _lies_json(meta).get("betriebsstatus") != STILLGELEGT_STATUS:
            ziel = daten / st_ordner.relative_to(daten / STILLGELEGT)
            ziel.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(st_ordner), str(ziel))
            _weg_wenn_leer(st_ordner.parent, daten / STILLGELEGT)
            zurueck.append(sid)
    return hin, zurueck


@dataclass
class Migration:
    dateien: int = 0  # geändert (oder mit probe: würden geändert)
    umbenannt: Counter = field(default_factory=Counter)
    entfernt: Counter = field(default_factory=Counter)
    konflikte: list = field(default_factory=list)  # (Datei, alt, neu): beide Namen belegt
    bereinigt: Counter = field(default_factory=Counter)  # Feld → Anzahl (werte.bereinige)


def migriere_bestand(
    daten: Path,
    umbenennen: dict[str, str] | None = None,
    entfernen: set[str] | frozenset[str] = frozenset(),
    probe: bool = False,
    bereinigen: bool = False,
) -> Migration:
    """Felder in allen Dateien von daten/ umbenennen ({alt: neu}) oder entfernen und die
    Schlüssel in die Reihenfolge des Modells bringen. Sportstätten, Sportanlagen und
    Organisationen; nur oberste Ebene. Steht der neue Name schon in einer Datei, bleibt sie
    für dieses Feld, wie sie ist (konflikte). Mit bereinigen auch Formfehler beheben
    (werte.bereinige: Hausnummer „6.0“, Webseite ohne https://, Platzhalter wie „-“). Mit
    probe wird nichts geschrieben."""
    umbenennen = umbenennen or {}
    felder = {
        *Sportstaette.model_fields,
        *Sportanlage.model_fields,
        *Sportkomplex.model_fields,
        *Stuetzpunkt.model_fields,
        *Organisation.model_fields,
    }
    if fremd := sorted(set(umbenennen.values()) - felder):
        raise ValueError(f"nicht im Modell: {', '.join(fremd)}")
    e = Migration()
    daten = Path(daten)
    dateien: list[tuple[Path, type[BaseModel]]] = [
        *((p, Organisation) for p in org_dateien(daten)),
        *((p, Sportkomplex) for p in komplex_dateien(daten)),
        *((p, Stuetzpunkt) for p in stuetzpunkt_dateien(daten)),
        *(
            (p, Sportstaette if p.name.endswith("_meta.json") else Sportanlage)
            for p in sorted(
                x
                for o in [*_laender(daten), *_laender(daten / STILLGELEGT)]  # auch stillgelegte
                for d in _staetten_dirs(o)
                for x in d.glob("*.json")
            )
        ),
    ]
    for pfad, modell in dateien:
        alt = pfad.read_text(encoding="utf-8")
        d = json.loads(alt)
        for k in entfernen & d.keys():
            del d[k]
            e.entfernt[k] += 1
        for a, n in umbenennen.items():
            if a not in d:
                continue
            if n in d:
                e.konflikte.append((str(pfad), a, n))
                continue
            d = {n if k == a else k: v for k, v in d.items()}
            e.umbenannt[f"{a} → {n}"] += 1
        if bereinigen:
            for feld in werte.bereinige(d):
                e.bereinigt[feld] += 1
        neu = als_json(ordne(d, modell))
        if neu != alt:
            e.dateien += 1
            if not probe:
                pfad.write_text(neu, encoding="utf-8")
    return e


def falsch_einsortiert(datensaetze, kreis_von: KreisVon) -> list[tuple[str, str, str]]:
    """Sportstätten, die nicht im Ordner ihres Kreises liegen: [(id, ist, soll)]."""
    out = []
    for d in datensaetze:
        if d.get("_land") == OUTSIDE:
            continue
        soll = _kreis(d, kreis_von)
        if d.get("_ordner") and d["_ordner"] != soll:
            out.append((d["id"], d["_ordner"], soll))
    return out


# --- Verzeichnis der Organisationen (daten/organisationen/<LAND>/<Ordner der Art>/) -------

ORGANISATIONEN = "organisationen"


OHNE_ART = "ohne-art"


def org_pfad(daten: Path, o: dict) -> Path:
    """Wo eine Organisation hingehört: daten/organisationen/<Land>/<Art>/<id>.json (Land wie
    hilfen.land, z. B. RP). Der Ordner heißt wie die Art (z. B. „sportverein-im-lsb-rlp“,
    „ortsgemeinde“), ohne Art „ohne-art“."""
    art = werte.slug(o["typ"]) if o.get("typ") else OHNE_ART
    return Path(daten) / ORGANISATIONEN / aktuelles_land().ordner / art / f"{o['id']}.json"


def org_dateien(daten: Path) -> list[Path]:
    """Alle Dateien des Verzeichnisses (in jeder Tiefe, auch noch nicht einsortierte)."""
    return sorted((Path(daten) / ORGANISATIONEN).rglob("*.json"))


_ORG_NAMENSRAUM = uuid.UUID("a7d4c2e1-9f3b-4b8a-8c6d-1e5f0a2b3c4d")


def org_schluessel(name: str | None) -> str:
    """Name zum Vergleichen: klein, Leerzeichen vereinheitlicht (wie schluesselName im Web)."""
    return re.sub(r"\s+", " ", (name or "").strip()).lower()


def organisation_id(name: str) -> str:
    """Feste ID aus dem Namen – für Organisationen, die aus dem Bestand angelegt werden."""
    return str(uuid.uuid5(_ORG_NAMENSRAUM, org_schluessel(name)))


def lies_organisationen(daten: Path, verstoesse: list | None = None) -> list[dict]:
    """Alle Organisationen aus daten/organisationen/. Dateiname = id; ein Name (auch eine
    weitere Schreibweise) darf nur bei einer Organisation stehen; der Ordner folgt aus der Art
    (sonst Verstoß; `einordnen` verschiebt)."""
    out: list[dict] = []
    namen: dict[str, str] = {}
    for pfad in org_dateien(daten):
        o = _lies_json(pfad)
        if o.get("id") != pfad.stem:
            raise ValueError(f"{pfad}: id {o.get('id')!r} passt nicht zum Dateinamen")
        if verstoesse is not None:
            verstoesse += [(str(pfad), m) for m in pruefe(Organisation, o)]
            if pfad != org_pfad(daten, o):
                verstoesse.append((str(pfad), "Ordner passt nicht zur Art (einordnen)"))
            for n in [o.get("name"), *(o.get("weitere_namen") or [])]:
                k = org_schluessel(n)
                if k in namen and namen[k] != o["id"]:
                    verstoesse.append((str(pfad), f"name: „{n}“ steht auch bei {namen[k]}"))
                namen.setdefault(k, o["id"])
        out.append(o)
    return out


def org_verzeichnis(organisationen: list[dict]) -> dict[str, dict]:
    """Name und weitere Schreibweisen (org_schluessel) → Organisation."""
    out: dict[str, dict] = {}
    for o in organisationen:
        for n in [o.get("name"), *(o.get("weitere_namen") or [])]:
            if n:
                out.setdefault(org_schluessel(n), o)
    return out


def schreibe_organisation(daten: Path, o: dict, dateien: dict[str, Path] | None = None) -> Path:
    """Eine Organisation in den Ordner ihrer Art schreiben (neue ID, wenn sie fehlt); liegt
    sie noch anderswo (Art geändert), wird die alte Datei entfernt. `dateien` (id → Pfad,
    wird mitgeführt) spart bei vielen Organisationen das Suchen."""
    o = {**o, "id": o.get("id") or str(uuid.uuid4())}
    pfad = org_pfad(daten, o)
    if dateien is None:
        dateien = {p.stem: p for p in org_dateien(daten)}
    if (alt := dateien.get(o["id"])) and alt != pfad:
        alt.unlink()
    dateien[o["id"]] = pfad
    pfad.parent.mkdir(parents=True, exist_ok=True)
    text = als_json(ordne(bereinigen(o, Counter()), Organisation))
    if not pfad.exists() or pfad.read_text(encoding="utf-8") != text:
        pfad.write_text(text, encoding="utf-8")
    return pfad


def finde_organisation(daten: Path, oid: str) -> Path | None:
    return next((p for p in org_dateien(daten) if p.stem == oid), None)


def organisationen_einordnen(daten: Path) -> int:
    """Organisationen in den Ordner ihrer Art verschieben; leere Ordner entfernen."""
    n = 0
    dateien = {p.stem: p for p in org_dateien(daten)}
    for pfad in list(dateien.values()):
        o = _lies_json(pfad)
        if pfad != org_pfad(daten, o):
            schreibe_organisation(daten, o, dateien)
            n += 1
    for ordner in sorted((Path(daten) / ORGANISATIONEN).rglob("*"), reverse=True):
        if ordner.is_dir() and not any(ordner.iterdir()):
            ordner.rmdir()
    return n


ROLLEN = ("eigentuemer", "betreiber", "nutzer")


def organisationen_von(d: dict) -> list[tuple[str, str]]:
    """Organisationen einer Sportstätte: [(Rolle, Name)] – Eigentümer, Betreiber, Nutzer."""
    out = []
    for rolle in ROLLEN:
        namen = d.get(rolle) or []
        for name in [namen] if isinstance(namen, str) else namen:
            if (name or "").strip():
                out.append((rolle, name.strip()))
    return out


def organisationen_aus_bestand(bestand, daten: Path, typen: bool = False) -> int:
    """Für jeden Eigentümer, Betreiber und Nutzer im Bestand, der noch nicht im Verzeichnis steht,
    eine Organisation anlegen (Name in der häufigsten Schreibweise). typen=True übernimmt
    eine bei den Sportstätten angegebene Art, wenn sie dort einheitlich ist. Liefert die
    Zahl der neuen."""
    verzeichnis = org_verzeichnis(lies_organisationen(daten))
    dateien = {p.stem: p for p in org_dateien(daten)}
    gefunden: dict[str, Counter] = {}
    arten: dict[str, set] = {}
    for d in bestand:
        for rolle, name in organisationen_von(d):
            k = org_schluessel(name)
            if k in verzeichnis:
                continue
            gefunden.setdefault(k, Counter())[re.sub(r"\s+", " ", name)] += 1
            if d.get(f"{rolle}_typ"):
                arten.setdefault(k, set()).add(d[f"{rolle}_typ"])
    for k, schreibweisen in gefunden.items():
        name = schreibweisen.most_common(1)[0][0]
        o = {"id": organisation_id(name), "name": name}
        if typen and len(arten.get(k, ())) == 1:
            o["typ"] = next(iter(arten[k]))
        schreibe_organisation(daten, o, dateien)
    return len(gefunden)


def schreibe_organisationen(datensaetze, daten: Path, modus: str = "neu") -> Ergebnis:
    """Organisationen (z. B. aus einer CSV) ins Verzeichnis übernehmen. Vorhandene findet
    die ID oder der Name (auch eine weitere Schreibweise); Modi wie bei schreibe_bestand."""
    if modus not in MODI:
        raise ValueError(f"Unbekannter Modus: {modus} (erlaubt: {', '.join(MODI)})")
    vorhanden = lies_organisationen(daten)
    nach_id = {o["id"]: o for o in vorhanden}
    verzeichnis = org_verzeichnis(vorhanden)
    dateien = {p.stem: p for p in org_dateien(daten)}
    e = Ergebnis()
    for roh in datensaetze:
        o = bereinigen(roh, e.entfernt)
        if not o.get("name") and not o.get("id"):
            continue
        alt = nach_id.get(o.get("id", "")) or verzeichnis.get(org_schluessel(o.get("name")))
        if alt is None and o.get("id") and not ist_uuid(o["id"]):
            e.falsche_id += 1
            continue
        if alt is None:
            o.setdefault("id", organisation_id(o["name"]))
            neu = o
            e.neu += 1
        elif modus == "neu":
            e.behalten += 1
            continue
        else:
            neu = _uebernimm(alt, {**o, "id": alt["id"]}, modus)
            if neu == alt:
                e.unveraendert += 1
                continue
            e.aktualisiert += 1
        for meldung in pruefe(Organisation, neu):
            e.regelverstoesse[meldung.split(":")[0]] += 1
        schreibe_organisation(daten, neu, dateien)
        nach_id[neu["id"]] = neu
        verzeichnis.update(org_verzeichnis([neu]))
    return e


# --- Sportkomplexe (daten/<LAND>/<Kreis>/sportkomplexe/<id>.json) ----------------------


def komplex_dateien(daten: Path) -> list[Path]:
    return sorted(p for o in _laender(daten) for p in o.glob(f"*/{SPORTKOMPLEXE}/*.json"))


def lies_sportkomplexe(daten: Path, verstoesse: list | None = None) -> list[dict]:
    """Alle Sportkomplexe; im Ergebnis zusätzlich "_ordner" (Kreis-Ordner). Dateiname = id."""
    out = []
    for pfad in komplex_dateien(daten):
        k = _lies_json(pfad)
        if k.get("id") != pfad.stem:
            raise ValueError(f"{pfad}: id {k.get('id')!r} passt nicht zum Dateinamen")
        if verstoesse is not None:
            verstoesse += [(str(pfad), m) for m in pruefe(Sportkomplex, k)]
        out.append(
            {**k, "_ordner": pfad.parent.parent.name, "_land": pfad.parent.parent.parent.name}
        )
    return out


def komplex_kreis(k: dict, staetten: list[dict], kreis_von: KreisVon) -> str:
    """Kreis-Ordner eines Sportkomplexes: aus seiner Lage, sonst der häufigste Kreis-Ordner
    seiner Sportstätten (mit "_ordner" wie aus lies_bestand)."""
    if k.get("lage"):
        return _kreis(k, kreis_von)
    ordner = Counter(d["_ordner"] for d in staetten if d.get("sportkomplex") == k["id"])
    return ordner.most_common(1)[0][0] if ordner else OHNE_KREIS


def schreibe_sportkomplex(daten: Path, k: dict, kreis: str, land: str | None = None) -> Path:
    """Einen Sportkomplex in daten/<LAND>/<kreis>/sportkomplexe/ schreiben (neue ID, wenn sie
    fehlt); liegt er noch in einem anderen Kreis, wird die alte Datei entfernt. Ohne `land`:
    das bisherige ("_land" wie aus lies_sportkomplexe), sonst das von hilfen.land."""
    land = land or k.get("_land") or aktuelles_land().ordner
    k = {key: v for key, v in k.items() if key not in ("_ordner", "_land")}
    k["id"] = k.get("id") or str(uuid.uuid4())
    pfad = Path(daten) / land / kreis / SPORTKOMPLEXE / f"{k['id']}.json"
    for alt in komplex_dateien(daten):
        if alt.stem == k["id"] and alt != pfad:
            alt.unlink()
            if not any(alt.parent.iterdir()):
                alt.parent.rmdir()
    pfad.parent.mkdir(parents=True, exist_ok=True)
    text = als_json(ordne(bereinigen(k, Counter()), Sportkomplex))
    if not pfad.exists() or pfad.read_text(encoding="utf-8") != text:
        pfad.write_text(text, encoding="utf-8")
    return pfad


def sportkomplexe_einordnen(daten: Path, kreis_von: KreisVon) -> int:
    """Sportkomplexe in den Ordner ihres Kreises verschieben (komplex_kreis)."""
    staetten = list(lies_bestand(daten))
    n = 0
    for k in lies_sportkomplexe(daten):
        if k["_land"] == OUTSIDE:
            continue
        soll = komplex_kreis(k, staetten, kreis_von)
        if soll != k["_ordner"]:
            schreibe_sportkomplex(daten, k, soll)
            n += 1
    return n


def finde_staette(daten: Path, sid: str, ordner: dict[str, Path] | None = None) -> Path:
    """Ordner einer Sportstätte über ihre ID oder deren Anfang (mindestens 8 Zeichen).
    `ordner`: ID → Ordner aller Sportstätten, wenn schon gelesen (für viele Aufrufe)."""
    if ordner is None:
        ordner = {p.name: p for o in _laender(daten) for p in _staetten_dirs(o)}
    if sid in ordner:
        return ordner[sid]
    treffer = [p for i, p in ordner.items() if len(sid) >= 8 and i.startswith(sid)]
    if len(treffer) != 1:
        raise ValueError(f"Sportstätte {sid}: {'nicht gefunden' if not treffer else 'mehrdeutig'}")
    return treffer[0]


def ordne_sportkomplex_zu(
    daten: Path, komplex_id: str | None, ids: list[str], ordner: dict[str, Path] | None = None
) -> list[Path]:
    """In den Sportstätten `ids` das Feld sportkomplex setzen (None: entfernen)."""
    geaendert = []
    for sid in ids:
        meta = finde_staette(daten, sid, ordner)
        meta = meta / f"{meta.name}_meta.json"
        d = _lies_json(meta)
        werte.setze(d, "sportkomplex", komplex_id)
        text = als_json(ordne(d, Sportstaette))
        if meta.read_text(encoding="utf-8") != text:
            meta.write_text(text, encoding="utf-8")
            geaendert.append(meta)
    return geaendert


def schreibe_sportkomplexe(
    datensaetze, daten: Path, kreis_von: KreisVon, modus: str = "neu"
) -> Ergebnis:
    """Sportkomplexe (z. B. aus einer CSV, mit Liste "sportstaetten": IDs oder ihr Anfang)
    übernehmen. Vorhandene findet die ID; Modi wie bei schreibe_bestand. Die genannten
    Sportstätten werden in jedem Modus zugeordnet (`sportkomplex`), herausgenommen wird keine.
    Der Kreis-Ordner folgt aus der Lage, sonst aus den Sportstätten (komplex_kreis)."""
    if modus not in MODI:
        raise ValueError(f"Unbekannter Modus: {modus} (erlaubt: {', '.join(MODI)})")
    vorhanden = {k["id"]: k for k in lies_sportkomplexe(daten)}
    ordner = {p.name: p for o in _laender(daten) for p in _staetten_dirs(o)}
    e = Ergebnis()
    for roh in datensaetze:
        d = bereinigen(roh, e.entfernt)
        mitglieder = []
        for sid in d.pop("sportstaetten", []) or []:
            try:
                mitglieder.append(finde_staette(daten, str(sid), ordner))
            except ValueError:
                e.ohne_sportstaette += 1
        alt = vorhanden.get(d.get("id", ""))
        if alt is None and d.get("id") and not ist_uuid(d["id"]):
            e.falsche_id += 1
            continue
        if alt is None:
            k = d
            e.neu += 1
        elif modus == "neu":
            k = alt
            e.behalten += 1
        else:
            k = _uebernimm(alt, d, modus)
            if k == alt:
                e.unveraendert += 1
            else:
                e.aktualisiert += 1
        for meldung in pruefe(
            Sportkomplex, {x: v for x, v in k.items() if x not in ("_ordner", "_land")}
        ):
            e.regelverstoesse[meldung.split(":")[0]] += 1
        land = (alt or {}).get("_land")
        if mitglieder:  # Land und Kreis wie die meisten seiner Sportstätten
            land, kreis = Counter(
                (p.parent.parent.name, p.parent.name) for p in mitglieder
            ).most_common(1)[0][0]
        if k.get("lage") and land != OUTSIDE:
            kreis = _kreis(k, kreis_von)
        elif not mitglieder:
            kreis = (alt or {}).get("_ordner") or OHNE_KREIS
        if k is not alt or kreis != alt.get("_ordner") or land != alt.get("_land"):
            schreibe_sportkomplex(daten, k, kreis, land)
        e.zugeordnet += len(
            ordne_sportkomplex_zu(daten, k["id"], [p.name for p in mitglieder], ordner)
        )
        vorhanden[k["id"]] = {**k, "_ordner": kreis, "_land": land or aktuelles_land().ordner}
    return e


# --- Stützpunkte (daten/stuetzpunkte/<id>.json) -------------------------------------------


def stuetzpunkt_dateien(daten: Path) -> list[Path]:
    return sorted((Path(daten) / STUETZPUNKTE).glob("*.json"))


def lies_stuetzpunkte(daten: Path, verstoesse: list | None = None) -> list[dict]:
    """Alle Stützpunkte (Dateiname = id)."""
    out = []
    for pfad in stuetzpunkt_dateien(daten):
        st = _lies_json(pfad)
        if st.get("id") != pfad.stem:
            raise ValueError(f"{pfad}: id {st.get('id')!r} passt nicht zum Dateinamen")
        if verstoesse is not None:
            verstoesse += [(str(pfad), m) for m in pruefe(Stuetzpunkt, st)]
        out.append(st)
    return out


def schreibe_stuetzpunkt(daten: Path, st: dict) -> Path:
    """Einen Stützpunkt schreiben (neue ID, wenn sie fehlt)."""
    st = dict(st)
    st["id"] = st.get("id") or str(uuid.uuid4())
    pfad = Path(daten) / STUETZPUNKTE / f"{st['id']}.json"
    pfad.parent.mkdir(parents=True, exist_ok=True)
    text = als_json(ordne(bereinigen(st, Counter()), Stuetzpunkt))
    if not pfad.exists() or pfad.read_text(encoding="utf-8") != text:
        pfad.write_text(text, encoding="utf-8")
    return pfad


def loesche_stuetzpunkt(daten: Path, sid: str) -> bool:
    pfad = Path(daten) / STUETZPUNKTE / f"{sid}.json"
    if pfad.exists():
        pfad.unlink()
        return True
    return False


def _volle_ids(kurz: list, alle: list[str]) -> tuple[list[str], int]:
    """IDs oder ihr Anfang (ab 8 Zeichen) → volle IDs aus `alle`; dazu die Zahl unbekannter."""
    out, unbekannt = [], 0
    for k in kurz or []:
        k = str(k).strip()
        treffer = [i for i in alle if i == k or (len(k) >= 8 and i.startswith(k))]
        if len(treffer) != 1:
            unbekannt += 1
        elif treffer[0] not in out:
            out.append(treffer[0])
    return out, unbekannt


def schreibe_stuetzpunkte(datensaetze, daten: Path, modus: str = "neu") -> Ergebnis:
    """Stützpunkte (z. B. aus einer CSV) übernehmen. "sportstaetten" und "sportkomplexe" dürfen
    den Anfang einer ID enthalten; unbekannte werden übersprungen (ohne_sportstaette). Vorhandene
    findet die ID; Modi wie bei schreibe_bestand (Listen werden im Modus aktualisieren ersetzt)."""
    if modus not in MODI:
        raise ValueError(f"Unbekannter Modus: {modus} (erlaubt: {', '.join(MODI)})")
    vorhanden = {x["id"]: x for x in lies_stuetzpunkte(daten)}
    staetten = [p.name for o in _laender(daten) for p in _staetten_dirs(o)]
    komplexe = [p.stem for p in komplex_dateien(daten)]
    e = Ergebnis()
    for roh in datensaetze:
        d = bereinigen(roh, e.entfernt)
        for feld, alle in (("sportstaetten", staetten), ("sportkomplexe", komplexe)):
            if feld in d:
                d[feld], n = _volle_ids(d[feld], alle)
                e.ohne_sportstaette += n
        alt = vorhanden.get(d.get("id", ""))
        if alt is None and d.get("id") and not ist_uuid(d["id"]):
            e.falsche_id += 1
            continue
        if alt is None:
            st = d
            e.neu += 1
        elif modus == "neu":
            e.behalten += 1
            continue
        else:
            st = _uebernimm(alt, d, modus)
            if st == alt:
                e.unveraendert += 1
                continue
            e.aktualisiert += 1
        for meldung in pruefe(Stuetzpunkt, st):
            e.regelverstoesse[meldung.split(":")[0]] += 1
        schreibe_stuetzpunkt(daten, st)
        vorhanden[st["id"]] = st
    return e
