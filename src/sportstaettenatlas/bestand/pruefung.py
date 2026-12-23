"""Prüfungen über das Datenmodell hinaus – Auffälligkeiten für daten/regelverstoesse.csv.

Das Datenmodell (modell/) prüft jeden Datensatz für sich: Pflichtfelder, Formate,
Auswahllisten, Nachkommastellen, `braucht` und `teil_von`. Seine Hinweis-Regeln
(modell/hinweise.py: Sanierung, Licht, PLZ, Organisation im Verzeichnis, Größe eines
Sportkomplexes …) wertet `pruefe` hier für jedes Objekt aus – mit dem Verzeichnis der
Organisationen, der übergeordneten Sportstätte und den Mitgliedern eines Sportkomplexes. Hier
selbst stehen nur Prüfungen, die mehr brauchen: die Verwaltungsgebiete, andere Sportstätten
(Doppelungen, gleiche Koordinate, Schreibweisen) und Verweise auf Dateien. Alle laufen offline
über den ganzen Bestand (wenige Sekunden) und melden nur; sie ändern nichts an den Daten. Die Liste der Prüfungen steht in README.md
(„Prüfungen“).

Ergebnis: Liste (Datei, Meldung); die Meldung beginnt wie die des Modells mit dem Feld.
"""

from __future__ import annotations

import datetime as dt
import itertools
import json
import math
import re
from collections import Counter, defaultdict
from collections.abc import Iterable
from datetime import date
from functools import cache
from pathlib import Path

from .. import modell
from ..hilfen import als_liste as _liste
from ..hilfen import land
from ..modell.hinweise import abstand_m, finde_hinweise, norm_name
from .ablage import (
    OHNE_KREIS,
    OUTSIDE,
    STILLGELEGT,
    STILLGELEGT_STATUS,
    _laender,
    _staetten_ordner,
    falsch_einsortiert,
    komplex_dateien,
    komplex_kreis,
    kreis_ordner,
    lies_sportkomplexe,
    lies_stillgelegte,
    lies_stuetzpunkte,
    org_dateien,
    org_schluessel,
    org_verzeichnis,
    stuetzpunkt_dateien,
)
from .gebiete import EBENEN, Zuordnung, _ringe, schluessel

NAH_M = modell.PRUEFUNG["nah_m"]  # Doppelung: höchstens so weit auseinander …
ORT_TOLERANZ_M = modell.PRUEFUNG["ort_toleranz_m"]  # Ort: VG250 generalisiert (auch im Formular)
AEHNLICH = modell.PRUEFUNG["aehnlich"]  # … und mindestens so ähnliche Namen (auch im Formular)
GLEICHE_LAGE_AB = 3  # so viele Sportstätten auf exakt einer Koordinate: wohl ein Ersatzwert
RECHTSFORM = re.compile(modell.PRUEFUNG["rechtsform"])  # nach norm_name; zählt nicht


# --- Hilfen ---------------------------------------------------------------------------------


def aehnlich(a, b) -> float:
    """Wie aehnlich in webseite/app/lib/vergleich.js: Dice-Koeffizient der Buchstabenpaare (0 … 1)."""

    def paare(s):
        t = f" {norm_name(s)} "
        return Counter(t[i : i + 2] for i in range(len(t) - 1))

    if not norm_name(a) or not norm_name(b):
        return 0.0
    x, y = paare(a), paare(b)
    n = sum(x.values()) + sum(y.values())
    return 2 * sum((x & y).values()) / n if n else 0.0


@cache
def _ort_kern(t: str) -> str:  # wie ortKern in webseite/app/lib/vergleich.js
    """„Koblenz, Stadt“, „Berg (Pfalz)“, „Stadt Daun“ → „koblenz“, „berg“, „daun“."""
    t = re.sub(r"\(.*?\)|,.*$", "", str(t or ""))
    return " ".join(
        w for w in norm_name(t).split() if w not in ("stadt", "gemeinde", "ortsgemeinde")
    )


def ort_passt(ort: str, gemeinde: str) -> bool:  # wie ortPasst (vergleich.js)
    """Passt der Ort der Adresse zur Gemeinde an der Koordinate? Auch Ortsteile, die mit dem
    Gemeindenamen beginnen („Koblenz-Metternich“), und Gemeinden mit Zusatz zählen."""
    o, g = _ort_kern(ort), _ort_kern(gemeinde)
    if not o or not g:
        return True
    return o == g or o.split()[0] == g.split()[0] or g in o.split() or o in g.split()


def _lage(d: dict) -> tuple[float, float] | None:
    lage = d.get("lage") or {}
    try:
        return float(lage["lat"]), float(lage["lon"])
    except (KeyError, TypeError, ValueError):
        return None


# --- die Prüfungen --------------------------------------------------------------------------


