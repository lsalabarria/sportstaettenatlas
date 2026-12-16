"""Schnappschuss des Datenmodells: das Schema für die Webseite (schema.json) und die Feldtabellen
(datenmodell.md), so wie sie aus modell/ entstehen.

Der Test sichert Umbauten ab, die am Ergebnis nichts ändern sollen (ADR-0009: Definition,
Profil, Darstellung und Vorschlag getrennt). Ändert sich das Modell gewollt, die Schnappschüsse
neu schreiben und den Unterschied im Commit ansehen:

    SCHNAPPSCHUSS=neu pytest tests/test_schnappschuss.py
"""

import json
import os
from pathlib import Path

import pytest

from sportstaettenatlas import modell

ORDNER = Path(__file__).parent / "schnappschuss"
NEU = os.environ.get("SCHNAPPSCHUSS") == "neu"


def _vergleiche(name: str, text: str) -> None:
    pfad = ORDNER / name
    if NEU:
        ORDNER.mkdir(exist_ok=True)
        pfad.write_text(text, encoding="utf-8")
        pytest.skip(f"{name} neu geschrieben")
    assert pfad.exists(), f"{pfad} fehlt – SCHNAPPSCHUSS=neu pytest {Path(__file__).name}"
    assert text == pfad.read_text(encoding="utf-8"), (
        f"{name} weicht vom Schnappschuss ab; gewollt? SCHNAPPSCHUSS=neu pytest "
        f"tests/{Path(__file__).name}"
    )


def test_schema():
    text = json.dumps(modell.schema(), ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    _vergleiche("schema.json", text)


def test_datenmodell_md():
    _vergleiche("datenmodell.md", modell.readme_block())
