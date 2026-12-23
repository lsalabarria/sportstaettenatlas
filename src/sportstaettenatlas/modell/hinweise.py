"""Hinweis-Regeln: Auffälligkeiten, die einen Datensatz nicht ungültig machen.

Die harten Regeln des Modells (Pflichtfelder, Formate, braucht, teil_von …) lehnen einen
Datensatz ab. Hinweise dagegen melden nur – in daten/erzeugt/regelverstoesse.csv und im
Formular vor der Übergabe eines Vorschlags. Sie stehen wie die harten Regeln am Feld
(`hinweise=[…]` in regeln.py) oder an der Klasse (model_config, „hinweise“) und landen so in
schema.json. Ausgewertet werden sie zweimal, mit derselben Rechnung: hier (hinweise) und im
Formular (webseite/app/daten/hinweise.js); tests/regeln_faelle.json prüft beide.

Jede Regel ist ein dict mit `regel` (Art, siehe unten), `pruefung` (Name der Prüfung wie in
README.md und der Spalte „pruefung“) und `meldung` (Vorlage; vorne steht das Feld). Grenzwerte,
die vom Land oder vom Atlas abhängen, stehen nicht in der Regel, sondern im Profil (`…_aus`:
Schlüssel in PRUEFUNG bzw. im Profil, das bestand/pruefung.profil zusammenstellt).

Bezüge auf andere Felder: ein Name im selben Objekt („baujahr“) oder mit „../“ im
übergeordneten (bei einer Sportanlage: ihre Sportstätte).

Was sich nicht am einzelnen Objekt prüfen lässt (Verwaltungsgebiete, Doppelungen, Schreibweisen
im ganzen Bestand, Verweise auf fehlende Dateien), steht in bestand/pruefung.py.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable
from functools import cache
from typing import Any, get_args

from pydantic import BaseModel

from ..hilfen import als_liste as _liste
from ..hilfen import leer as _leer

# --- Regeln (für regeln.py) -------------------------------------------------------------


def nicht_vor(bezug: str, pruefung: str, meldung: str) -> dict:
    """Jahreszahl nicht kleiner als die im Feld `bezug`. Vorlage: {feld}, {wert}, {bezug}."""
    return {"regel": "nicht_vor", "bezug": bezug, "pruefung": pruefung, "meldung": meldung}


def leer_wenn(bezug: str | list[str], werte: list, pruefung: str, meldung: str) -> dict:
    """Leer (oder 0), wenn das Feld `bezug` einen dieser Werte hat; mehrere Bezüge: der erste
    angegebene zählt. Vorlage: {feld}, {bezug}."""
    bezuege = [bezug] if isinstance(bezug, str) else list(bezug)
    return {"regel": "leer_wenn", "bezug": bezuege, "werte": list(werte), "pruefung": pruefung,
            "meldung": meldung}  # fmt: skip


def nur_mit(bezug: str, pruefung: str, meldung: str) -> dict:
    """Nur zusammen mit dem Feld `bezug` angeben. Vorlage: {feld}."""
    return {"regel": "nur_mit", "bezug": bezug, "pruefung": pruefung, "meldung": meldung}


def verdacht(muster: str, ausnahme: str, pruefung: str, meldung: str) -> dict:
    """Text passt auf `muster` (ohne Groß-/Kleinschreibung), aber nicht auf `ausnahme`:
    wahrscheinlich falsch eingetragen. Vorlage: {feld}, {wert}."""
    return {"regel": "verdacht", "muster": muster, "ausnahme": ausnahme, "pruefung": pruefung,
            "meldung": meldung}  # fmt: skip


def beginnt_mit(aus: str, pruefung: str, meldung: str) -> dict:
    """Text beginnt mit einem der Anfänge im Profil (`aus`). Vorlage: {feld}, {wert}, {land}."""
    return {"regel": "beginnt_mit", "aus": aus, "pruefung": pruefung, "meldung": meldung}


def etwa_produkt(faktoren: list[str], toleranz_aus: str, pruefung: str, meldung: str) -> dict:
    """Zahl höchstens um den Anteil im Profil (`toleranz_aus`) neben dem Produkt der Felder
    `faktoren` (alle angegeben und größer 0). Vorlage: {feld}, {wert}, {soll}."""
    return {"regel": "etwa_produkt", "faktoren": list(faktoren), "toleranz_aus": toleranz_aus,
            "pruefung": pruefung, "meldung": meldung}  # fmt: skip


def enthalten_in(bezug: str, pruefung: str, meldung: str) -> dict:
    """Jeder Wert der Liste steht auch im Feld `bezug` (Namen verglichen nach norm_name).
    Vorlage: {feld}, {fehlt}."""
    return {"regel": "enthalten_in", "bezug": bezug, "pruefung": pruefung, "meldung": meldung}


def im_verzeichnis(pruefung: str, meldung: str) -> dict:
    """Jeder Name steht im Verzeichnis der Organisationen. Vorlage: {feld}, {wert}."""
    return {"regel": "im_verzeichnis", "pruefung": pruefung, "meldung": meldung}


def art_wie_verzeichnis(
    artfeld: str, oberbegriff: str, darunter: list[str], pruefung: str, meldung: str
) -> dict:
    """Die Art im Feld `artfeld` widerspricht nicht der Art der genannten Organisation im
    Verzeichnis; `oberbegriff` passt zu jeder Art in `darunter`. Vorlage: {artfeld}, {art},
    {name} (im Verzeichnis), {art_verzeichnis}."""
    return {"regel": "art_wie_verzeichnis", "artfeld": artfeld, "oberbegriff": oberbegriff,
            "darunter": list(darunter), "pruefung": pruefung, "meldung": meldung}  # fmt: skip


def nicht_vor_heute(pruefung: str, meldung: str) -> dict:
    """Datum nicht vor heute. Vorlage: {feld}, {wert}."""
    return {"regel": "nicht_vor_heute", "pruefung": pruefung, "meldung": meldung}


def nicht_doppelt_ueber(bezug: str, pruefung: str, meldung: str) -> dict:
    """Keine Sportstätte, die schon über einen Sportkomplex im Feld `bezug` dazugehört.
    Vorlage: {feld}, {wert}, {komplex}."""
    return {"regel": "nicht_doppelt_ueber", "bezug": bezug, "pruefung": pruefung,
            "meldung": meldung}  # fmt: skip


def angeben(pruefung: str, meldung: str) -> dict:
    """Sollte angegeben sein (ist aber keine Pflicht). Vorlage: {feld}."""
    return {"regel": "angeben", "pruefung": pruefung, "meldung": meldung}


# an der Klasse


def passt_zum_typ(typfeld: str, typen: list[str], pruefung: str, meldung: str) -> dict:
    """Jedes angegebene Feld gehört zum Typ im Feld `typfeld` (Angabe fuer am Feld, aus
    MERKMALE); Typen, die nicht in `typen` stehen: alle Felder. Vorlage: {feld}, {typ}."""
    return {"regel": "passt_zum_typ", "typfeld": typfeld, "typen": list(typen),
            "pruefung": pruefung, "meldung": meldung}  # fmt: skip


def mindestens_mitglieder(
    aus: str, einzahl: str, mehrzahl: str, pruefung: str, meldung: str
) -> dict:
    """Mindestens so viele Mitglieder (Profil `aus`; Mitglieder im Kontext). Vorlage: {name},
    {n} (Zahl mit einzahl/mehrzahl), {mindestens}."""
    return {"regel": "mindestens_mitglieder", "aus": aus, "einzahl": einzahl,
            "mehrzahl": mehrzahl, "pruefung": pruefung, "meldung": meldung}  # fmt: skip


def hoechstens_ausdehnung(aus: str, pruefung: str, meldung: str) -> dict:
    """Mitglieder höchstens so weit auseinander (Profil `aus`, in Metern). Vorlage: {name},
    {weit}."""
    return {"regel": "hoechstens_ausdehnung", "aus": aus, "pruefung": pruefung, "meldung": meldung}


def braucht_anlage(wennfeld: str, werte: list[str], anlagentyp: str, pruefung: str,
                   meldung: str) -> dict:  # fmt: skip
    """Hat das Feld `wennfeld` einen Wert aus `werte`, muss unter den Anlagen eine vom Typ
    `anlagentyp` sein. Vorlage: {feld}, {wert}, {anlage}."""
    return {"regel": "braucht_anlage", "wennfeld": wennfeld, "werte": list(werte),
            "anlagentyp": anlagentyp, "pruefung": pruefung, "meldung": meldung}  # fmt: skip


def passt_zur_kategorie(kategoriefeld: str, pruefung: str, meldung: str) -> dict:
    """Jedes angegebene Feld gehört zur Kategorie im Feld `kategoriefeld` (KATEGORIE_MERKMALE);
    Felder ohne Einschränkung gelten für alle Kategorien. Vorlage: {feld}, {kategorie}."""
    return {"regel": "passt_zur_kategorie", "kategoriefeld": kategoriefeld, "pruefung": pruefung,
            "meldung": meldung}  # fmt: skip


def typische_anlage(kategoriefeld: str, typen: dict[str, list[str]], pruefung: str,
                    meldung: str, ohne: str) -> dict:  # fmt: skip
    """Mindestens eine Anlage hat einen Typ, der für die Kategorie im Feld `kategoriefeld` typisch
    ist (`typen`: Typ → Kategorien). Nicht entscheiden lässt sich das bei einer Kategorie ohne
    typische Typen und bei einer Anlage, deren Typ keine Zuordnung hat. `ohne`: Meldung, wenn gar
    keine Anlage eingetragen ist (bei jeder Kategorie). Vorlage: {kategorie}."""
    return {"regel": "typische_anlage", "kategoriefeld": kategoriefeld, "typen": typen,
            "pruefung": pruefung, "meldung": meldung, "ohne": ohne}  # fmt: skip


# --- Auswerten --------------------------------------------------------------------------


@cache
def norm_name(s) -> str:
    """Wie normName in webseite/app/lib/vergleich.js: klein, Umlaute ausgeschrieben, nur a-z, 0-9, Leerzeichen."""
    t = str(s or "").lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        t = t.replace(a, b)
    return " ".join(re.sub(r"[^a-z0-9]+", " ", t).split())


def abstand_m(lat1, lon1, lat2, lon2) -> float:
    """Abstand zweier Punkte in Metern (Haversine; wie abstand in webseite/app/lib/vergleich.js)."""
    r = math.pi / 180
    h = (
        math.sin((lat2 - lat1) * r / 2) ** 2
        + math.cos(lat1 * r) * math.cos(lat2 * r) * math.sin((lon2 - lon1) * r / 2) ** 2
    )
    return 12_742_000 * math.asin(math.sqrt(h))


def _ganz(w) -> bool:
    return isinstance(w, int) and not isinstance(w, bool)


def _zahl(w) -> bool:
    return isinstance(w, int | float) and not isinstance(w, bool) and math.isfinite(w)


def zahl_text(w) -> str:
    """Zahl mit höchstens 6 gültigen Stellen (format "g"; im Formular zahlG)."""
    return format(w, "g")


def _hole(werte: dict, kontext: dict, pfad: str):
    if pfad.startswith("../"):
        return (kontext.get("oben") or {}).get(pfad[3:])
    return werte.get(pfad)


def _regeln(extra: Any) -> list[dict]:
    """Die Hinweis-Regeln aus json_schema_extra (eines Feldes oder einer Klasse)."""
    regeln = extra.get("hinweise") if isinstance(extra, dict) else None
    return [r for r in regeln if isinstance(r, dict)] if isinstance(regeln, list) else []


def _untermodell(feld) -> type[BaseModel] | None:
    """Das Modell eines Feldes, das ein einzelnes Objekt ist (Adresse), sonst None."""
    for t in (feld.annotation, *get_args(feld.annotation)):
        if isinstance(t, type) and issubclass(t, BaseModel):
            return t
    return None


def _feldregel(r: dict, name: str, wert, werte: dict, kontext: dict) -> list[str]:
    """Eine Regel an einem Feld → Meldungen (ohne Präfix)."""
    art, m, profil = r["regel"], r["meldung"], kontext.get("profil") or {}
    if art == "angeben":
        return [m.format(feld=name)] if _leer(wert) else []
    if _leer(wert):
        return []
    if art == "nicht_vor":
        b = _hole(werte, kontext, r["bezug"])
        return (
            [m.format(feld=name, wert=wert, bezug=b)]
            if _ganz(wert) and _ganz(b) and wert < b
            else []
        )
    if art == "leer_wenn":
        b = next((x for p in r["bezug"] if not _leer(x := _hole(werte, kontext, p))), None)
        return [m.format(feld=name, bezug=b)] if b in r["werte"] and wert != 0 else []
    if art == "nur_mit":
        b = _hole(werte, kontext, r["bezug"])
        return [m.format(feld=name)] if not str(b or "").strip() else []
    if art == "verdacht":
        t = str(wert).strip()
        treffer = re.search(r["muster"], t, re.IGNORECASE)
        return (
            [m.format(feld=name, wert=t)]
            if treffer and not re.search(r["ausnahme"], t, re.IGNORECASE)
            else []
        )
    if art == "beginnt_mit":
        if r["aus"] not in profil:
            return []
        t = str(wert)
        ok = t.startswith(tuple(profil.get(r["aus"]) or ()))
        return [] if ok else [m.format(feld=name, wert=t, land=profil.get("land", ""))]
    if art == "etwa_produkt":
        faktoren = [_hole(werte, kontext, f) for f in r["faktoren"]]
        if not all(_zahl(x) for x in [wert, *faktoren]) or min(wert, *faktoren) <= 0:
            return []
        soll = math.prod(faktoren)
        if r["toleranz_aus"] in profil and abs(wert - soll) > profil[r["toleranz_aus"]] * soll:
            return [m.format(feld=name, wert=zahl_text(wert), soll=zahl_text(soll))]
        return []
    if art == "enthalten_in":
        da = {norm_name(x) for x in _liste(_hole(werte, kontext, r["bezug"]))}
        fehlt = [str(x) for x in _liste(wert) if norm_name(x) not in da]
        return [m.format(feld=name, fehlt=", ".join(fehlt))] if fehlt else []
    if art in ("im_verzeichnis", "art_wie_verzeichnis"):
        finde: Callable | None = kontext.get("finde")
        if finde is None:
            return []
        out = []
        for n in _liste(wert):
            if not isinstance(n, str) or not n.strip():
                continue
            o = finde(n)
            if art == "im_verzeichnis" and o is None:
                out.append(m.format(feld=name, wert=n))
            if art == "art_wie_verzeichnis" and o is not None:
                typ, iv = werte.get(r["artfeld"]), o.get("typ")
                gleichwertig = r["oberbegriff"] in (typ, iv) and {typ, iv} <= set(r["darunter"])
                if typ and iv and typ != iv and not gleichwertig:
                    out.append(
                        m.format(
                            artfeld=r["artfeld"], art=typ, name=o.get("name"), art_verzeichnis=iv
                        )
                    )
        return out
    if art == "nicht_vor_heute":
        t = str(wert)
        return (
            [m.format(feld=name, wert=t)] if kontext.get("heute") and t < kontext["heute"] else []
        )
    if art == "nicht_doppelt_ueber":
        komplex_von, komplex_name = kontext.get("komplex_von"), kontext.get("komplex_name")
        if komplex_von is None:
            return []
        ueber = set(_liste(werte.get(r["bezug"])))
        return [
            m.format(feld=name, wert=sid, komplex=komplex_name(kid) if komplex_name else kid)
            for sid in _liste(wert)
            if (kid := komplex_von(sid)) and kid in ueber
        ]
    raise ValueError(f"unbekannte Hinweis-Regel: {art}")


def _klassenregel(r: dict, modell: type[BaseModel], werte: dict, kontext: dict) -> list[str]:
    art, m, profil = r["regel"], r["meldung"], kontext.get("profil") or {}
    if art == "passt_zum_typ":
        from .klassen import fuer_von

        typ = werte.get(r["typfeld"])
        if typ not in r["typen"]:  # unbekannter Typ: alle Felder erlaubt (wie im Formular)
            return []
        return [
            m.format(feld=name, typ=typ)
            for name, wert in werte.items()
            if not _leer(wert)
            and name in modell.model_fields
            and (fuer := fuer_von(name))
            and typ not in fuer
        ]
    if art == "passt_zur_kategorie":
        from .klassen import kat_fuer_von

        kat = werte.get(r["kategoriefeld"])
        return [
            m.format(feld=name, kategorie=kat)
            for name, wert in werte.items()
            if not _leer(wert)
            and name in modell.model_fields
            and (fuer := kat_fuer_von(name))
            and kat not in fuer
        ]
    if art == "braucht_anlage":
        wert = werte.get(r["wennfeld"])
        if wert not in r["werte"]:
            return []
        anlagen = werte.get("anlagen") or []
        if any(isinstance(a, dict) and a.get("typ") == r["anlagentyp"] for a in anlagen):
            return []
        return [m.format(feld=r["wennfeld"], wert=wert, anlage=r["anlagentyp"])]
    if art == "typische_anlage":
        kat = werte.get(r["kategoriefeld"])
        if _leer(kat):  # fehlt: das meldet schon die Pflicht
            return []
        anlagen = [a.get("typ") for a in werte.get("anlagen") or [] if isinstance(a, dict)]
        if not anlagen:
            return [r["ohne"]]
        if not any(kat in kategorien for kategorien in r["typen"].values()):
            return []
        if any(t not in r["typen"] or kat in r["typen"][t] for t in anlagen):
            return []
        return [m.format(kategorie=kat)]
    mitglieder = kontext.get("mitglieder")
    if mitglieder is None or r["aus"] not in profil:
        return []
    if art == "mindestens_mitglieder":
        n, ab = len(mitglieder), profil[r["aus"]]
        text = f"{n} {r['einzahl'] if n == 1 else r['mehrzahl']}"
        return [m.format(name=werte.get("name"), n=text, mindestens=ab)] if n < ab else []
    if art == "hoechstens_ausdehnung":
        lagen = [
            (x["lat"], x["lon"]) for x in mitglieder if _zahl(x.get("lat")) and _zahl(x.get("lon"))
        ]
        weit = max(
            (abstand_m(*a, *b) for i, a in enumerate(lagen) for b in lagen[i + 1 :]), default=0
        )
        return (
            [m.format(name=werte.get("name"), weit=f"{weit:.0f}")]
            if weit > profil[r["aus"]]
            else []
        )
    raise ValueError(f"unbekannte Hinweis-Regel: {art}")


@cache
def _feld_plan(
    modell: type[BaseModel],
) -> tuple[list[dict], tuple[tuple[str, list[dict], type[BaseModel] | None], ...]]:
    """Je Modelltyp einmal berechnet: Klassenregeln und je Feld (Name, Feldregeln, Untermodell).
    Hängt nur vom Typ ab, nicht von den Werten – spart die Introspektion je Objekt."""
    klassen = _regeln(modell.model_config.get("json_schema_extra"))
    felder = tuple(
        (name, _regeln(feld.json_schema_extra), _untermodell(feld))
        for name, feld in modell.model_fields.items()
    )
    return klassen, felder


def finde_hinweise(
    modell: type[BaseModel], werte: dict, kontext: dict | None = None, praefix: str = ""
) -> list[tuple[str, str]]:
    """Hinweis-Regeln eines Modells (auch seiner Teilobjekte wie der Adresse) für die Werte
    eines Objekts → [(Prüfung, Meldung)]. Kontext: profil (PRUEFUNG mit den Angaben des
    Landes), oben (übergeordnetes Objekt), finde (Name → Organisation im Verzeichnis oder
    None), heute (JJJJ-MM-TT), komplex_von (Sportstätte → Sportkomplex), komplex_name,
    mitglieder ([{lat, lon}] eines Sportkomplexes). Fehlt etwas, entfallen die Regeln, die es
    brauchen. Dieselbe Rechnung wie hinweisFunde in webseite/app/daten/hinweise.js."""
    kontext = kontext or {}
    out: list[tuple[str, str]] = []
    klassen, felder = _feld_plan(modell)
    for r in klassen:
        out += [(r["pruefung"], praefix + m) for m in _klassenregel(r, modell, werte, kontext)]
    for name, regeln, unter in felder:
        wert = werte.get(name)
        for r in regeln:
            out += [(r["pruefung"], praefix + m) for m in _feldregel(r, name, wert, werte, kontext)]
        if unter and isinstance(wert, dict):
            out += finde_hinweise(unter, wert, {**kontext, "oben": werte}, f"{praefix}{name}.")
    return out
