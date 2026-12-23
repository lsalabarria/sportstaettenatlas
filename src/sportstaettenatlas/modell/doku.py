"""Das Datenmodell zum Ansehen: Begriffe, Klassendiagramm und Attribute, daneben das
Format der Vorschläge, für den Reiter „Datenmodell“ der Webseite (docs/daten/datenmodell.json und vorschlagsformat.json, webseite/app/ansichten/datenmodell/)."""

from __future__ import annotations

import inspect
from enum import Enum
from typing import Any

from pydantic import BaseModel

from . import darstellung, linkml
from .klassen import (
    ANLAGENGRUPPEN,
    AUSWAHL,
    MERKMALE,
    MODELLE,
    NeueSportstaette,
    Sportanlage,
    Sportstaette,
    Vorschlag,
    beispiel,
    fuer_von,
    kat_fuer_von,
)
from .vorschlag import AUSWAHL_VORSCHLAG, Bezugspunkt

# nicht Teil des Modells: das Format, in dem ein Vorschlag aus dem Formular kommt (eigener Unterreiter)
KLASSEN_VORSCHLAG = (Vorschlag, NeueSportstaette, Bezugspunkt)
# Auswahllisten, die der Typ schon ganz nennt: kein Verweis, keine eigene Liste
TYP_STATT_LISTE = {"JaNein": "Bool (Ja/Nein)"}
TITEL_VORSCHLAG = {"Vorschlag": "Vorschlag", "NeueSportstaette": "Neue Sportstätte"}


def _ref(t: dict) -> str:
    return t.get("$ref", "").rsplit("/", 1)[-1]


def _teile(p: dict) -> list[dict]:
    return [t for t in p.get("anyOf") or [p] if t.get("type") != "null"]


def _listen_titel() -> dict[str, str]:
    enums = linkml.schema()["enums"]
    return {a.__name__: enums.get(a.__name__, {}).get("title", a.__name__) for a in AUSWAHL}


def _klassen_titel(name: str) -> str:
    klasse = linkml.schema()["classes"].get(name)
    return klasse["title"] if klasse else TITEL_VORSCHLAG.get(name, name)


def _typ(p: dict) -> tuple[str, str]:
    """(Typ als Text, Name der Auswahlliste oder Klasse, auf die er verweist)."""
    listen = _listen_titel()
    texte, ziel = [], ""
    for t in _teile(p):
        innen = t.get("items", {}) if t.get("type") == "array" else t
        if name := _ref(t.get("propertyNames", {})):
            texte.append("Anzahl je Wert")
            ziel = name
        elif (name := _ref(innen)) in TYP_STATT_LISTE:
            texte.append(TYP_STATT_LISTE[name])
        elif name:
            text = "Auswahl" if name in listen else _klassen_titel(name)
            texte.append(f"Liste: {text}" if innen is not t else text)
            ziel = name
        elif "enum" in t or "const" in t:
            texte.append("Auswahl")
        elif t.get("format") == "date":
            texte.append("Datum")
        else:
            namen = {
                "array": "Liste von Text",
                "object": "Objekt",
                "string": "Text",
                "integer": "ganze Zahl",
                "number": "Zahl",
                "boolean": "ja/nein",
            }
            texte.append(namen.get(t.get("type", ""), str(t.get("type", ""))))
    return " oder ".join(texte), ziel


def _regeln(p: dict) -> list[str]:
    """Regeln eines Feldes in Worten."""
    out = []
    for t in _teile(p):
        if "enum" in t:
            out.append(", ".join(f"„{w}“" for w in t["enum"]))
        if "const" in t:
            out.append(f"„{t['const']}“")
        if "minimum" in t:
            out.append(f"≥ {t['minimum']:g}")
        if "maximum" in t:
            out.append(f"≤ {t['maximum']:g}")
        if "pattern" in t:
            out.append(f"Muster {t['pattern']}")
        if "maxLength" in t:
            out.append(f"höchstens {t['maxLength']} Zeichen")
        if t.get("minLength") == 1:
            out.append("nicht leer")
    for k, text in (
        ("braucht", "braucht {}"),
        ("teil_von", "Teil von {}"),
        ("einheit", "in {}"),
        ("einheit_aus", "Einheit aus {}"),
        ("nachkommastellen", "mindestens {} Nachkommastellen"),
    ):
        if p.get(k):
            out.append(text.format(p[k]))
    pruefungen = dict.fromkeys(r["pruefung"] for r in p.get("hinweise") or [])
    return out + [f"Hinweis „{p}“" for p in pruefungen]


