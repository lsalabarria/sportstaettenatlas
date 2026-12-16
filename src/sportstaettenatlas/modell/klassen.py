"""Datenmodell des Sportstättenatlas, zusammengesetzt aus seinen Schichten (ADR-0009):

  definition.py   fachliche Definition: Klassen, Felder, Auswahllisten, Regeln
  profil.py       Profil des Atlas für Rheinland-Pfalz (legt Regeln und Titel fest)
  darstellung.py  Abschnitte und Eingaben im Formular, Übersicht, Ablage
  vorschlag.py    Vorschlag aus dem Formular, Löschgründe, Datenquellen

Hier werden Profil und Darstellung über die Klassen der Definition gelegt und die Klassen neu
gebaut; danach entsteht der Vorschlag aus den fertigen Klassen. Der übrige Code liest alles von
hier (über `modell`). Was daraus abgeleitet wird: README.md („Datenmodell im Code“); was die
Felder bedeuten: daten/README.md (zum Teil aus diesem Modul erzeugt).
"""

from __future__ import annotations

import functools
import operator
import types
from enum import Enum
from typing import Any, Union, get_args, get_origin

from pydantic import BaseModel, Field, ValidationError
from pydantic.fields import FieldInfo

from . import darstellung, profil
from .darstellung import ANLAGE_GRUPPEN, GRUPPEN  # noqa: F401
from .definition import *
from .definition import AUSWAHL as _AUSWAHL_DEFINITION
from .definition import (
    JAHR,
    Adresse,
    Bezugspunkt,
    Energietraeger,
    Foerderung,
    JaNein,
    Lage,
    Organisation,
    Sanierung,
    Sportanlage,
    Sportkomplex,
    Sportstaette,
    Stuetzpunkt,
    Verbrauch,
    _auswahl,
    feld_angaben,
    fuer_von,
)
from .definition import ORGANISATIONSTYPEN as _ORGANISATIONSTYPEN_DEFINITION
from .definition import Organisationstyp as _OrganisationstypDefinition
from .profil import EMAIL_MUSTER, KONTAKT_NAME, PRUEFUNG  # noqa: F401

# Klassen der Definition, innere vor äußeren (in dieser Reihenfolge neu gebaut)
DEFINITION = (
    Adresse,
    Lage,
    Bezugspunkt,
    Energietraeger,
    Verbrauch,
    Sanierung,
    Foerderung,
    Sportanlage,
    Sportstaette,
    Sportkomplex,
    Stuetzpunkt,
    Organisation,
)

# Arten von Organisationen mit den Titeln des Profils
ORGANISATIONSTYPEN = {
    profil.ORGANISATIONSTYPEN_TITEL.get(art, art): karte
    for art, karte in _ORGANISATIONSTYPEN_DEFINITION.items()
}
Organisationstyp = _auswahl("Organisationstyp", ORGANISATIONSTYPEN)


def _ersetze_typ(typ: Any, alt: Any, neu: Any) -> Any:
    """Typangabe eines Feldes mit `neu` statt `alt` (auch in X | None, list[X], dict[X, …])."""
    if typ is alt:
        return neu
    args = get_args(typ)
    neue = tuple(_ersetze_typ(a, alt, neu) for a in args)
    if not args or neue == args:
        return typ
    herkunft = get_origin(typ)
    if herkunft in (Union, types.UnionType):
        return functools.reduce(operator.or_, neue)
    return herkunft[neue]


def _regeln_setzen(feld: FieldInfo, regeln: dict[str, Any]) -> None:
    """Regeln (ge, le, pattern …) eines Feldes ersetzen: gleichartige Einträge in
    feld.metadata weichen denen aus `regeln`."""
    neu = Field(**regeln).metadata
    feld.metadata = [m for m in feld.metadata if not any(type(m) is type(n) for n in neu)] + neu


