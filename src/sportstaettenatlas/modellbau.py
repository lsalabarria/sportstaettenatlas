"""Pydantic-Klassen (modell/erzeugt.py) aus dem LinkML-Schema erzeugen:

    uv run python -m sportstaettenatlas.modellbau

Nach jeder Änderung an modell/linkml/sportstaetten.yaml; der Pre-Commit-Hook macht es auch.
Dieses Modul importiert absichtlich nichts aus `modell`: Passt erzeugt.py noch nicht zu regeln.py,
ließe sich das Paket nicht laden – und die Datei damit nicht mehr erzeugen.

Grundlage ist LinkMLs eigener PydanticGenerator (gen-pydantic) mit eigenen Vorlagen
(modell/linkml/vorlagen/). Angepasst ist, was sonst nicht zu den Daten passte:

- Auswahllisten haben ihre Titel als Werte („Großspielfeld“), nicht die Schlüssel,
- „Anzahl je Wert“ (Klassen mit einem Schlüssel aus einer Auswahlliste und einer Anzahl) wird
  zu dict[Liste, Anzahl],
- Typen aus dem Schema (Jahr, Anzahl) behalten ihren Namen und ihre Grenzen,
- leere Listen statt None, eigene Basisklasse (modell/basis.py),
- `unit` wird zur Angabe `einheit`, die Regel „wenn A, dann auch B“ zur Angabe `braucht`.

Nur dieses Modul braucht `linkml` (Gruppe dev); zum Betrieb genügt die erzeugte Datei im Git.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml

ORDNER = Path(__file__).parent / "modell"
ZIEL = ORDNER / "erzeugt.py"
YAML = ORDNER / "linkml" / "sportstaetten.yaml"
EINFACH = {"string": "str", "integer": "int", "float": "float", "date": "date"}
PRAESENT = "PRESENT"


def _annotation(element: dict, name: str) -> Any:
    """Wert einer Annotation, kurz (`name: x`) oder lang (`name: {value: x}`) geschrieben."""
    wert = (element.get("annotations") or {}).get(name)
    return wert.get("value") if isinstance(wert, dict) else wert


def _braucht(klasse: str, regeln: list[dict]) -> dict[str, str]:
    """Regeln der Klasse → {Feld: Feld, das dann auch angegeben sein muss}. Andere Regeln kann
    der Generator nicht übersetzen: lieber abbrechen, als sie still zu übergehen."""
    out = {}
    for r in regeln:
        vor = r.get("preconditions", {}).get("slot_conditions", {})
        nach = r.get("postconditions", {}).get("slot_conditions", {})
        nur_da = all(b == {"value_presence": PRAESENT} for b in [*vor.values(), *nach.values()])
        if len(vor) != 1 or len(nach) != 1 or not nur_da:
            raise ValueError(
                f"{klasse}: Regel „{r.get('title')}“ kennt modellbau.py nicht – nach regeln.py?"
            )
        out[next(iter(vor))] = next(iter(nach))
    return out


def _je_wert(schema: dict, klasse: str) -> str | None:
    """dict[Liste, Anzahl] für eine Klasse aus Schlüssel und einem Wert, sonst None."""
    felder = schema["classes"][klasse]["attributes"]
    schluessel = [a for a in felder.values() if a.get("key")]
    werte = [a for a in felder.values() if not a.get("key")]
    if len(schluessel) != 1 or len(werte) != 1:
        return None
    return f"dict[{schluessel[0]['range']}, {werte[0]['range']}]"


def _range(schema: dict, name: str) -> str:
    return EINFACH.get(name, name)


def _feld(schema: dict, klasse: str, name: str) -> tuple[str, str]:
    """(Typ, Field(…)) eines Merkmals als Python-Text."""
    a = schema["classes"][klasse]["attributes"][name]
    braucht = _braucht(klasse, schema["classes"][klasse].get("rules") or [])
    # any_of mit string: die Liste ist nur ein Vorschlag, anderer Text ist erlaubt
    ranges = [x["range"] for x in a["any_of"]] if "any_of" in a else [a["range"]]
    typ = "str" if "string" in ranges else " | ".join(_range(schema, r) for r in ranges)
    args = []
    if a.get("multivalued"):
        je = _je_wert(schema, ranges[0]) if ranges[0] in schema["classes"] else None
        typ = je or f"list[{typ}]"
        args.append(f"default_factory={'dict' if je else 'list'}")
    elif _annotation(a, "leer_statt_fehlt"):
        args.append(f"default_factory=lambda: {typ}()")  # Klasse folgt evtl. erst später
    elif not a.get("required"):
        typ += " | None"
        args.append("default=None")
    args.append(f"title={a['title']!r}")
    for schluessel, arg in (
        ("description", "description"),
        ("minimum_value", "ge"),
        ("maximum_value", "le"),
    ):
        if schluessel in a:
            args.append(f"{arg}={a[schluessel]!r}")
    if "pattern" in a:
        args.append(f"pattern={a['pattern']!r}")
    extra = {}
    if "unit" in a:
        extra["einheit"] = a["unit"]["symbol"]
    if name in braucht:
        extra["braucht"] = braucht[name]
    if extra:
        args.append(f"json_schema_extra={extra!r}")
    return typ, f"Field({', '.join(args)})"


def _typen(schema: dict) -> str:
    """Typen des Schemas (ganze Zahlen mit Grenzen) als Annotated."""
    zeilen = []
    for name, t in schema["types"].items():
        marke = "JAHR, " if name == "Jahr" else ""
        grenzen = f"Field(ge={t['minimum_value']}, le={t['maximum_value']})"
        zeilen.append(f"{name} = Annotated[{EINFACH[t['typeof']]}, {marke}{grenzen}]")
    return "\n".join(zeilen)


def _enum(name: str, liste: dict) -> dict:
    """Schlüssel → Titel (als Zahl, wenn die Liste Zahlen enthält: Annotation ganze_zahlen)."""
    typ = int if _annotation(liste, "ganze_zahlen") else str
    werte = {
        k: {"label": k, "value": repr(typ(w["title"]))}
        for k, w in liste["permissible_values"].items()
    }
    return {"name": f"{name}({typ.__name__}, Enum)", "values": werte}


def erzeuge() -> str:
    """Text von erzeugt.py aus dem LinkML-Schema (braucht `linkml` und `ruff`)."""
    from linkml.generators.pydanticgen import PydanticGenerator

    schema = yaml.safe_load(YAML.read_text("utf-8"))

    class Generator(PydanticGenerator):
        def generate_enums(self, all_enums):
            return {n: _enum(n, schema["enums"][n]) for n in all_enums}

        def after_generate_class(self, result, sv):
            for name, attr in result.cls.attributes.items():
                attr.range, attr.predefined = _feld(schema, result.cls.name, name)
            return result

        def after_generate_classes(self, cls, sv):  # „Anzahl je Wert“ steckt als dict im Feld
            return [r for r in cls if not _je_wert(schema, r.cls.name)]

    text = Generator(
        str(YAML), template_dir=str(ORDNER / "linkml" / "vorlagen"), metadata_mode="None"
    ).serialize()
    text = text.replace("# TYPEN", _typen(schema))
    return _ruff(text)


def _ruff(text: str) -> str:
    """Einheitlich formatiert, damit ein Vergleich nur echte Unterschiede zeigt."""
    ruff = shutil.which("ruff", path=str(Path(sys.executable).parent)) or "ruff"
    # --exit-zero: hier nur sortieren und kürzen; was ruff sonst meldet, zeigt die CI am Ergebnis
    for befehl in (["check", "--fix", "--exit-zero", "--quiet"], ["format", "--quiet"]):
        text = subprocess.run(
            [ruff, *befehl, "--line-length", "100", "--stdin-filename", "erzeugt.py", "-"],
            input=text,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        ).stdout
    return text


def schreibe() -> bool:
    """erzeugt.py neu schreiben; True, wenn sich etwas änderte."""
    neu = erzeuge()
    if ZIEL.exists() and ZIEL.read_text("utf-8") == neu:
        return False
    ZIEL.write_text(neu, encoding="utf-8")
    return True


if __name__ == "__main__":
    print(f"{ZIEL}: {'neu geschrieben' if schreibe() else 'unverändert'}")
