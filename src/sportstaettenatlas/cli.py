"""Kommandozeile `sportstaettenatlas` – die Befehle stehen in README.md („Befehle“) und
unter `sportstaettenatlas --help`. Jeder Teil bringt seine Befehle selbst mit (cli.py in
pflege/, bestand/, webseite/, modell/, abgleich/, analysen/).
"""

from __future__ import annotations

import argparse
import logging
import os

from .abgleich import cli as abgleich_cli
from .analysen import cli as analysen_cli
from .bestand import cli as bestand_cli
from .hilfen import LAENDER, setze_land
from .modell import cli as modell_cli
from .pflege import cli as pflege_cli
from .webseite import cli as webseite_cli


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="sportstaettenatlas", description="Offener Sportstättenatlas.")
    p.add_argument("-v", "--verbose", action="store_true")
    p.add_argument(
        "--land",
        default=os.environ.get("SPORTSTAETTENATLAS_LAND", "rp"),
        choices=sorted(LAENDER),
        help="Bundesland (Standard: rp bzw. SPORTSTAETTENATLAS_LAND)",
    )
    sub = p.add_subparsers(dest="befehl", required=True)
    for teil in (pflege_cli, bestand_cli, webseite_cli, modell_cli, analysen_cli, abgleich_cli):
        teil.befehle(sub)

    args = p.parse_args(argv)
    setze_land(args.land)
    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(levelname)s %(message)s",
    )
    from tqdm.contrib.logging import logging_redirect_tqdm

    with logging_redirect_tqdm():  # Log-Zeilen erscheinen über dem Fortschrittsbalken
        args.func(args)


if __name__ == "__main__":
    main()
