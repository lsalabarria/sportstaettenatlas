"""Das Datenmodell in LinkML (sportstaetten.yaml) und die Vorlagen für die Pydantic-Klassen.

sportstaetten.yaml   Klassen, Merkmale, Auswahllisten, Begriffe – hier wird das Modell geändert
vorlagen/            Vorlagen für LinkMLs PydanticGenerator (modellbau.py)
"""

from __future__ import annotations

from functools import cache
from importlib import resources
from typing import Any

import yaml

DATEI = "sportstaetten.yaml"


def roh() -> bytes:
    """Die YAML-Datei, wie sie ist."""
    return resources.files(__name__).joinpath(DATEI).read_bytes()


@cache
def schema() -> dict[str, Any]:
    """Das LinkML-Schema als dict (nicht verändern)."""
    return yaml.load(roh(), Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))


def annotation(element: dict, name: str) -> Any:
    """Wert einer Annotation, kurz (`name: x`) oder lang (`name: {value: x}`) geschrieben."""
    wert = (element.get("annotations") or {}).get(name)
    return wert.get("value") if isinstance(wert, dict) else wert


def typisch_fuer() -> dict[str, list[str]]:
    """Anlagentyp → Kategorien, für die er typisch ist (Titel). Typen ohne Angabe fehlen."""
    kategorien = {k["schluessel"]: k["titel"] for k in begriffe("Sportstaettenkategorie")}
    return {
        t["titel"]: [kategorien[k] for k in t["kategorien"]]
        for t in begriffe("Anlagentyp")
        if t["oberbegriff"] and t["kategorien"]
    }


def _liste(wert: Any) -> list[str]:
    """Annotation mit mehreren Schlüsseln, durch Komma getrennt; „keine“: leer."""
    return [x.strip() for x in str(wert or "").split(",") if x.strip() not in ("", "keine")]


def begriffe(liste: str) -> list[dict[str, Any]]:
    """Werte einer Auswahlliste mit Definition, in der Reihenfolge des Schemas."""
    return [
        {
            "schluessel": schluessel,
            "titel": w["title"],
            "beschreibung": (w.get("description") or "").strip(),
            "oberbegriff": w.get("is_a") or "",
            "synonyme": w.get("aliases") or [],
            "grenzfaelle": w.get("comments") or [],
            "quelle": annotation(w, "quelle") or "",
            "kategorien": _liste(annotation(w, "kategorien")),
            # Merkmale, die es bei diesem Anlagentyp gibt; None: nicht festgelegt
            "felder": _liste(f) if (f := annotation(w, "felder")) else None,
        }
        for schluessel, w in schema()["enums"][liste]["permissible_values"].items()
    ]
