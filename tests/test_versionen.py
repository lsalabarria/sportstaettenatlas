"""Letzte Änderung je Sportstätte aus Git (webseite/versionen.py) – synthetisches Repository."""

import json
import os
import shutil
import subprocess

import pytest

from sportstaettenatlas.webseite import bauen, versionen

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git fehlt")


def _git(ordner, *args, datum=None):
    env = {**os.environ, "GIT_AUTHOR_NAME": "T", "GIT_AUTHOR_EMAIL": "t@example.org",
           "GIT_COMMITTER_NAME": "T", "GIT_COMMITTER_EMAIL": "t@example.org"}  # fmt: skip
    if datum:
        env |= {"GIT_AUTHOR_DATE": f"{datum}T12:00:00", "GIT_COMMITTER_DATE": f"{datum}T12:00:00"}
    subprocess.run(["git", "-C", str(ordner), *args], check=True, capture_output=True, env=env)


def _datei(pfad, inhalt):
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(json.dumps(inhalt), encoding="utf-8")


def test_letzte_aenderung_je_sportstaette(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_REPOSITORY", raising=False)
    monkeypatch.delenv("GITHUB_REF_NAME", raising=False)
    repo = tmp_path / "repo"
    daten = repo / "daten"
    a, b = daten / "RP" / "k1" / "s1", daten / "RP" / "k1" / "s2"
    _git(tmp_path, "init", "-q", "-b", "main", str(repo))
    _git(repo, "remote", "add", "origin", "https://nutzer:geheim@github.com/beispiel/atlas.git")
    _datei(a / "s1_meta.json", {"id": "s1"})
    _datei(b / "s2_meta.json", {"id": "s2"})
    _git(repo, "add", ".")
    _git(repo, "commit", "-qm", "eins", datum="2026-01-05")
    _datei(a / "anlage.json", {"typ": "Großspielfeld"})  # eine Anlage zählt für die Sportstätte
    _git(repo, "add", ".")
    _git(repo, "commit", "-qm", "zwei", datum="2026-03-01")

    bestand = [
        {"id": "s1", "_land": "RP", "_ordner": "k1"},
        {"id": "s2", "_land": "RP", "_ordner": "k1"},
        {"id": "s3", "_land": "RP", "_ordner": "k1"},  # nicht im Git
    ]
    je_id, url = versionen.je_sportstaette(bestand, daten)
    assert je_id == {
        "s1": ("2026-03-01", "daten/RP/k1/s1"),
        "s2": ("2026-01-05", "daten/RP/k1/s2"),
    }
    assert url == "https://github.com/beispiel/atlas/tree/main/"  # ohne Zugangsdaten

    d = {"name": "A", "kategorie": "Sportplatz", "lage": {"lon": 7.1, "lat": 50.1}}
    fc = bauen.bestand_geojson([{**d, "id": "s1"}, {**d, "id": "s3"}], versionen=(je_id, url))
    p1, p3 = (f["properties"] for f in fc["features"])
    assert (p1["geaendert"], p1["ordner"]) == ("2026-03-01", "daten/RP/k1/s1")
    assert "geaendert" not in p3 and fc["versionen"] == url


def test_ohne_git_und_flacher_klon(tmp_path, monkeypatch):
    monkeypatch.setenv("GITHUB_REPOSITORY", "beispiel/atlas")
    monkeypatch.setenv("GITHUB_REF_NAME", "main")
    assert versionen.je_sportstaette([], tmp_path) == ({}, "")
    assert "versionen" not in bauen.bestand_geojson([])
    quelle, klon = tmp_path / "quelle", tmp_path / "klon"
    _git(tmp_path, "init", "-q", str(quelle))
    _datei(quelle / "daten" / "x.json", {})
    _git(quelle, "add", ".")
    _git(quelle, "commit", "-qm", "eins")
    _git(quelle, "commit", "-qm", "zwei", "--allow-empty")
    _git(tmp_path, "clone", "-q", "--depth", "1", f"file://{quelle}", str(klon))
    assert versionen.letzte_aenderungen(klon / "daten") == {}  # lieber nichts als falsch