def abstand_zum_rand_m(lon: float, lat: float, geom: dict) -> float:
    """Kürzester Abstand eines Punkts zur Grenze einer Fläche, in Metern (genähert)."""
    k = math.cos(math.radians(lat))
    best = math.inf
    for polygon in _ringe(geom):
        for ring in polygon:
            for (ax, ay), (bx, by) in itertools.pairwise(ring):
                ax, bx, px = ax * k, bx * k, lon * k
                dx, dy = bx - ax, by - ay
                t = ((px - ax) * dx + (lat - ay) * dy) / (dx * dx + dy * dy or 1)
                t = min(1.0, max(0.0, t))
                best = min(best, math.hypot(px - ax - t * dx, lat - ay - t * dy))
    return best * 111_320


class Gebiete:
    """Verwaltungsgebiete aus VG250: Gemeinde an einem Punkt, Namen und Flächen je Schlüssel."""

    def __init__(self, gebiete: dict):
        self.von = Zuordnung(gebiete.get("gemeinde") or {}).ars
        self.name: dict[str, str] = {}  # Gemeinde-ARS → Name
        self.flaeche: dict[str, dict] = {}  # Schlüssel jeder Ebene (5, 9, 12 Stellen) → Fläche
        for ebene in EBENEN:
            for f in (gebiete.get(ebene) or {}).get("features", []):
                p = f.get("properties") or {}
                if p.get("ars"):
                    k = schluessel(ebene, p["ars"])
                    self.flaeche.setdefault(k, f.get("geometry"))
                    if ebene == "gemeinde":
                        self.name[k] = p.get("name", "")

    def abstand_zu(self, ort: str, lon: float, lat: float) -> float | None:
        """Abstand zur nächsten Gemeinde, deren Name zu `ort` passt; None, wenn keine passt."""
        ars = [a for a, n in self.name.items() if ort_passt(ort, n)]
        return min((abstand_zum_rand_m(lon, lat, self.flaeche[a]) for a in ars), default=None)


def _entfernung(m: float) -> str:
    return f"{m / 1000:.1f} km".replace(".", ",") if m >= 1000 else f"{m:.0f} m"


def ort_und_land(st: dict, gemeinden: Gebiete) -> Iterable[str]:
    lage = _lage(st)
    if lage is None:
        return
    lat, lon = lage
    ars = gemeinden.von(lon, lat)
    if ars is None:
        yield (
            f"lage: liegt in keiner Gemeinde von {land().name} (nicht auf der Karte) – Lage "
            "korrigieren oder nach daten/outside/<Land>/ verschieben"
        )
        return
    ort = (st.get("adresse") or {}).get("ort")
    gemeinde = gemeinden.name.get(ars, "")
    if not ort or not gemeinde or ort_passt(ort, gemeinde):
        return
    d = gemeinden.abstand_zu(ort, lon, lat)
    if d is None:
        yield f"adresse.ort: „{ort}“ ist keine Gemeinde, die Koordinate liegt in {gemeinde}"
    elif d > ORT_TOLERANZ_M:
        yield (
            f"adresse.ort: „{ort}“, die Koordinate liegt aber in {gemeinde}, "
            f"{_entfernung(d)} außerhalb von {re.sub(r',.*$', '', ort).strip()}"
        )


def eigentum_der_kommune(st: dict, verzeichnis: dict, gebiete: Gebiete) -> Iterable[str]:
    """Eine Kommune als Eigentümer: die Sportstätte liegt in ihrem Gebiet (Verbandsgemeinde und
    Landkreis: im ganzen Gebiet) oder höchstens ORT_TOLERANZ_M davor."""
    o = (
        verzeichnis.get(org_schluessel(st.get("eigentuemer") or ""))
        if st.get("eigentuemer")
        else None
    )
    lage = _lage(st)
    if not o or not o.get("ars") or lage is None:
        return
    ars = gebiete.von(lage[1], lage[0])
    if ars is None or ars.startswith(o["ars"]):
        return
    flaeche = gebiete.flaeche.get(o["ars"])
    d = abstand_zum_rand_m(lage[1], lage[0], flaeche) if flaeche else None
    if d is None or d > ORT_TOLERANZ_M:
        wo = gebiete.name.get(ars, ars)
        weit = f", {_entfernung(d)} außerhalb" if d is not None else ""
        yield f"eigentuemer: „{o['name']}“, die Sportstätte liegt aber in {wo}{weit}"


def gleiche_lage(bestand: list[dict]) -> dict[str, int]:
    """Sportstätte → Zahl der Sportstätten auf genau ihrer Koordinate (ab GLEICHE_LAGE_AB)."""
    zahl = Counter(_lage(st) for st in bestand if _lage(st))
    return {
        st["id"]: zahl[_lage(st)] for st in bestand if zahl.get(_lage(st), 0) >= GLEICHE_LAGE_AB
    }


def _sportart_kern(s) -> str:
    return norm_name(s).replace(" ", "")  # „Beach-Volleyball“ = „Beachvolleyball“


def sportart_kerne(bestand: list[dict]) -> dict[str, str]:
    """Kern (klein, ohne Leer- und Sonderzeichen) → Schreibweise jeder Sportart im Bestand."""
    return {
        _sportart_kern(s): s
        for st in bestand
        for x in [st, *(st.get("anlagen") or [])]
        for s in _liste(x.get("sportarten"))
        if isinstance(s, str) and _sportart_kern(s)
    }


