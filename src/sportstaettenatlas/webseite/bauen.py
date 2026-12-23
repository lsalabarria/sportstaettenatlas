"""Statische Webseite für GitHub Pages bauen (Ordner docs/).

    docs/index.html                     Seite (Gerüst aus webseite/app/index.html)
    docs/app/                           Stil und Skripte (aus webseite/app/, bei jedem Lauf neu)
    docs/konfig.js                      Einstellungen, von Hand gepflegt in webseite/konfig.js
                                        (Impressum und Datenschutz sind dort nur Links)
    docs/daten/index.html               Download-Seite
    docs/handbuch.html                  Kurzes Nutzer-Handbuch (verlinkt in der Fußzeile)
    docs/daten/bestand.geojson          Datenbestand aus daten/ (bestand_geojson)
    docs/daten/gebiete.json,            Kreise, Verbandsgemeinden, Gemeinden zur Auswahl
    docs/daten/gebiete_*.geojson        (Umrisse werden erst bei Bedarf geladen)
    docs/daten/abgleich/index.json      Verzeichnis der Ergebnisse des Datenabgleichs (Reiter
                                        „Datenabgleich“), docs/daten/analysen/index.json ebenso
                                        für die Analysen (Reiter „Analysen“)
    docs/daten/abgleich/<name>/,        Dateien eines Ergebnisses, z. B. abgleich/alkis/ (lädt erst
    docs/daten/analysen/<name>/         beim Öffnen), aus webseite/abgleich/<name>/ bzw.
                                        webseite/analysen/<name>/ (speichere_ergebnis)
    docs/vendor/leaflet/                Kartenbibliothek, lokal (keine Anfragen an Dritt-CDNs)
    docs/daten/sportkomplexe.json       Sportkomplexe (komplex_kurz)
    docs/daten/stuetzpunkte.json        Stützpunkte
    docs/daten/organisationen.json      Verzeichnis der Organisationen
    docs/.nojekyll                      GitHub Pages soll die Dateien unverändert ausliefern
    docs/daten/schema.json              Datenmodell (modell.schema) für Formular, Popup, Liste
    docs/daten/datenmodell.json         Datenmodell zum Ansehen (Reiter „Datenmodell“), dazu
    docs/daten/sportstaetten.yaml       das LinkML-Schema
    docs/daten/vorschlagsformat.json    Format der Vorschläge (dort Unterreiter „Vorschläge“)

Kontaktdaten werden nicht veröffentlicht (`oeffentlich`, Regeln: README „Kontaktdaten“).
"""

from __future__ import annotations

import datetime as dt
import html
import json
import shutil
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .. import modell
from ..bestand import OUTSIDE, adresse_text
from ..bestand.ergebnisse import oeffentlich
from ..hilfen import lade_einmal, land
from ..modell import anlagen as anlagen_typen
from ..modell import linkml
from . import app as web

LEAFLET_DATEIEN = (
    "leaflet.js",
    "leaflet.css",
    "images/layers.png",
    "images/layers-2x.png",
    "images/marker-icon.png",
    "images/marker-icon-2x.png",
    "images/marker-shadow.png",
)
KONFIG = "konfig.js"
# Bereiche der Seite mit gespeicherten Ergebnissen (Ordner in webseite/ und docs/daten/)
BEREICHE = ("abgleich", "analysen")  # Reiter „Datenabgleich“ und „Analysen“


# --- Datenbestand für die Karte ---------------------------------------------------------

# Angaben einer Sportanlage, die die Karte zeigt (neben Typ, Kennung und Name): alle Felder
# des Modells außer IDs
ANLAGE_FELDER = tuple(
    f for f in modell.Sportanlage.model_fields if f not in ("id", "typ", "bezeichnung")
)


def betreiber_art(name: str | None, typ: str | None = None) -> str | None:
    """'Verein', 'Kommune' oder 'sonstige' aus der angegebenen Art (modell.ORGANISATIONSTYPEN).
    Ohne Art bleibt sie unbekannt (None) – geschätzt wird nicht; None auch ohne Namen."""
    if not (name or "").strip():
        return None
    return modell.ORGANISATIONSTYPEN.get(typ or "")