def ueberlagere(
    modell: type[BaseModel], felder: dict[str, dict[str, Any]], klasse: dict[str, Any] | None
) -> None:
    """Angaben aus Profil bzw. Darstellung über die Felder einer Klasse legen: `beschreibung`
    ersetzt die Beschreibung, Regeln (ge, le, pattern, min_length, max_length) die der
    Definition, alles andere kommt zu den Angaben (json_schema_extra). `klasse`: Angaben an
    der Klasse. Danach muss die Klasse neu gebaut werden (model_rebuild)."""
    for name, angaben in felder.items():
        feld = modell.model_fields[name]  # ein unbekanntes Feld ist ein Fehler im Profil
        rest = dict(angaben)
        if "beschreibung" in rest:
            feld.description = rest.pop("beschreibung")
        if zusatz := rest.pop("ablage", None):
            feld.description = f"{feld.description}; {zusatz}" if feld.description else zusatz
        regeln: dict[str, Any] = {
            k: rest.pop(k) for k in ("ge", "le", "pattern", "min_length", "max_length") if k in rest
        }
        if regeln:
            _regeln_setzen(feld, regeln)
        if rest:
            feld.json_schema_extra = {**feld_angaben(feld), **rest}
    if klasse:
        extra = modell.model_config.get("json_schema_extra")
        modell.model_config = {
            **modell.model_config,
            "json_schema_extra": {**(extra if isinstance(extra, dict) else {}), **klasse},
        }


def _typen(typ: Any) -> list[Any]:
    """Typ und alle Typen darin (X | None, list[X], Annotated[int, …] …), auch Angaben von
    Annotated."""
    out = [typ]
    for a in get_args(typ):  # bei Annotated auch die Angaben
        out += _typen(a)
    return out


def abgeleitet(name: str, feld: FieldInfo, formular: bool = True) -> dict[str, Any]:
    """Angaben der Darstellung, die aus dem Typ eines Feldes folgen (darstellung.py, Kopf)."""
    if name == "id":
        return {"formular": False, "uebersicht": False}
    if not formular:
        return {}
    typ = feld.annotation
    if get_origin(typ) is dict:
        return {"widget": "zaehler"}
    if get_origin(typ) is list:
        (inner,) = get_args(typ)
        return (
            {"widget": "objektliste"}
            if isinstance(inner, type) and issubclass(inner, BaseModel)
            else {}
        )
    typen = _typen(typ)
    if JaNein in typen:
        return {"widget": "ja_nein"}
    if JAHR in typen:
        return {"widget": "jahr"}
    return {}


def darstellung_von(modell: type[BaseModel]) -> dict[str, dict[str, Any]]:
    """Angaben der Darstellung je Feld: abgeleitet aus dem Typ, Abschnitt aus
    darstellung.ABSCHNITTE, Besonderes aus darstellung.BESONDERS."""
    name = modell.__name__
    besonders = darstellung.BESONDERS.get(name, {})
    out: dict[str, dict[str, Any]] = {}
    for gruppe, felder in darstellung.ABSCHNITTE.get(name, {}).items():
        for feld in felder:
            if feld in out:
                raise ValueError(f"darstellung: {name}.{feld} steht in zwei Abschnitten")
            out[feld] = {"gruppe": gruppe}
    ablage = darstellung.ABLAGE.get(name, {})
    for feld in [*besonders, *ablage]:
        if feld not in modell.model_fields:
            raise ValueError(f"darstellung: {name}.{feld} gibt es nicht")
    for feld, info in modell.model_fields.items():
        extra = besonders.get(feld, {})
        angaben = {**abgeleitet(feld, info, extra.get("formular", True)), **extra}
        if feld in ablage:
            angaben["ablage"] = ablage[feld]
        if angaben:
            out[feld] = {**out.get(feld, {}), **angaben}
    return out


def _zusammensetzen() -> None:
    for modell in DEFINITION:
        name = modell.__name__
        for feld in modell.model_fields.values():
            feld.annotation = _ersetze_typ(
                feld.annotation, _OrganisationstypDefinition, Organisationstyp
            )
        ueberlagere(modell, profil.FELDER.get(name, {}), None)
        abschnitte = darstellung.ABSCHNITTE.get(name)
        klasse: dict[str, Any] = {"gruppen": list(abschnitte)} if abschnitte else {}
        if name in profil.BEISPIELE:
            klasse["examples"] = profil.BEISPIELE[name]
        ueberlagere(modell, darstellung_von(modell), klasse)
        modell.model_rebuild(force=True)


_zusammensetzen()

# erst jetzt: der Vorschlag nutzt die fertigen Klassen
from .vorschlag import *
from .vorschlag import AUSWAHL_VORSCHLAG, NeueSportstaette, Vorschlag

