"""Wann sich eine Sportstätte zuletzt geändert hat und wo ihre Dateien im Git-Repository liegen –
aus der Versionierung, nicht aus dem Datenmodell. Die Liste der Webseite zeigt das Datum mit
einem Link auf den Ordner bei GitHub, dort steht die genaue Historie.

Zählt jeder Commit, der eine Datei im Ordner der Sportstätte geändert hat, auch Umbauten
(Migrationen, Verschieben). Ohne Git oder bei einem flachen Klon (nur der letzte Commit, z. B.
actions/checkout ohne fetch-depth: 0) gibt es keine Daten statt falscher.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path


def _git(ordner: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(ordner), *args], capture_output=True, text=True, check=True
    ).stdout


def letzte_aenderungen(ordner: Path) -> dict[Path, str]:
    """Ordner (absolut) → Tag (JJJJ-MM-TT) des letzten Commits, der eine Datei darin geändert
    hat, für alle Ordner unter `ordner`. Leer ohne Git oder bei einem flachen Klon."""
    try:
        if _git(ordner, "rev-parse", "--is-shallow-repository").strip() == "true":
            return {}
        wurzel = Path(_git(ordner, "rev-parse", "--show-toplevel").strip())
        log = _git(ordner, "log", "--format=%x00%cs", "--name-only", "--", ".")
    except (OSError, subprocess.CalledProcessError):
        return {}
    out: dict[Path, str] = {}
    tag = ""
    for zeile in log.splitlines():
        if zeile.startswith("\0"):
            tag = zeile[1:]
        elif zeile and tag:
            out.setdefault((wurzel / zeile).parent, tag)  # neueste zuerst
    return out


def github_url(ordner: Path) -> str:
    """Adresse zum Ansehen von Dateien bei GitHub, z. B.
    "https://github.com/<owner>/<repo>/tree/<Zweig>/" – in GitHub Actions aus der Umgebung,
    sonst aus dem Remote „origin“ (nur github.com, ohne Zugangsdaten). "" ohne GitHub."""
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    zweig = os.environ.get("GITHUB_REF_NAME", "")
    try:
        if not repo:
            remote = _git(ordner, "remote", "get-url", "origin").strip()
            m = re.search(r"github\.com[:/]([\w.-]+)/([\w.-]+?)(?:\.git)?/?$", remote)
            repo = f"{m[1]}/{m[2]}" if m else ""
        if repo and not zweig:
            zweig = _git(ordner, "rev-parse", "--abbrev-ref", "HEAD").strip()
    except (OSError, subprocess.CalledProcessError):
        pass
    if not repo:
        return ""
    return f"https://github.com/{repo}/tree/{zweig if zweig and zweig != 'HEAD' else 'HEAD'}/"


def je_sportstaette(bestand: list[dict], daten: Path) -> tuple[dict[str, tuple[str, str]], str]:
    """Für die Webseite: ID → (Tag der letzten Änderung, Pfad des Ordners im Repository) und
    die Adresse bei GitHub (github_url). Leer, wenn Git fehlt."""
    daten = daten.resolve()
    tage = letzte_aenderungen(daten)
    if not tage:
        return {}, ""
    try:
        wurzel = Path(_git(daten, "rev-parse", "--show-toplevel").strip())
    except (OSError, subprocess.CalledProcessError):
        return {}, ""
    out = {}
    for d in bestand:
        if not (d.get("_land") and d.get("_ordner")):
            continue
        st = daten / d["_land"] / d["_ordner"] / d["id"]
        if st in tage:
            out[d["id"]] = (tage[st], st.relative_to(wurzel).as_posix())
    return out, github_url(daten)