def _anlage_kurz(a: dict) -> list:
    """Sportanlage für die Karte: [Typ, Kurz-ID, Name, {Angaben}]; leere Teile am Ende
    entfallen. Die Kurz-ID (Anfang der UUID) genügt, um die Datei zu finden."""
    extra = {k: a[k] for k in ANLAGE_FELDER if a.get(k) not in (None, "", [], {})}
    out = [a["typ"], str(a.get("id", ""))[:8], a.get("bezeichnung") or "", extra]
    while len(out) > 2 and not out[-1]:
        out.pop()
    return out


def komplex_kurz(k: dict, praezision: int = 5) -> dict:
    """Sportkomplex für die Webseite: id, name, adresse (Teile, fürs Formular), lon, lat."""
    adresse = {x: v for x, v in (k.get("adresse") or {}).items() if v not in (None, "")}
    out = {"id": k["id"], "name": k.get("name"), "adresse": adresse or None}
    lage = k.get("lage") or {}
    if lage.get("lon") is not None and lage.get("lat") is not None:
        out |= {
            "lon": round(float(lage["lon"]), praezision),
            "lat": round(float(lage["lat"]), praezision),
        }
    return {x: v for x, v in out.items() if v not in (None, "")}


def bestand_geojson(
    datensaetze,
    praezision: int = 5,
    organisationen=None,
    versionen: tuple[dict[str, tuple[str, str]], str] | None = None,
) -> dict:
    """Sportstätten → GeoJSON-Punkte (flache Eigenschaften, Anlagen als Liste) und die
    Gruppen der Anlagentypen für den Filter (`anlagengruppen`, `anlagentypen`).
    Steht ein Eigentümer oder Betreiber im Verzeichnis der Organisationen, gilt dessen Art,
    wenn bei der Sportstätte keine angegeben ist.
    versionen: aus versionen.je_sportstaette – je Sportstätte `geaendert` (Tag der letzten
    Änderung im Git) und `ordner` (Pfad im Repository), dazu `versionen` (Adresse bei GitHub,
    davor gesetzt ergibt sie den Link zum Ordner). Nicht Teil des Datenmodells."""
    je_id, versionen_url = versionen or ({}, "")
    from ..bestand import org_schluessel, org_verzeichnis

    verzeichnis = org_verzeichnis(organisationen or [])
    features = []
    typen: set[str] = set()
    reihe = {t: i for i, t in enumerate(modell.ANLAGENGRUPPE_VON)}
    for d in datensaetze:
        lage = d.get("lage") or {}
        if lage.get("lon") is None or lage.get("lat") is None:
            continue
        a = d.get("adresse") or {}
        anlagen = sorted(
            (_anlage_kurz(x) for x in d.get("anlagen") or []),
            key=lambda x: (reihe.get(x[0], len(reihe)), x[0], x[1]),
        )
        typen.update(x[0] for x in anlagen)
        # alle Felder des Modells, flach: die Teile der Adresse stehen einzeln daneben,
        # "adresse" ist der Text; die Lage steckt in der Geometrie
        p: dict[str, Any] = {}
        for feld in modell.Sportstaette.model_fields:
            if feld == "adresse":
                p["adresse"] = adresse_text(a)
                p.update({k: a.get(k) for k in modell.Adresse.model_fields})
            elif feld == "anlagen":
                p["anlagen"] = anlagen
            elif feld != "lage":
                p[feld] = d.get(feld)
        for rolle in ("betreiber", "eigentuemer"):
            org = verzeichnis.get(org_schluessel(d.get(rolle)))
            if org and org.get("typ") and not p.get(f"{rolle}_typ"):
                p[f"{rolle}_typ"] = org["typ"]
            p[f"{rolle}_art"] = betreiber_art(d.get(rolle), p.get(f"{rolle}_typ"))
        if d.get("id") in je_id:
            p["geaendert"], p["ordner"] = je_id[d["id"]]
        punkt = [round(float(lage["lon"]), praezision), round(float(lage["lat"]), praezision)]
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": punkt},
                "properties": {k: v for k, v in p.items() if v not in (None, "", [])},
            }
        )
    out = {
        "type": "FeatureCollection",
        "features": features,
        "anlagengruppen": [[g, text] for g, (text, _) in modell.ANLAGENGRUPPEN.items()],
        # alle bekannten Typen (für Formular und Prüfungen) und die im Bestand
        "anlagentypen": {
            t: anlagen_typen.gruppe(t) for t in sorted(typen | set(modell.ANLAGENGRUPPE_VON))
        },
    }
    if versionen_url and je_id:
        out["versionen"] = versionen_url
    return out


# --- Veröffentlichen --------------------------------------------------------------------


