"""Befehle des Datenabgleichs: ALKIS-Abgleich (`alkis`). Der Abgleich liest daten/ nur; seine
Ergebnisse landen in results/."""

from __future__ import annotations

from .alkis import cli as alkis_cli


def befehle(sub) -> None:
    """Befehle dieses Teils an den Parser von `sportstaettenatlas` hängen."""
    alkis_cli.befehle(sub)