def name_nur_sportart(st: dict, kerne: dict[str, str]) -> Iterable[str]:
    """Heißt eine Sportstätte nur wie eine Sportart (z. B. „Segeln“)?"""
    name = st.get("name")
    if isinstance(name, str) and (s := kerne.get(_sportart_kern(name))):
        yield f"name: „{name}“ ist nur die Sportart „{s}“ – bitte einen eigenen Namen (z. B. mit Ort oder Verein)"


def sportarten_schreibweisen(bestand: list[dict]) -> dict[str, tuple[str, int]]:
    """Seltenere Schreibweise einer Sportart → (häufigste Schreibweise, wie oft)."""
    zahl = Counter(
        s
        for st in bestand
        for x in [st, *(st.get("anlagen") or [])]
        for s in _liste(x.get("sportarten"))
        if isinstance(s, str)
    )
    gruppen: dict[str, list[str]] = defaultdict(list)
    for s in zahl:
        gruppen[_sportart_kern(s)].append(s)
    out: dict[str, tuple[str, int]] = {}
    for namen in gruppen.values():
        if len(namen) > 1:
            haeufig = max(namen, key=lambda n: (zahl[n], n))
            out |= {n: (haeufig, zahl[haeufig]) for n in namen if n != haeufig}
    return out


def org_kern(name) -> str:
    """Wie orgKern in webseite/app/daten/organisationen.js: norm_name ohne Rechtsform („TuS Berg e.V.“ → „tus berg“)."""
    return " ".join(RECHTSFORM.sub(" ", norm_name(name)).split())


def fast_gleiche_organisationen(organisationen: list[dict]) -> Iterable[tuple[dict, dict]]:
    """Paare mit sehr ähnlichem Namen (ohne Rechtsform wie „e.V.“). Gebietskörperschaften
    (mit Regionalschlüssel) werden nicht untereinander verglichen – ihre Namen sind amtlich –,
    Vereine mit LSB-Nummer auch nicht: Der LSB führt sie als verschiedene."""
    ohne_ars = [o for o in organisationen if not o.get("ars")]
    alle = [*ohne_ars, *(o for o in organisationen if o.get("ars"))]  # Reihenfolge der Paare
    for i, j in _aehnliche_paare([org_kern(o.get("name")) for o in alle], AEHNLICH):
        a, b = alle[i], alle[j]
        if i < len(ohne_ars) and not (a.get("lsb_nummer") and b.get("lsb_nummer")):
            yield a, b  # zwei Vereine mit LSB-Nummer sind verschiedene


def _aehnliche_paare(namen: list[str], schwelle: float) -> list[tuple[int, int]]:
    """Alle (i, j) mit i < j und aehnlich(namen[i], namen[j]) >= schwelle – ohne jedes Paar zu
    vergleichen (Präfix-Filter: zwei ähnliche Namen teilen eines ihrer seltensten
    Buchstabenpaare). Gleiches Ergebnis wie der Vergleich aller Paare, für Tausende Namen."""
    marken: list[list[tuple[str, int]]] = []  # Buchstabenpaare, mehrfache durchgezählt
    for n in namen:
        t = f" {norm_name(n)} "
        zaehler: Counter = Counter()
        m = []
        if norm_name(n):
            for k in range(len(t) - 1):
                zaehler[t[k : k + 2]] += 1
                m.append((t[k : k + 2], zaehler[t[k : k + 2]]))
        marken.append(m)
    haeufig = Counter(x for m in marken for x in m)
    mengen = [set(m) for m in marken]  # einmal als Menge, statt bei jedem Vergleich neu
    index: dict[tuple[str, int], list[int]] = defaultdict(list)
    paare = set()
    for i in sorted(range(len(namen)), key=lambda i: len(marken[i])):
        m = sorted(marken[i], key=lambda x: (haeufig[x], x))
        if not m:
            continue
        # Dice >= s heißt: gemeinsam >= s/(2-s) · |m|, also teilen sie eines der ersten Paare
        praefix = len(m) - math.ceil(schwelle / (2 - schwelle) * len(m) - 1e-9) + 1
        kandidaten = {j for x in m[:praefix] for j in index[x]}
        menge = mengen[i]
        lm = len(m)
        for j in kandidaten:
            lj = len(marken[j])
            # Dice-Obergrenze ist 2·min/(lm+lj); liegt sie schon unter der Schwelle, kann der
            # Schnitt sie nicht erreichen – dann den teuren Mengenschnitt sparen.
            if 2 * min(lm, lj) < schwelle * (lm + lj):
                continue
            gemeinsam = len(menge & mengen[j])
            if 2 * gemeinsam / (lm + lj) >= schwelle:
                paare.add((min(i, j), max(i, j)))
        for x in m[:praefix]:
            index[x].append(i)
    return sorted(paare)