def leaflet_lokal(ziel: Path, version_url: str = web.LEAFLET) -> bool:
    """Leaflet einmalig nach docs/vendor/leaflet laden. True, wenn danach vorhanden."""
    return lade_einmal(ziel, version_url, LEAFLET_DATEIEN)


def _groesse(n: int) -> str:
    return f"{n / 1e6:.1f} MB" if n >= 1e5 else f"{n / 1e3:.0f} kB"


def _schreibe_json(pfad: Path, obj: dict) -> int:
    text = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    pfad.write_text(text, encoding="utf-8")
    return len(text.encode("utf-8"))


def download_seite(
    titel: str, quellenvermerk: str, dateien: list[tuple[str, str, int | None, int]]
) -> str:
    zeilen = "".join(
        f'<tr><td><a href="{html.escape(name)}" download>{html.escape(name)}</a></td>'
        f"<td>{html.escape(text)}</td>"
        f"<td>{'–' if anzahl is None else f'{anzahl:,}'.replace(',', '.')}</td>"
        f"<td>{_groesse(groesse)}</td></tr>"
        for name, text, anzahl, groesse in dateien
    )
    return (
        web.datei("vorlagen/daten.html")
        .replace("__TITEL__", html.escape(titel))
        .replace("__STAND__", dt.datetime.now(dt.UTC).strftime("%d.%m.%Y"))
        .replace("__ZEILEN__", zeilen)
        .replace("__VERMERK_JS__", web.einbetten(quellenvermerk))
        .replace("__VERMERK__", html.escape(quellenvermerk) or "–")
    )


def handbuch_seite(titel: str) -> str:
    return (
        web.datei("vorlagen/handbuch.html")
        .replace("__TITEL__", html.escape(titel))
        .replace("__STAND__", dt.datetime.now(dt.UTC).strftime("%d.%m.%Y"))
    )


def _anzahl(obj) -> int | None:
    """Zahl der Objekte für die Download-Seite (None: keine Liste, z. B. eine Zusammenfassung)."""
    for schluessel in ("features", "eintraege"):
        if isinstance(obj.get(schluessel), list):
            return len(obj[schluessel])
    return None


def _bereich(
    daten: Path, bereich: str, ergebnisse: dict
) -> tuple[dict, list[tuple[str, str, dict]]]:
    """Verzeichnis eines Bereichs (für index.json) und die Dateien seiner Ergebnisse (Pfad,
    Beschreibung, Inhalt). Der Ordner daten/<bereich> wird vorher geleert: keine Reste früherer
    Läufe."""
    if (daten / bereich).exists():
        shutil.rmtree(daten / bereich)
    verzeichnis, dateien = {}, []
    for name, (titel, inhalte, texte) in ergebnisse.items():
        verzeichnis[name] = {"name": name, "titel": titel, "dateien": texte}
        for datei, inhalt in inhalte.items():
            dateien.append((f"{bereich}/{name}/{datei}", texte.get(datei, ""), inhalt))
    return verzeichnis, dateien


def ohne_outside(
    bestand: list[dict] | None,
    sportkomplexe: list[dict] | None,
    stuetzpunkte: list[dict] | None,
    weitere: set[str] | frozenset[str] = frozenset(),
) -> tuple[list[dict] | None, list[dict] | None, list[dict] | None]:
    """Was unter daten/outside/ liegt (außerhalb des Landes), kommt nicht auf die Webseite,
    ebenso die IDs in `weitere` (z. B. Lage in keiner Gemeinde des Landes): Stützpunkte
    verlieren diese Verweise und fallen weg, wenn keiner übrig bleibt."""
    draussen = {
        x["id"] for x in [*(bestand or []), *(sportkomplexe or [])] if x.get("_land") == OUTSIDE
    } | set(weitere)
    if bestand is not None:
        bestand = [d for d in bestand if d["id"] not in draussen]
    if sportkomplexe is not None:
        sportkomplexe = [k for k in sportkomplexe if k["id"] not in draussen]
    if stuetzpunkte is not None:
        rest = []
        for sp in stuetzpunkte:
            alle = [*(sp.get("sportstaetten") or []), *(sp.get("sportkomplexe") or [])]
            sp = {
                **sp,
                **{
                    k: [i for i in sp.get(k) or [] if i not in draussen]
                    for k in ("sportstaetten", "sportkomplexe")
                },
            }
            if not alle or sp["sportstaetten"] or sp["sportkomplexe"]:
                rest.append(sp)
        stuetzpunkte = rest
    return bestand, sportkomplexe, stuetzpunkte


