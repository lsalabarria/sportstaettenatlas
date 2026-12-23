"""Grundlage der Pydantic-Klassen: gemeinsame Einstellungen, Regeln zwischen Feldern, Meldungen.

Die Klassen selbst erzeugt modellbau.py aus dem LinkML-Schema (erzeugt.py); sie erben von `Basis`.
"""

from __future__ import annotations

from functools import cache
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic.fields import FieldInfo

from ..hilfen import leer as _leer


class _Jahr:
    """Kennzeichen des Typs Jahr (eine ganze Zahl, die ein Kalenderjahr ist)."""

    def __repr__(self) -> str:
        return "Jahr"


# Kennzeichen am Typ Jahr (erzeugt.py): das Formular bietet dafür eine eigene Eingabe
JAHR = _Jahr()

# Meldungen der Regeln zwischen Feldern (zwischen_feldern; im Formular webseite/app/daten/schema.js). {feld}
# ist in Python der Name des Feldes (die Regelverstöße zählen danach), im Formular sein Titel.
MELDUNGEN = {
    "braucht": "{feld}: nötig, wenn {wenn} angegeben ist",
    "nachkommastellen": "{feld}: mindestens {n} Nachkommastellen ({wert} ist zu ungenau)",
    "teil_von": "{feld}: {fehlt} fehlt unter {unter}",
}


def _field(titel: str, beschreibung: str | None = None, pflicht: bool = False, **angaben):
    """Feld mit Beschriftung; Regeln (ge, le, pattern …), Vorgabe und Angaben für die Webseite."""
    regeln = {
        k: angaben.pop(k)
        for k in ("ge", "le", "pattern", "min_length", "max_length", "default", "default_factory")
        if k in angaben
    }
    if pflicht:
        regeln["default"] = ...
    elif "default_factory" not in regeln:
        regeln.setdefault("default", None)
    return Field(title=titel, description=beschreibung, json_schema_extra=angaben or None, **regeln)


class Basis(BaseModel):
    """Gemeinsame Einstellungen und die Regeln zwischen Feldern (Angaben braucht, teil_von)."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, use_enum_values=True)

    @model_validator(mode="after")
    def _regeln_zwischen_feldern(self):
        werte = {name: getattr(self, name) for name in type(self).model_fields}
        if fehler := zwischen_feldern(type(self), werte):
            raise ValueError("; ".join(m for _, _, m in fehler))
        return self


def feld_angaben(feld: FieldInfo) -> dict[str, Any]:
    """Die Angaben eines Feldes (json_schema_extra aus _field) – immer ein dict."""
    extra = feld.json_schema_extra
    return extra if isinstance(extra, dict) else {}


def beispiel(modell: type[BaseModel]) -> dict[str, Any]:
    """Das erste Beispiel aus model_config (json_schema_extra.examples)."""
    extra = modell.model_config.get("json_schema_extra")
    beispiele = extra.get("examples") if isinstance(extra, dict) else None
    erstes = beispiele[0] if isinstance(beispiele, list) and beispiele else None
    return dict(erstes) if isinstance(erstes, dict) else {}


@cache
def _zwischen_plan(
    modell: type[BaseModel],
) -> tuple[tuple[str, str | None, str | None, int | None, str | None, str | None], ...]:
    """Je Modelltyp einmal: pro Feld (Name, Titel, braucht, nachkommastellen, teil_von,
    Titel des teil_von-Feldes) – die wertunabhängigen Angaben für zwischen_feldern."""
    felder = modell.model_fields
    plan = []
    for name, feld in felder.items():
        extra = feld_angaben(feld)
        teil_von = extra.get("teil_von")
        plan.append(
            (
                name,
                feld.title,
                extra.get("braucht"),
                extra.get("nachkommastellen"),
                teil_von,
                felder[teil_von].title if teil_von else None,
            )
        )
    return tuple(plan)


def zwischen_feldern(modell: type[BaseModel], werte: dict) -> list[tuple[str, str, str]]:
    """Regeln zwischen Feldern (Angaben braucht, nachkommastellen, teil_von) für die Werte eines
    Objekts → [(Regel, Feld, Meldung)]. Dieselbe Rechnung wie regelFunde in webseite/app/daten/schema.js."""
    out = []
    for name, titel, braucht, nachkommastellen, teil_von, teil_von_titel in _zwischen_plan(modell):
        wert = werte.get(name)
        if braucht and not _leer(wert) and _leer(werte.get(braucht)):
            out.append(("braucht", braucht, MELDUNGEN["braucht"].format(feld=braucht, wenn=titel)))
        zahl = isinstance(wert, (int, float)) and not isinstance(wert, bool)
        if nachkommastellen and zahl and len(repr(wert).partition(".")[2]) < nachkommastellen:
            m = MELDUNGEN["nachkommastellen"].format(feld=name, n=nachkommastellen, wert=wert)
            out.append(("nachkommastellen", name, m))
        if teil_von and isinstance(wert, list) and wert:
            alle = werte.get(teil_von) or []
            if fehlt := [w for w in wert if w not in alle]:
                m = MELDUNGEN["teil_von"].format(
                    feld=name, fehlt=", ".join(map(str, fehlt)), unter=teil_von_titel
                )
                out.append(("teil_von", name, m))
    return out