def fuer_text(typen: list[str]) -> str:
    """Typen kurz: ganze Gruppen aus ANLAGENGRUPPEN mit ihrem Namen, der Rest einzeln."""
    rest, teile = list(typen), []
    for text, gruppe in ANLAGENGRUPPEN.values():
        if len(gruppe) > 1 and all(t in rest for t in gruppe):
            teile.append(text)
            rest = [t for t in rest if t not in gruppe]
    return ", ".join(teile + rest)


def _felder(modell: type[BaseModel]) -> list[dict[str, Any]]:
    s = modell.model_json_schema()
    pflicht = set(s.get("required", []))
    felder = []
    for name, p in s["properties"].items():
        typ, ziel = _typ(p)
        eintrag = {
            "name": name,
            "titel": modell.model_fields[name].title or "",
            "typ": typ,
            "ziel": ziel,
            "pflicht": name in pflicht,
            "regeln": _regeln(p),
            "beschreibung": p.get("description") or "",
        }
        if modell is Sportanlage and (fuer := fuer_von(name)):
            eintrag["nur_typen"] = {"anzahl": len(fuer), "text": fuer_text(fuer)}
        if modell is Sportstaette and (kat := kat_fuer_von(name)):
            eintrag["nur_kategorien"] = ", ".join(kat)
        felder.append(eintrag)
    return felder


def _klasse(modell: type[BaseModel]) -> dict[str, Any]:
    return {
        "name": modell.__name__,
        "titel": _klassen_titel(modell.__name__),
        "beschreibung": inspect.cleandoc(modell.__doc__ or ""),
        "ablage": (darstellung.ABLAGE_KLASSEN.get(modell.__name__) or "").replace("`", ""),
        "felder": _felder(modell),
        "beispiel": beispiel(modell) or None,
    }


def _beziehungen() -> list[dict[str, Any]]:
    """Linien des Klassendiagramms: eine Klasse enthält eine andere (`range`) oder nennt sie über
    ihre ID oder ihren Namen (Annotation `verweist_auf`)."""
    klassen = linkml.schema()["classes"]
    gezeigt = {m.__name__ for m in MODELLE}
    out = []
    for von, k in klassen.items():
        for feld, a in k["attributes"].items():
            verweis = linkml.annotation(a, "verweist_auf")
            zu = verweis or a.get("range")
            if von in gezeigt and zu in gezeigt:
                out.append(
                    {
                        "von": von,
                        "feld": feld,
                        "zu": zu,
                        "viele": bool(a.get("multivalued")),
                        "pflicht": bool(a.get("required")),
                        "verweis": bool(verweis),
                    }
                )
    return out


def _liste(a: type[Enum]) -> dict[str, Any]:
    titel = _listen_titel()[a.__name__]
    return {"name": a.__name__, "titel": titel, "werte": [w.value for w in a]}


def vorschlagsformat() -> dict[str, Any]:
    """Inhalt von docs/daten/vorschlagsformat.json: das Format, in dem ein Vorschlag aus dem
    Formular kommt. Nicht Teil des Modells; seine Klassen verweisen auf die von datenmodell()."""
    return {
        "klassen": [_klasse(m) for m in KLASSEN_VORSCHLAG],
        "listen": [_liste(a) for a in AUSWAHL_VORSCHLAG],
    }


def datenmodell() -> dict[str, Any]:
    """Inhalt von docs/daten/datenmodell.json."""
    s = linkml.schema()
    typen = linkml.begriffe("Anlagentyp")
    schluessel = {t["titel"]: t["schluessel"] for t in typen}
    return {
        "titel": s["title"],
        "beschreibung": s["description"].strip(),
        "version": str(s["version"]),
        "lizenz": s["license"],
        "kategorien": linkml.begriffe("Sportstaettenkategorie"),
        "kategorie_text": s["enums"]["Sportstaettenkategorie"]["description"].strip(),
        "gruppen": [t for t in typen if not t["oberbegriff"]],
        "typen": [t for t in typen if t["oberbegriff"]],
        "klassen": [_klasse(m) for m in MODELLE if m not in KLASSEN_VORSCHLAG],
        "beziehungen": _beziehungen(),
        "listen": [
            _liste(a)
            for a in AUSWAHL
            if a not in AUSWAHL_VORSCHLAG and a.__name__ not in TYP_STATT_LISTE
        ],
        "merkmale": [
            {"typen": [schluessel[t] for t in namen], "felder": list(felder)}
            for namen, felder in MERKMALE
        ],
    }
