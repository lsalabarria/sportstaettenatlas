"""Datenmodell des Sportstättenatlas – die einzige Stelle, an der Felder und Regeln stehen.

    klassen.py   setzt das Modell zusammen (ADR-0009), hier liest der übrige Code:
      definition.py   fachliche Definition: Klassen, Felder, Auswahllisten, Regeln
      profil.py       Profil Rheinland-Pfalz (Lage im Land, Organisationen, Prüfgrenzen …)
      darstellung.py  Abschnitte und Eingaben im Formular, Übersicht, Ablage
      vorschlag.py    Vorschlag aus dem Formular, Löschgründe, Datenquellen
    hinweise.py  Hinweis-Regeln (melden nur, z. B. Sanierung vor Baujahr) und ihre Auswertung
    anlagen.py   Schreibweisen der Anlagentypen bereinigen (die Typen: definition.py)
    werte.py     Werte aus Text lesen und bereinigen (CSV, Altdaten)
    export.py    Schema für die Webseite (schema.json)
    doku.py      Feldtabellen und Diagramm (Befehl `modell`)

Dieses Paket importiert nichts aus den anderen Teilen (bestand, pflege, abgleich, analysen,
webseite).
"""

from .doku import (  # noqa: F401
    ERZEUGT,
    aktualisiere_readme,
    alten_block_ersetzen,
    felder_tabelle,
    fuer_text,
    nur_fuer,
    readme_block,
    schreibe_doku,
    zeichne,
)
from .export import schema  # noqa: F401
from .hinweise import abstand_m, finde_hinweise, norm_name  # noqa: F401
from .klassen import *