AUSWAHL: tuple[type[Enum], ...] = (  # type: ignore[no-redef]
    tuple(Organisationstyp if a is _OrganisationstypDefinition else a for a in _AUSWAHL_DEFINITION)
    + AUSWAHL_VORSCHLAG
)

MODELLE = (
    Sportstaette,
    Sportanlage,
    Adresse,
    Lage,
    Energietraeger,
    Verbrauch,
    Sanierung,
    Foerderung,
    Sportkomplex,
    Stuetzpunkt,
    Organisation,
    NeueSportstaette,
    Vorschlag,
)


# --- Hilfen für den Code --------------------------------------------------------------


def angabe(modell: type[BaseModel], feld: str, schluessel: str, vorgabe=None):
    """Angabe für die Webseite (gruppe, widget, formular …) eines Feldes."""
    if schluessel == "fuer" and modell is Sportanlage:
        return fuer_von(feld) or vorgabe
    return feld_angaben(modell.model_fields[feld]).get(schluessel, vorgabe)


def datei_felder(modell: type[BaseModel]) -> list[str]:
    """Felder in der Reihenfolge der JSON-Dateien (ohne die, die nicht in der Datei stehen)."""
    return [f for f in modell.model_fields if angabe(modell, f, "datei", True)]


def ordne(d: dict, modell: type[BaseModel]) -> dict:
    """Schlüssel in der Reihenfolge des Modells; unbekannte bleiben, hinten angehängt."""
    out = {k: d[k] for k in modell.model_fields if k in d}
    out.update({k: v for k, v in d.items() if k not in out})
    for feld, unter in (("adresse", Adresse), ("lage", Lage)):
        if modell in (Sportstaette, Sportkomplex) and isinstance(out.get(feld), dict):
            out[feld] = ordne(out[feld], unter)
    for feld, info in modell.model_fields.items():  # Anzahl je Wert: Reihenfolge der Auswahl
        if angabe(modell, feld, "widget") == "zaehler" and isinstance(out.get(feld), dict):
            reihe = [w.value for w in get_args(info.annotation)[0]]
            out[feld] = dict(
                sorted(
                    out[feld].items(),
                    key=lambda kv: (reihe.index(kv[0]) if kv[0] in reihe else len(reihe), kv[0]),
                )
            )
    return out


_MELDUNG = {
    "missing": "fehlt",
    "string_pattern_mismatch": "Format passt nicht",
    "literal_error": "nicht in der Auswahl",
    "enum": "nicht in der Auswahl",
    "extra_forbidden": "unbekanntes Feld",
    "int_type": "keine ganze Zahl",
    "int_parsing": "keine ganze Zahl",
    "int_from_float": "keine ganze Zahl",
    "float_type": "keine Zahl",
    "float_parsing": "keine Zahl",
    "string_type": "kein Text",
    "list_type": "keine Liste",
    "dict_type": "kein Objekt",
    "model_type": "kein Objekt",
    "string_too_short": "leer",
    "string_too_long": "zu lang",
    "greater_than_equal": "zu klein",
    "less_than_equal": "zu groß",
}


def pruefe(modell: type[BaseModel], daten: dict) -> list[str]:
    """Regelverstöße als lesbare Zeilen ("adresse.plz: Format passt nicht (535474)"). Das
    Formular prüft dieselben Regeln (objektFehler in daten/schema.js); tests/felder_faelle.json
    prüft, dass beide dieselben Felder beanstanden."""
    try:
        modell.model_validate(daten)
    except ValidationError as exc:
        out = []
        for e in exc.errors():
            feld = ".".join(str(x) for x in e["loc"] if x != "[key]") or "(Datensatz)"
            if e["type"] == "value_error":
                text = str((e.get("ctx") or {}).get("error", e["msg"]))
                out += [t if not e["loc"] else f"{feld}.{t}" for t in text.split("; ")]
                continue
            text = _MELDUNG.get(e["type"], e["msg"])
            if e["type"] in ("greater_than_equal", "less_than_equal"):
                text += f" ({'mindestens' if e['type'] == 'greater_than_equal' else 'höchstens'} "
                text += f"{next(iter((e.get('ctx') or {}).values()), '')})"
            if e["type"] not in ("missing", "extra_forbidden") and e.get("input") not in (None, ""):
                text += f": {str(e['input'])[:60]}"
            out.append(f"{feld}: {text}")
        return out
    return []