def schreibe_webseite(
    ausgabe: Path,
    bestand: list[dict] | None = None,
    gebiete: dict | None = None,
    analysen: dict[str, tuple[str, dict, dict]] | None = None,
    ars_von: Callable | None = None,
    abgleich: dict[str, tuple[str, dict, dict]] | None = None,
    quellenvermerk: str = "",
    titel: str | None = None,
    leaflet_laden: bool = True,
    organisationen: list[dict] | None = None,
    konfig: Path | None = None,
    sportkomplexe: list[dict] | None = None,
    stuetzpunkte: list[dict] | None = None,
    versionen: tuple[dict[str, tuple[str, str]], str] | None = None,
    datenstand: str | None = None,
) -> dict:
    """Webseite nach `ausgabe` (z. B. docs/) schreiben. Liefert eine kleine Statistik.

    bestand:  Datensätze aus daten/ (bestand.lies_bestand)
    gebiete:  Verwaltungsgebiete (gebiete.lade) für die Gebietsauswahl
    abgleich, analysen: Ergebnisse des Datenabgleichs bzw. der Analysen, je {Name: (Titel,
              {Datei: Inhalt}, {Datei: Beschreibung})}, z. B. aus lade_ergebnisse. Was hier
              fehlt, fehlt auch auf der Seite.
    ars_von:  (lon, lat) → Regionalschlüssel der Gemeinde, für Datensätze aus `bestand`
    organisationen: Verzeichnis der Organisationen (Eigentümer, Betreiber, Nutzer) (bestand.lies_organisationen)
    sportkomplexe: Sportkomplexe (bestand.lies_sportkomplexe)
    stuetzpunkte: Stützpunkte (bestand.lies_stuetzpunkte)
    versionen: letzte Änderung und Ordner je Sportstätte aus Git (versionen.je_sportstaette)
    datenstand: Tag des letzten Datenupdates (JJJJ-MM-TT, bestand.lies_datenstand), oben rechts
              auf der Seite; ohne steht dort nichts
    konfig:   die von Hand gepflegte konfig.js (webseite/konfig.js), nach `ausgabe` kopiert.
              Fehlt sie (oder ohne `konfig`), bleibt eine vorhandene in `ausgabe`, sonst kommt
              die Vorlage dorthin (info["konfig_vorlage"]). Geschrieben wird nur in `ausgabe`.
    """
    titel = titel or land().titel
    from ..bestand import gebiete as gb

    # Lage in keiner Gemeinde des Landes (falsche Koordinate oder eigentlich outside): nicht
    # auf die Karte; `pruefen` meldet sie als Regelverstoß
    ausserhalb = set()
    if ars_von and bestand:
        for d in bestand:
            lon, lat = (d.get("lage") or {}).get("lon"), (d.get("lage") or {}).get("lat")
            drin = d.get("_land") == OUTSIDE or lon is None or lat is None or ars_von(lon, lat)
            if not drin:
                ausserhalb.add(d["id"])
    bestand, sportkomplexe, stuetzpunkte = ohne_outside(
        bestand, sportkomplexe, stuetzpunkte, ausserhalb
    )
    ausgabe.mkdir(parents=True, exist_ok=True)
    daten = ausgabe / "daten"
    daten.mkdir(exist_ok=True)

    # (Pfad unter daten/, Beschreibung, Inhalt)
    schreiben: list[tuple[str, str, dict]] = []
    if bestand is not None:
        fc = bestand_geojson(bestand, organisationen=organisationen, versionen=versionen)
        if ars_von:
            for f in fc["features"]:
                if ars := ars_von(*f["geometry"]["coordinates"]):
                    f["properties"]["ars"] = ars
        schreiben.append(("bestand.geojson", "Sportstätten (Datenbestand des Atlas)", fc))
    if organisationen is not None:
        felder = modell.datei_felder(modell.Organisation)
        eintraege = [
            {k: o[k] for k in felder if o.get(k) not in (None, "", [])} for o in organisationen
        ]
        schreiben.append(
            (
                "organisationen.json",
                "Organisationen: Eigentümer, Betreiber, Nutzer",
                {"eintraege": eintraege},
            )
        )
    if sportkomplexe is not None:
        schreiben.append(
            (
                "sportkomplexe.json",
                "Sportkomplexe (Klammer um mehrere Sportstätten)",
                {"eintraege": [komplex_kurz(k) for k in sportkomplexe]},
            )
        )
    if stuetzpunkte is not None:
        schreiben.append(
            (
                "stuetzpunkte.json",
                "Stützpunkte des Leistungssports",
                {
                    "eintraege": [
                        {k: v for k, v in sp.items() if v not in (None, "", [])}
                        for sp in stuetzpunkte
                    ]
                },
            )
        )
    # Datenmodell: Felder, Regeln und Beschriftungen für Formular, Popup und Übersicht; dazu
    # das Land (Name für die Gebietsauswahl und Meldungen, Postleitzahlen für den Hinweis „PLZ“)
    schema = modell.schema()
    schema["atlas"]["land"] = {
        "kuerzel": land().kuerzel,
        "name": land().name,
        "plz": list(land().plz),
    }
    if datenstand:
        schema["atlas"]["datenstand"] = datenstand
    schreiben.append(("schema.json", "Datenmodell (JSON Schema)", schema))
    schreiben += [
        ("datenmodell.json", "Datenmodell: Begriffe, Klassen, Attribute", modell.datenmodell()),
        ("vorschlagsformat.json", "Format der Vorschläge", modell.vorschlagsformat()),
    ]
    (daten / linkml.DATEI).write_bytes(linkml.roh())  # zum Herunterladen im Reiter „Datenmodell“
    if gebiete:
        schreiben.append(
            (
                "gebiete.json",
                "Verzeichnis der Gebiete (Auswahlliste)",
                {"eintraege": gb.index(gebiete)},
            )
        )
        for ebene in gb.EBENEN:
            schreiben.append(
                (
                    f"gebiete_{ebene}.geojson",
                    f"Umrisse: {gb.EBENEN_TEXT[ebene]} (VG250, BKG)",
                    gb.umrisse(gebiete, ebene),
                )
            )
        schreiben.append(
            ("gebiete_land.geojson", "Umriss des Landes (Maske der Karte)", gb.land(gebiete))
        )
    elif (daten / "gebiete.json").exists():
        (daten / "gebiete.json").unlink()  # sonst zeigt die Karte eine veraltete Auswahl

    verzeichnisse = {}
    for bereich, ergebnisse in zip(BEREICHE, (abgleich, analysen), strict=True):
        verzeichnisse[bereich], dateien = _bereich(daten, bereich, ergebnisse or {})
        schreiben += dateien

    entfernt: Counter = Counter()
    liste = []
    for pfad, text, obj in schreiben:
        if "features" in obj:
            obj, weg = oeffentlich(obj)
            entfernt += weg
        (daten / pfad).parent.mkdir(parents=True, exist_ok=True)
        liste.append((pfad, text, _anzahl(obj), _schreibe_json(daten / pfad, obj)))
    for bereich, verzeichnis in verzeichnisse.items():
        if verzeichnis:
            (daten / bereich).mkdir(exist_ok=True)
            _schreibe_json(daten / bereich / "index.json", {bereich: list(verzeichnis.values())})

    lokal = leaflet_laden and leaflet_lokal(ausgabe / "vendor" / "leaflet")
    web.kopiere_app(ausgabe / "app")
    (ausgabe / "index.html").write_text(
        web.html_seite(titel, quellenvermerk, leaflet="vendor/leaflet" if lokal else web.LEAFLET),
        encoding="utf-8",
    )
    konfig_vorlage = False
    if konfig is not None and konfig.exists():
        shutil.copy2(konfig, ausgabe / KONFIG)
    elif not (ausgabe / KONFIG).exists():
        (ausgabe / KONFIG).write_text(web.konfig_vorlage(titel), encoding="utf-8")
        konfig_vorlage = True
    (daten / "index.html").write_text(
        download_seite(titel, quellenvermerk, liste), encoding="utf-8"
    )
    (ausgabe / "handbuch.html").write_text(handbuch_seite(titel), encoding="utf-8")
    (ausgabe / ".nojekyll").write_text("", encoding="utf-8")
    return {
        "dateien": liste,
        "entfernt": dict(entfernt),
        "leaflet_lokal": lokal,
        "konfig_vorlage": konfig_vorlage,
        "ausserhalb": len(ausserhalb),
        "gesamt": sum(f.stat().st_size for f in ausgabe.rglob("*") if f.is_file()),
    }