def _doppelt(a: dict, b: dict) -> bool:
    """Namen ähnlich genug für eine Doppelung? Im selben Sportkomplex nur bei gleichem Namen
    (bis auf Groß- und Kleinschreibung und Leerzeichen) – dort ist „Halle 1“ neben „Halle 2“
    gewollt – und gleicher Kategorie: Tennisplätze und Sportplatz eines Komplexes unter seinem
    Namen sind keine Doppelung (so im Altsystem angelegt)."""
    if a.get("sportkomplex") and a.get("sportkomplex") == b.get("sportkomplex"):
        if a.get("kategorie") and b.get("kategorie") and a["kategorie"] != b["kategorie"]:
            return False
        return bool(org_schluessel(a.get("name"))) and org_schluessel(
            a.get("name")
        ) == org_schluessel(b.get("name"))
    return aehnlich(a.get("name"), b.get("name")) >= AEHNLICH


def doppelungen(bestand: list[dict]) -> Iterable[tuple[dict, dict, float]]:
    """Paare von Sportstätten mit ähnlichem Namen (_doppelt), höchstens NAH_M auseinander."""
    zelle = 0.001  # Grad, etwa 70–110 m: Nachbarn liegen in derselben oder einer Nachbarzelle
    gitter: dict[tuple[int, int], list[tuple[dict, float, float]]] = defaultdict(list)
    for st in bestand:
        if lage := _lage(st):
            gitter[(int(lage[0] // zelle), int(lage[1] // zelle))].append((st, *lage))
    for (gx, gy), hier in gitter.items():
        for dx in (0, 1):
            for dy in (-1, 0, 1) if dx else (0, 1):
                dort = hier if (dx, dy) == (0, 0) else gitter.get((gx + dx, gy + dy), [])
                for i, (a, la, oa) in enumerate(hier):
                    for b, lb, ob in dort[i + 1 :] if dort is hier else dort:
                        d = abstand_m(la, oa, lb, ob)
                        if d <= NAH_M and _doppelt(a, b):
                            yield a, b, d


def profil() -> dict:
    """Grenzwerte der Hinweis-Regeln (modell.PRUEFUNG) mit den Angaben des Landes
    (Postleitzahlen, Name); im Formular dasselbe aus schema.json (atlas.pruefung, atlas.land)."""
    return {**modell.PRUEFUNG, "plz": list(land().plz), "land": land().name}


def _finde(verzeichnis: dict):
    return lambda name: verzeichnis.get(org_schluessel(name))


def sportkomplexe(
    bestand: list[dict], komplexe: list[dict], kontext: dict | None = None
) -> Iterable[tuple[str, str, str]]:
    """(id einer Sportstätte oder eines Komplexes, Prüfung, Meldung): Verweis auf einen
    Komplex, den es nicht gibt; die Hinweis-Regeln des Sportkomplexes (zu wenige Sportstätten,
    zu weit verstreut, Adresse) mit seinen Sportstätten."""
    nach_id = {k["id"]: k for k in komplexe}
    mitglieder: dict[str, list[dict]] = defaultdict(list)
    for st in bestand:
        kid = st.get("sportkomplex")
        if not kid:
            continue
        if kid in nach_id:
            mitglieder[kid].append(st)
        else:
            yield st["id"], "Sportkomplex", f"sportkomplex: {kid} gibt es nicht"
    for k in komplexe:
        lagen = [
            {"lat": la[0], "lon": la[1]} if (la := _lage(x)) else {}
            for x in mitglieder.get(k["id"], [])
        ]
        kontext_ = {"profil": profil(), **(kontext or {}), "mitglieder": lagen}
        for pruefung, m in finde_hinweise(modell.Sportkomplex, k, kontext_):
            if not (k.get("_land") == OUTSIDE and pruefung == "PLZ"):
                yield k["id"], pruefung, m


def stuetzpunkte(
    stuetzpunkte: list[dict],
    bestand: list[dict],
    komplexe: list[dict],
    verzeichnis: dict,
    heute: date | None = None,
    stillgelegt: dict[str, str] | None = None,
) -> Iterable[tuple[str, str, str]]:
    """(id des Stützpunkts, Prüfung, Meldung): Verweis auf eine Sportstätte oder einen
    Sportkomplex, den es nicht gibt, oder auf eine stillgelegte Sportstätte (`stillgelegt`:
    ID → Name); die Hinweis-Regeln des Stützpunkts (Anerkennung
    abgelaufen, Sportstätte doppelt über ihren Sportkomplex, Träger nicht im Verzeichnis)."""
    heute = heute or dt.datetime.now(dt.UTC).date()
    ids = {st["id"] for st in bestand}
    komplex_von = {st["id"]: st.get("sportkomplex") for st in bestand}
    namen = {k["id"]: k.get("name") for k in komplexe}
    kontext = {
        "profil": profil(),
        "finde": _finde(verzeichnis),
        "heute": heute.isoformat(),
        "komplex_von": komplex_von.get,
        "komplex_name": lambda kid: namen.get(kid, kid),
    }
    for sp in stuetzpunkte:
        for sid in sp.get("sportstaetten") or []:
            if stillgelegt and sid in stillgelegt and sid not in ids:
                yield (
                    sp["id"],
                    "Verweis auf stillgelegte Sportstätte",
                    f"sportstaetten: „{stillgelegt[sid]}“ ({sid}) ist stillgelegt – "
                    + "aus dem Stützpunkt nehmen",
                )
            elif sid not in ids:
                yield (
                    sp["id"],
                    "Stützpunkt-Verweis",
                    f"sportstaetten: Sportstätte {sid} gibt es nicht",
                )
        for kid in sp.get("sportkomplexe") or []:
            if kid not in namen:
                yield (
                    sp["id"],
                    "Stützpunkt-Verweis",
                    f"sportkomplexe: Sportkomplex {kid} gibt es nicht",
                )
        for pruefung, m in finde_hinweise(
            modell.Stuetzpunkt, {**sp, "gueltig_bis": _text(sp.get("gueltig_bis"))}, kontext
        ):
            yield sp["id"], pruefung, m


def _text(w):
    return w.isoformat() if isinstance(w, date) else w


# --- alles zusammen -------------------------------------------------------------------------


DATENMODELL = "Datenmodell"  # Prüfung der Meldungen aus modell/ (Pflichtfelder, Formate …)
DATENMODELL_TEXT = (
    "Die Regeln des Datenmodells: Pflichtfelder, Formate, Auswahllisten, mindestens 4 "
    "Nachkommastellen bei Koordinaten, `braucht`, `teil_von`."
)
# die Prüfungen dieser Datei, wie sie in der Spalte „pruefung“ heißen: Name → (Beschreibung,
# ob sie als Hinweis-Regel im Datenmodell steht – dann rechnet sie auch das Formular). README.md
# („Prüfungen“) nennt sie genauso (tests/test_validate.py), die Webseite zeigt sie im Reiter
# Datenabgleich → Regelverstöße.
PRUEFUNGEN: dict[str, tuple[str, bool]] = {
    "Organisation": (
        "Betreiber, Eigentümer und Nutzer stehen im Verzeichnis der Organisationen.",
        True,
    ),
    "Art der Organisation": (
        "`betreiber_typ`/`eigentuemer_typ` widerspricht nicht der Art im Verzeichnis.",
        True,
    ),
    "Eigentum der Kommune": (
        "Eine Kommune als Eigentümer – die Sportstätte liegt in ihrem Gebiet (höchstens 250 m davor).",
        False,
    ),
    "Ort": (
        "Die Koordinate liegt in der Gemeinde aus `adresse.ort` oder höchstens 250 m davor (VG250 ist vereinfacht).",
        False,
    ),
    "Lage im Land": (
        "Die Koordinate liegt in einer Gemeinde des Landes.",
        False,
    ),
    "Kreis-Ordner": (
        "Sportstätte und Sportkomplex liegen im Ordner ihres Kreises (`einordnen` verschiebt).",
        False,
    ),
    "Stillgelegt im Bestand": (
        "Eine Sportstätte mit Betriebsstatus „stillgelegt/geschlossen“ liegt unter `daten/stillgelegt/` (`einordnen` verschiebt).",
        False,
    ),
    "Gleiche Koordinate": (
        "Höchstens zwei Sportstätten auf genau derselben Koordinate (sonst wohl ein Ersatzwert; im selben Sportkomplex wohl dessen Lage).",
        False,
    ),
    "Doppelung": (
        "Keine zwei Sportstätten mit ähnlichem Namen näher als 60 m (Regel wie im Formular); im selben Sportkomplex nur bei gleichem Namen.",
        False,
    ),
    "PLZ": (
        "Die Postleitzahl beginnt wie eine im Land (Sportstätten und Sportkomplexe).",
        True,
    ),
    "Straße und Hausnummer": (
        "Keine Hausnummer in der Straße, keine Hausnummer ohne Straße.",
        True,
    ),
    "Sanierung": (
        "Die letzte Sanierung liegt nicht vor dem Baujahr.",
        True,
    ),
    "Stilllegung": (
        "Das Jahr der Stilllegung liegt nicht vor dem Baujahr.",
        True,
    ),
    "Baujahr": (
        "Keine Sportanlage ist älter als ihre Sportstätte (gleiches Jahr ist in Ordnung, fehlende Jahre zählen nicht).",
        True,
    ),
    "Anlagentyp": (
        "Kein Feld ist befüllt, das nicht zum Typ der Sportanlage passt (Annotation `felder` am Typ).",
        True,
    ),
    "Kategorie": (
        "Kein Feld ist befüllt, das nicht zur Sportstättenkategorie passt (`KATEGORIE_MERKMALE`).",
        True,
    ),
    "Wettkampfanlage": (
        "Eine Wettkampfanlage Typ A/B/C (am Sportplatz) hat eine Rundlaufbahn als Anlage.",
        True,
    ),
    "Typische Anlage": (
        "Jede Sportstätte hat mindestens eine Sportanlage, und mindestens eine hat einen Typ, der für ihre Kategorie typisch ist (Reiter „Datenmodell“, Begriffe). Typen ohne Zuordnung zählen nicht als Verstoß.",
        True,
    ),
    "Sportarten": (
        "Die Sportarten einer Anlage stehen auch bei ihrer Sportstätte.",
        True,
    ),
    "Schreibweise der Sportarten": (
        "Keine Varianten wie „Fussball“ neben „Fußball“.",
        False,
    ),
    "Name nur Sportart": (
        "Eine Sportstätte heißt nicht nur wie eine Sportart (z. B. „Segeln“).",
        False,
    ),
    "Licht": (
        "Kein Lux-Wert oder Leuchtmittel, wenn Flutlicht „nein“ ist.",
        True,
    ),
    "Fläche": (
        "Weicht höchstens 25 % von Länge × Breite ab.",
        True,
    ),
    "Betriebsstatus": (
        (
            "Keine Öffnungsstunden, wenn die Anlage stillgelegt ist; ein Jahr der Stilllegung "
            "nur, wenn die Sportstätte stillgelegt ist."
        ),
        True,
    ),
    "Organisation ohne Art": (
        "Jede Organisation im Verzeichnis hat eine Art.",
        True,
    ),
    "Fast gleiche Organisationen": (
        "Keine zwei Einträge mit fast gleichem Namen (ohne Rechtsform wie „e.V.“); zwei Vereine mit LSB-Nummer gelten als verschieden.",
        False,
    ),
    "Sportkomplex": (
        "Der Sportkomplex in `sportkomplex` gibt es.",
        False,
    ),
    "Kleiner Sportkomplex": (
        "Zu jedem Sportkomplex gehören mindestens zwei Sportstätten.",
        True,
    ),
    "Ausdehnung des Sportkomplexes": (
        "Seine Sportstätten liegen höchstens 1 km auseinander.",
        True,
    ),
    "Stützpunkt abgelaufen": (
        "`gueltig_bis` eines Stützpunkts liegt nicht in der Vergangenheit.",
        True,
    ),
    "Stützpunkt-Verweis": (
        "Die Sportstätten und Sportkomplexe eines Stützpunkts gibt es.",
        False,
    ),
    "Verweis auf stillgelegte Sportstätte": (
        "Kein Stützpunkt nennt eine stillgelegte Sportstätte, und keine gehört noch zu einem Sportkomplex.",
        False,
    ),
    "Stützpunkt doppelt": (
        "Eine Sportstätte steht nicht zusätzlich einzeln drin, wenn ihr Sportkomplex schon dazugehört.",
        True,
    ),
    "Träger des Stützpunkts": (
        "Der Träger steht im Verzeichnis der Organisationen.",
        True,
    ),
}


def pruefe(
    bestand: list[dict],
    organisationen: list[dict],
    gebiete: dict | None,
    daten: Path,
    fortschritt: bool = False,
    desc: str = "Bestand prüfen",
) -> list[tuple[str, str, str]]:
    """Alle Prüfungen über den Bestand → (Datei, Prüfung, Meldung); die Namen der Prüfungen
    sind die aus README.md. `gebiete`: Verwaltungsgebiete (gebiete.lade); ohne entfallen die
    Prüfungen, die sie brauchen (Ort, Land, Kreis-Ordner, Eigentum). Mit `fortschritt` ein
    Balken (tqdm, auf stderr) über die Sportstätten, mit `desc` als Beschriftung."""
    ordner = {k: v for land in _laender(daten) for k, v in _staetten_ordner(land).items()}
    org_datei = {p.stem: str(p) for p in org_dateien(daten)}
    komplexe = lies_sportkomplexe(daten)
    komplex_datei = {p.stem: str(p) for p in komplex_dateien(daten)}
    komplex_name = {k["id"]: k.get("name") for k in komplexe}
    stillgelegte = lies_stillgelegte(daten)

    def datei(st: dict, anlage: dict | None = None) -> str:
        o = ordner.get(str(st.get("id")), Path(daten) / "?" / str(st.get("id")))
        return str(o / (f"{anlage.get('id')}.json" if anlage else f"{o.name}_meta.json"))

    verzeichnis = org_verzeichnis(organisationen)
    kontext = {"profil": profil(), "finde": _finde(verzeichnis)}
    gebiete_ = Gebiete(gebiete) if gebiete else None
    gleich = gleiche_lage(bestand)
    komplexe_je_lage: dict[tuple[float, float] | None, set] = defaultdict(
        set
    )  # Koordinate → Sportkomplexe dort
    for st in bestand:
        if st["id"] in gleich:
            komplexe_je_lage[_lage(st)].add(st.get("sportkomplex"))
    schreibweise = sportarten_schreibweisen(bestand)
    kerne = sportart_kerne(bestand)

    def sportarten(x: dict) -> Iterable[str]:
        for s in _liste(x.get("sportarten")):
            if s in schreibweise:
                haeufig, n = schreibweise[s]
                yield f"sportarten: „{s}“ – sonst meist „{haeufig}“ ({n}×)"

    def ort(st: dict) -> Iterable[tuple[str, str]]:  # Ort und Land aus einer Prüfung
        if gebiete_ is None:
            return
        for m in ort_und_land(st, gebiete_):
            yield ("Lage im Land" if m.startswith("lage:") else "Ort"), m

    out: list[tuple[str, str, str]] = []
    lauf = bestand
    if fortschritt and bestand:
        from tqdm import tqdm

        lauf = tqdm(bestand, desc=desc, unit=" Sportstätte", dynamic_ncols=True)
    for st in lauf:
        draussen = st.get("_land") == OUTSIDE  # außerhalb des Landes: keine Prüfungen des Landes
        meldungen: list[tuple[str, str]] = [
            *(
                (p, m)
                for p, m in finde_hinweise(modell.Sportstaette, st, kontext)
                if not (draussen and p == "PLZ")
            ),
            *(("Schreibweise der Sportarten", m) for m in sportarten(st)),
            *(("Name nur Sportart", m) for m in name_nur_sportart(st, kerne)),
        ]
        if st.get("betriebsstatus") == STILLGELEGT_STATUS:
            m = f"betriebsstatus: {STILLGELEGT_STATUS} – gehört nach daten/{STILLGELEGT}/ (einordnen)"
            meldungen.append(("Stillgelegt im Bestand", m))
        if st["id"] in gleich:
            n = gleich[st["id"]]
            dort = komplexe_je_lage[_lage(st)]
            if len(dort) == 1 and (kid := next(iter(dort))):
                m = (
                    f"lage: Koordinate teilen sich {n} Sportstätten des Sportkomplexes "
                    f"„{komplex_name.get(kid, kid)}“ – vermutlich seine Lage, bitte einzeln verorten"
                )
            else:
                m = f"lage: Koordinate teilen sich {n} Sportstätten – Ersatzwert?"
            meldungen.append(("Gleiche Koordinate", m))
        if gebiete_ and not draussen:
            meldungen += [
                *ort(st),
                *(
                    ("Eigentum der Kommune", m)
                    for m in eigentum_der_kommune(st, verzeichnis, gebiete_)
                ),
            ]
        out += [(datei(st), p, m) for p, m in meldungen]
        for a in st.get("anlagen") or []:
            meldungen = [
                *finde_hinweise(modell.Sportanlage, a, {**kontext, "oben": st}),
                *(("Schreibweise der Sportarten", m) for m in sportarten(a)),
            ]
            out += [(datei(st, a), p, m) for p, m in meldungen]
    for a, b, d in doppelungen(bestand):
        for x, y in ((a, b), (b, a)):
            kat = y.get("kategorie") or "ohne Kategorie"
            text = f"„{y.get('name')}“ ({kat}, {y.get('id')}), {d:.0f} m entfernt"
            out.append((datei(x), "Doppelung", f"name: ähnlich wie {text} – Doppelung?"))
    sp_datei = {p.stem: str(p) for p in stuetzpunkt_dateien(daten)}
    namen_still = {st["id"]: st.get("name") or "" for st in stillgelegte}
    for i, pruefung, m in stuetzpunkte(
        lies_stuetzpunkte(daten), bestand, komplexe, verzeichnis, stillgelegt=namen_still
    ):
        out.append((sp_datei[i], pruefung, m))
    for st in stillgelegte:  # gehört noch zu einem Sportkomplex
        if (kid := st.get("sportkomplex")) and kid in komplex_datei:
            m = (
                f"Sportstätte „{st.get('name') or ''}“ ({st['id']}) ist stillgelegt, gehört aber "
                f"noch dazu – herausnehmen: sportkomplex --entfernen {st['id'][:8]}"
            )
            out.append((komplex_datei[kid], "Verweis auf stillgelegte Sportstätte", m))
    for i, pruefung, m in sportkomplexe(bestand, komplexe, kontext):
        ziel = komplex_datei.get(i) or datei({"id": i})
        out.append((ziel, pruefung, m))
    if gebiete and gebiete.get("kreis"):
        kreis_von = kreis_ordner(gebiete)
        for sid, ist, soll in falsch_einsortiert(bestand, kreis_von):
            m = f"lage: liegt im Kreis {soll}, die Datei aber unter {ist} (einordnen)"
            out.append((str(ordner.get(sid, sid)), "Kreis-Ordner", m))
        for k in komplexe:
            if k.get("_land") == OUTSIDE:
                continue
            if (soll := komplex_kreis(k, bestand, kreis_von)) != k["_ordner"]:
                m = f"Sportkomplex gehört in den Kreis {soll}, die Datei liegt unter {k['_ordner']} (einordnen)"
                out.append((komplex_datei[k["id"]], "Kreis-Ordner", m))
    for o in organisationen:
        out += [
            (org_datei.get(o["id"], o["id"]), p, m)
            for p, m in finde_hinweise(modell.Organisation, o, kontext)
        ]
    for a, b in fast_gleiche_organisationen(organisationen):
        for x, y in ((a, b), (b, a)):
            m = f"name: fast gleich wie „{y['name']}“ ({y['id']}) – doppelt?"
            out.append((org_datei.get(x["id"], x["id"]), "Fast gleiche Organisationen", m))
    return out


def alle_meldungen(
    daten: Path,
    gebiete: dict | None,
    fortschritt: bool = False,
    desc: str = "Bestand prüfen",
) -> list[tuple[str, str, str]]:
    """Alles, was `pruefen` meldet – Regeln des Modells (Prüfung „Datenmodell“) und die
    Prüfungen hier –, für den Bestand unter `daten`, ohne etwas zu schreiben: sortierte Liste
    (Datei, Prüfung, Meldung). Für den Vergleich vor und nach einer Übernahme. `fortschritt`
    und `desc` reicht sie an `pruefe` weiter (Balken über die Sportstätten)."""
    from .ablage import lies_bestand, lies_organisationen

    verstoesse: list = []
    bestand = list(lies_bestand(daten, verstoesse))
    organisationen = lies_organisationen(daten, verstoesse)
    lies_sportkomplexe(daten, verstoesse)
    lies_stuetzpunkte(daten, verstoesse)
    alle = {(str(d), DATENMODELL, m) for d, m in verstoesse}
    return sorted(alle | set(pruefe(bestand, organisationen, gebiete, daten, fortschritt, desc)))


def name_zu(datei: str | Path, cache: dict | None = None) -> str:
    """Lesbarer Name zu einer Datei aus der Liste der Regelverstöße, damit niemand die UUID
    nachschlagen muss: Sportstätte, Sportkomplex, Stützpunkt und Organisation mit ihrem Namen,
    eine Sportanlage mit Typ, Bezeichnung und dem Namen ihrer Sportstätte
    („Großspielfeld „Kunstrasen B“ – Sportplatz Berg“). Leer, wenn die Datei fehlt."""
    cache = {} if cache is None else cache
    pfad = Path(datei)

    def lies(f: Path) -> dict:
        if f not in cache:
            try:
                cache[f] = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                cache[f] = {}
        return cache[f] if isinstance(cache[f], dict) else {}

    d = lies(pfad)
    meta = pfad.parent / f"{pfad.parent.name}_meta.json"
    if pfad == meta or not meta.exists():  # keine Sportanlage
        return str(d.get("name") or "")
    staette = lies(meta).get("name") or ""
    anlage = str(d.get("typ") or "Sportanlage")
    anlage += f" „{d['bezeichnung']}“" if d.get("bezeichnung") else ""
    return f"{anlage} – {staette}" if staette else anlage


def ziel_zu(datei: str | Path) -> dict | None:
    """Wozu eine Datei aus der Liste der Regelverstöße gehört – für den Link ins Formular:
    {"art": sportstaette | sportanlage | sportkomplex | stuetzpunkt | organisation, "id"}; bei
    einer Sportanlage ist id die ihrer Sportstätte, "anlage" die der Anlage. None, wenn der Pfad
    nicht passt."""
    from .ablage import ORGANISATIONEN, SPORTKOMPLEXE, STUETZPUNKTE

    pfad = Path(datei)
    teile = pfad.parts
    if pfad.suffix != ".json":
        return None
    if ORGANISATIONEN in teile:
        return {"art": "organisation", "id": pfad.stem}
    if STUETZPUNKTE in teile:
        return {"art": "stuetzpunkt", "id": pfad.stem}
    if pfad.parent.name == SPORTKOMPLEXE:
        return {"art": "sportkomplex", "id": pfad.stem}
    if pfad.name == f"{pfad.parent.name}_meta.json":
        return {"art": "sportstaette", "id": pfad.parent.name}
    if len(teile) >= 2:
        return {"art": "sportanlage", "id": pfad.parent.name, "anlage": pfad.stem}
    return None


_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")


def fuer_webseite(zeilen: list[tuple[str, str, str, str]], stand: str) -> dict:
    """Liste der Regelverstöße (Datei, Name, Prüfung, Meldung) und die geprüften Regeln für den
    Reiter Datenabgleich → Regelverstöße. Nur, was auch auf der Seite ist: ohne Einträge
    außerhalb des Landes (daten/outside/) und ohne Sportstätten in keiner Gemeinde des Landes
    (ohne-kreis/) – die stehen weiter in daten/erzeugt/regelverstoesse.csv. Eine
    E-Mail-Adresse in einer Meldung wird unkenntlich gemacht (Kontaktdaten kommen nie auf die
    Seite)."""
    regeln = [{"name": DATENMODELL, "beschreibung": DATENMODELL_TEXT, "modell": True}]
    regeln += [{"name": n, "beschreibung": b, "modell": m} for n, (b, m) in PRUEFUNGEN.items()]
    return {
        "stand": stand,
        "regeln": regeln,
        "verstoesse": [
            {
                "datei": str(d),
                "name": name,
                "pruefung": p,
                "meldung": _EMAIL.sub("[E-Mail]", m),
                "ziel": ziel_zu(d),
            }
            for d, name, p, m in zeilen
            if not {OUTSIDE, OHNE_KREIS} & set(Path(d).parts)
        ],
    }
