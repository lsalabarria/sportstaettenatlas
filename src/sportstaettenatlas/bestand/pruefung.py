"""Prüfungen über das Datenmodell hinaus – Auffälligkeiten für daten/regelverstoesse.csv.

Das Datenmodell (modell/) prüft jeden Datensatz für sich: Pflichtfelder, Formate,
Auswahllisten, Nachkommastellen, `braucht` und `teil_von`. Hier stehen Prüfungen, die mehr
brauchen – das Verzeichnis der Organisationen, die Verwaltungsgebiete, andere Sportstätten oder
die Felder je Anlagentyp. Alle laufen offline über den ganzen Bestand (wenige Sekunden) und
melden nur; sie ändern nichts an den Daten. Die Liste der Prüfungen steht in README.md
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
from pathlib import Path

from .. import modell
from ..hilfen import land
from .ablage import (
    OUTSIDE,
    _laender,
    _staetten_ordner,
    falsch_einsortiert,
    komplex_dateien,
    komplex_kreis,
    kreis_ordner,
    lies_sportkomplexe,
    lies_stuetzpunkte,
    org_dateien,
    org_schluessel,
    org_verzeichnis,
    stuetzpunkt_dateien,
)
from .gebiete import EBENEN, Zuordnung, _ringe, schluessel

NAH_M = modell.PRUEFUNG["nah_m"]  # Doppelung: höchstens so weit auseinander …
ORT_TOLERANZ_M = 250  # Ort: VG250 ist generalisiert (1:250 000) – Grenzen weichen so weit ab
AEHNLICH = modell.PRUEFUNG["aehnlich"]  # … und mindestens so ähnliche Namen (auch im Formular)
ROLLEN = ("betreiber", "eigentuemer")
GLEICHE_LAGE_AB = 3  # so viele Sportstätten auf exakt einer Koordinate: wohl ein Ersatzwert
FLAECHE_ABWEICHUNG = 0.25  # Fläche gegenüber Länge × Breite: höchstens 25 % mehr oder weniger
GESCHLOSSEN = ("stillgelegt/geschlossen",)
KOMPLEX_AB = 2  # so viele Sportstätten braucht ein Sportkomplex mindestens
KOMPLEX_AUSDEHNUNG_M = 1000  # Sportstätten eines Komplexes höchstens so weit auseinander  # Betriebsstatus ohne Öffnungszeiten
# eine Zahl am Ende der Straße, die keine Hausnummer ist („Bundesstraße 412“, „K 85“)
STRASSENNUMMER = re.compile(
    r"(bundes|landes|kreis|staats)stra(ss|ß)e\s*\d+$|\b[blk]\s*\d+$|geb(ä|ae)ude\s*\d+$",
    re.IGNORECASE,
)
# Arten, die mit „Stadt/Gemeinde“ (Ebene unbekannt) zusammenpassen
GEMEINDE_EBENEN = {
    "Stadt/Gemeinde",
    "Kreisfreie Stadt",
    "Verbandsgemeinde",
    "Verbandsfreie Gemeinde",
    "Verbandsangehörige Stadt",
    "Ortsgemeinde",
}
RECHTSFORM = re.compile(modell.PRUEFUNG["rechtsform"])  # nach norm_name; zählt nicht


# --- Hilfen ---------------------------------------------------------------------------------


def norm_name(s) -> str:
    """Wie normName in webseite/app/lib/vergleich.js: klein, Umlaute ausgeschrieben, nur a-z, 0-9, Leerzeichen."""
    t = str(s or "").lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        t = t.replace(a, b)
    return " ".join(re.sub(r"[^a-z0-9]+", " ", t).split())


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


def abstand_m(lat1, lon1, lat2, lon2) -> float:
    r = math.pi / 180
    h = (
        math.sin((lat2 - lat1) * r / 2) ** 2
        + math.cos(lat1 * r) * math.cos(lat2 * r) * math.sin((lon2 - lon1) * r / 2) ** 2
    )
    return 12_742_000 * math.asin(math.sqrt(h))


def _ort_kern(t: str) -> str:
    """„Koblenz, Stadt“, „Berg (Pfalz)“, „Stadt Daun“ → „koblenz“, „berg“, „daun“."""
    t = re.sub(r"\(.*?\)|,.*$", "", str(t or ""))
    return " ".join(
        w for w in norm_name(t).split() if w not in ("stadt", "gemeinde", "ortsgemeinde")
    )


def ort_passt(ort: str, gemeinde: str) -> bool:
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


def _liste(v) -> list:
    return v if isinstance(v, list) else [v] if v else []


# --- die Prüfungen --------------------------------------------------------------------------


def organisationen_der_staette(st: dict, verzeichnis: dict) -> Iterable[str]:
    """Betreiber, Eigentümer und Nutzer stehen im Verzeichnis; ihre Art an der Sportstätte
    widerspricht der im Verzeichnis nicht."""
    for rolle in (*ROLLEN, "nutzer"):
        for name in _liste(st.get(rolle)):
            if not isinstance(name, str) or not name.strip():
                continue
            o = verzeichnis.get(org_schluessel(name))
            if o is None:
                yield f"{rolle}: „{name}“ steht nicht im Verzeichnis der Organisationen"
                continue
            typ, im_verzeichnis = st.get(f"{rolle}_typ"), o.get("typ")
            if (
                typ
                and im_verzeichnis
                and typ != im_verzeichnis
                and not (
                    "Stadt/Gemeinde" in (typ, im_verzeichnis)
                    and {typ, im_verzeichnis} <= GEMEINDE_EBENEN
                )
            ):
                yield (
                    f"{rolle}_typ: „{typ}“, im Verzeichnis ist „{o['name']}“ aber "
                    f"„{im_verzeichnis}“"
                )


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


def sanierung(d: dict) -> Iterable[str]:
    bau, san = d.get("baujahr"), d.get("letzte_sanierung")
    if isinstance(bau, int) and isinstance(san, int) and san < bau:
        yield f"letzte_sanierung: {san} liegt vor dem Baujahr {bau}"


def baujahr(st: dict) -> Iterable[tuple[str, str]]:
    """(Anlagen-ID, Meldung) für jede Anlage, die vor ihrer Sportstätte gebaut sein soll;
    ein gleiches Jahr ist in Ordnung, fehlende Jahre werden übersprungen."""
    bau = st.get("baujahr")
    if not isinstance(bau, int):
        return
    for a in st.get("anlagen") or []:
        if isinstance(j := a.get("baujahr"), int) and j < bau:
            yield a.get("id"), f"baujahr: {j} liegt vor dem Baujahr der Sportstätte ({bau})"


def felder_zum_typ(a: dict, bekannte_typen: set[str]) -> Iterable[str]:
    typ = a.get("typ")
    if typ not in bekannte_typen:  # unbekannter Typ: alle Felder erlaubt (wie im Formular)
        return
    for feld, wert in a.items():
        if wert in (None, "", [], {}) or feld not in modell.Sportanlage.model_fields:
            continue
        fuer = modell.fuer_von(feld)
        if fuer and typ not in fuer:
            yield f"{feld}: ist befüllt, gehört aber nicht zum Typ „{typ}“"


def sportarten_der_anlage(a: dict, st: dict) -> Iterable[str]:
    bei_staette = {norm_name(s) for s in _liste(st.get("sportarten"))}
    fehlen = [s for s in _liste(a.get("sportarten")) if norm_name(s) not in bei_staette]
    if fehlen:
        yield f"sportarten: {', '.join(fehlen)} fehlt bei der Sportstätte"


def adresse(st: dict) -> Iterable[str]:
    a = st.get("adresse") or {}
    plz, strasse = str(a.get("plz") or ""), str(a.get("strasse") or "").strip()
    if plz and not plz.startswith(land().plz):
        yield f"adresse.plz: {plz} ist keine Postleitzahl in {land().name}"
    if a.get("hausnummer") and not strasse:
        yield "adresse.hausnummer: angegeben, aber keine Straße"
    if re.search(r"\s\d+\s*[a-z]?$", strasse, re.IGNORECASE) and not STRASSENNUMMER.search(strasse):
        yield f"adresse.strasse: „{strasse}“ – steht die Hausnummer in der Straße?"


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


def licht(a: dict) -> Iterable[str]:
    if a.get("flutlicht") == "nein":
        for feld in ("lux", "leuchtmittel"):
            if a.get(feld) not in (None, ""):
                yield f"{feld}: angegeben, aber Flutlicht „nein“"


def flaeche(a: dict) -> Iterable[str]:
    l, b, f = a.get("laenge"), a.get("breite"), a.get("flaeche")
    if (
        isinstance(l, int | float)
        and isinstance(b, int | float)
        and isinstance(f, int | float)
        and min(l, b, f) > 0
    ):
        soll = l * b
        if abs(f - soll) > FLAECHE_ABWEICHUNG * soll:
            yield f"flaeche: {f:g} m², Länge × Breite ergibt aber {soll:g} m²"


def geschlossen_mit_oeffnungszeiten(a: dict, st: dict) -> Iterable[str]:
    status = a.get("betriebsstatus") or st.get("betriebsstatus")
    if status in GESCHLOSSEN:
        for feld in ("oeffnungsstunden", "oeffnungsstunden_schule", "oeffnungsstunden_verein"):
            if a.get(feld):
                yield f"{feld}: angegeben, aber Betriebsstatus „{status}“"


def gleiche_lage(bestand: list[dict]) -> dict[str, int]:
    """Sportstätte → Zahl der Sportstätten auf genau ihrer Koordinate (ab GLEICHE_LAGE_AB)."""
    zahl = Counter(_lage(st) for st in bestand if _lage(st))
    return {
        st["id"]: zahl[_lage(st)] for st in bestand if zahl.get(_lage(st), 0) >= GLEICHE_LAGE_AB
    }


def _sportart_kern(s) -> str:
    return norm_name(s).replace(" ", "")  # „Beach-Volleyball“ = „Beachvolleyball“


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
    index: dict[tuple[str, int], list[int]] = defaultdict(list)
    paare = set()
    for i in sorted(range(len(namen)), key=lambda i: len(marken[i])):
        m = sorted(marken[i], key=lambda x: (haeufig[x], x))
        if not m:
            continue
        # Dice >= s heißt: gemeinsam >= s/(2-s) · |m|, also teilen sie eines der ersten Paare
        praefix = len(m) - math.ceil(schwelle / (2 - schwelle) * len(m) - 1e-9) + 1
        kandidaten = {j for x in m[:praefix] for j in index[x]}
        menge = set(m)
        for j in kandidaten:
            gemeinsam = len(menge.intersection(marken[j]))
            if 2 * gemeinsam / (len(m) + len(marken[j])) >= schwelle:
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


def sportkomplexe(bestand: list[dict], komplexe: list[dict]) -> Iterable[tuple[str, str, str]]:
    """(id einer Sportstätte oder eines Komplexes, Prüfung, Meldung): Verweis auf einen
    Komplex, den es nicht gibt; Komplex mit zu wenigen Sportstätten; zu weit verstreut."""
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
        ihre = mitglieder.get(k["id"], [])
        if len(ihre) < KOMPLEX_AB:
            yield (
                k["id"],
                "Kleiner Sportkomplex",
                (
                    f"name: „{k.get('name')}“ hat {len(ihre)} Sportstätte{'n' if len(ihre) != 1 else ''}"
                    f" – ein Sportkomplex braucht mindestens {KOMPLEX_AB}"
                ),
            )
        lagen = [la for x in ihre if (la := _lage(x))]
        weit = max(
            (abstand_m(*a, *b) for a, b in itertools.combinations(lagen, 2)),
            default=0,
        )
        if weit > KOMPLEX_AUSDEHNUNG_M:
            yield (
                k["id"],
                "Ausdehnung des Sportkomplexes",
                (
                    f"lage: Sportstätten von „{k.get('name')}“ liegen bis zu {weit:.0f} m auseinander"
                ),
            )


def stuetzpunkte(
    stuetzpunkte: list[dict],
    bestand: list[dict],
    komplexe: list[dict],
    verzeichnis: dict,
    heute: date | None = None,
) -> Iterable[tuple[str, str, str]]:
    """(id des Stützpunkts, Prüfung, Meldung): Anerkennung abgelaufen; Verweis auf eine
    Sportstätte oder einen Sportkomplex, den es nicht gibt; Sportstätte doppelt (einzeln und
    über ihren Sportkomplex); Träger nicht im Verzeichnis der Organisationen."""
    heute = heute or dt.datetime.now(dt.UTC).date()
    ids = {st["id"] for st in bestand}
    komplex_von = {st["id"]: st.get("sportkomplex") for st in bestand}
    namen = {k["id"]: k.get("name") for k in komplexe}
    for sp in stuetzpunkte:
        bis = str(sp.get("gueltig_bis") or "")
        if bis and bis < heute.isoformat():
            yield sp["id"], "Stützpunkt abgelaufen", f"gueltig_bis: Anerkennung endete am {bis}"
        for sid in sp.get("sportstaetten") or []:
            if sid not in ids:
                yield (
                    sp["id"],
                    "Stützpunkt-Verweis",
                    f"sportstaetten: Sportstätte {sid} gibt es nicht",
                )
            elif (kid := komplex_von.get(sid)) in (sp.get("sportkomplexe") or []):
                yield (
                    sp["id"],
                    "Stützpunkt doppelt",
                    (
                        f"sportstaetten: {sid} gehört schon über den Sportkomplex „{namen.get(kid, kid)}“ dazu"
                    ),
                )
        for kid in sp.get("sportkomplexe") or []:
            if kid not in namen:
                yield (
                    sp["id"],
                    "Stützpunkt-Verweis",
                    f"sportkomplexe: Sportkomplex {kid} gibt es nicht",
                )
        if (t := sp.get("traeger")) and org_schluessel(t) not in verzeichnis:
            yield (
                sp["id"],
                "Träger des Stützpunkts",
                (f"traeger: „{t}“ steht nicht im Verzeichnis der Organisationen"),
            )


# --- alles zusammen -------------------------------------------------------------------------


DATENMODELL = "Datenmodell"  # Prüfung der Meldungen aus modell/ (Pflichtfelder, Formate …)
# die Prüfungen dieser Datei, wie sie in der Spalte „pruefung“ und in README.md heißen
PRUEFUNGEN = (
    "Organisation",
    "Art der Organisation",
    "Eigentum der Kommune",
    "Ort",
    "Lage im Land",
    "Kreis-Ordner",
    "Gleiche Koordinate",
    "Doppelung",
    "PLZ",
    "Straße und Hausnummer",
    "Sanierung",
    "Baujahr",
    "Anlagentyp",
    "Sportarten",
    "Schreibweise der Sportarten",
    "Licht",
    "Fläche",
    "Betriebsstatus",
    "Organisation ohne Art",
    "Fast gleiche Organisationen",
    "Sportkomplex",
    "Kleiner Sportkomplex",
    "Ausdehnung des Sportkomplexes",
    "Stützpunkt abgelaufen",
    "Stützpunkt-Verweis",
    "Stützpunkt doppelt",
    "Träger des Stützpunkts",
)


def pruefe(
    bestand: list[dict],
    organisationen: list[dict],
    gebiete: dict | None,
    daten: Path,
) -> list[tuple[str, str, str]]:
    """Alle Prüfungen über den Bestand → (Datei, Prüfung, Meldung); die Namen der Prüfungen
    sind die aus README.md. `gebiete`: Verwaltungsgebiete (gebiete.lade); ohne entfallen die
    Prüfungen, die sie brauchen (Ort, Land, Kreis-Ordner, Eigentum)."""
    ordner = {k: v for land in _laender(daten) for k, v in _staetten_ordner(land).items()}
    org_datei = {p.stem: str(p) for p in org_dateien(daten)}
    komplexe = lies_sportkomplexe(daten)
    komplex_datei = {p.stem: str(p) for p in komplex_dateien(daten)}
    komplex_name = {k["id"]: k.get("name") for k in komplexe}

    def datei(st: dict, anlage: dict | None = None) -> str:
        o = ordner.get(str(st.get("id")), Path(daten) / "?" / str(st.get("id")))
        return str(o / (f"{anlage.get('id')}.json" if anlage else f"{o.name}_meta.json"))

    verzeichnis = org_verzeichnis(organisationen)
    bekannte_typen = {t for typen, _ in modell.MERKMALE for t in typen}
    gebiete_ = Gebiete(gebiete) if gebiete else None
    gleich = gleiche_lage(bestand)
    komplexe_je_lage: dict[tuple[float, float] | None, set] = defaultdict(
        set
    )  # Koordinate → Sportkomplexe dort
    for st in bestand:
        if st["id"] in gleich:
            komplexe_je_lage[_lage(st)].add(st.get("sportkomplex"))
    schreibweise = sportarten_schreibweisen(bestand)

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
    for st in bestand:
        draussen = st.get("_land") == OUTSIDE  # außerhalb des Landes: keine Prüfungen des Landes
        meldungen: list[tuple[str, str]] = [
            *(
                ("Art der Organisation" if m.split(":")[0].endswith("_typ") else "Organisation", m)
                for m in organisationen_der_staette(st, verzeichnis)
            ),
            *(
                ("PLZ" if m.startswith("adresse.plz") else "Straße und Hausnummer", m)
                for m in adresse(st)
                if not (draussen and m.startswith("adresse.plz"))
            ),
            *(("Sanierung", m) for m in sanierung(st)),
            *(("Schreibweise der Sportarten", m) for m in sportarten(st)),
        ]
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
        anlage = {a.get("id"): a for a in st.get("anlagen") or []}
        out += [(datei(st, anlage[i]), "Baujahr", m) for i, m in baujahr(st)]
        for a in st.get("anlagen") or []:
            meldungen = [
                *(("Sanierung", m) for m in sanierung(a)),
                *(("Anlagentyp", m) for m in felder_zum_typ(a, bekannte_typen)),
                *(("Sportarten", m) for m in sportarten_der_anlage(a, st)),
                *(("Schreibweise der Sportarten", m) for m in sportarten(a)),
                *(("Licht", m) for m in licht(a)),
                *(("Fläche", m) for m in flaeche(a)),
                *(("Betriebsstatus", m) for m in geschlossen_mit_oeffnungszeiten(a, st)),
            ]
            out += [(datei(st, a), p, m) for p, m in meldungen]
    for a, b, d in doppelungen(bestand):
        for x, y in ((a, b), (b, a)):
            kat = y.get("kategorie") or "ohne Kategorie"
            text = f"„{y.get('name')}“ ({kat}, {y.get('id')}), {d:.0f} m entfernt"
            out.append((datei(x), "Doppelung", f"name: ähnlich wie {text} – Doppelung?"))
    sp_datei = {p.stem: str(p) for p in stuetzpunkt_dateien(daten)}
    for i, pruefung, m in stuetzpunkte(lies_stuetzpunkte(daten), bestand, komplexe, verzeichnis):
        out.append((sp_datei[i], pruefung, m))
    for i, pruefung, m in sportkomplexe(bestand, komplexe):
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
        if not o.get("typ"):
            out.append(
                (
                    org_datei.get(o["id"], o["id"]),
                    "Organisation ohne Art",
                    "typ: Art der Organisation fehlt",
                )
            )
    for a, b in fast_gleiche_organisationen(organisationen):
        for x, y in ((a, b), (b, a)):
            m = f"name: fast gleich wie „{y['name']}“ ({y['id']}) – doppelt?"
            out.append((org_datei.get(x["id"], x["id"]), "Fast gleiche Organisationen", m))
    return out


def alle_meldungen(daten: Path, gebiete: dict | None) -> list[tuple[str, str, str]]:
    """Alles, was `pruefen` meldet – Regeln des Modells (Prüfung „Datenmodell“) und die
    Prüfungen hier –, für den Bestand unter `daten`, ohne etwas zu schreiben: sortierte Liste
    (Datei, Prüfung, Meldung). Für den Vergleich vor und nach einer Übernahme."""
    from .ablage import lies_bestand, lies_organisationen

    verstoesse: list = []
    bestand = list(lies_bestand(daten, verstoesse))
    organisationen = lies_organisationen(daten, verstoesse)
    lies_sportkomplexe(daten, verstoesse)
    lies_stuetzpunkte(daten, verstoesse)
    alle = {(str(d), DATENMODELL, m) for d, m in verstoesse}
    return sorted(alle | set(pruefe(bestand, organisationen, gebiete, daten)))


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
