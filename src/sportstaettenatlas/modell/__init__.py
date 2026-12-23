"""Datenmodell des Sportstättenatlas – die einzige Stelle, an der Felder und Regeln stehen.

    klassen.py   setzt das Modell zusammen (ADR-0009), hier liest der übrige Code:
      linkml/         die Quelle in LinkML: Klassen, Felder, Auswahllisten, Begriffe (ADR-0010)
      erzeugt.py      daraus erzeugte Pydantic-Klassen (../modellbau.py), nicht von Hand ändern
      regeln.py       Regeln, die LinkML nicht ausdrücken kann (Länge, Hinweise, Merkmale je Typ)
      definition.py   fachliche Definition: erzeugte Klassen mit diesen Regeln
      profil.py       Profil Rheinland-Pfalz (Lage im Land, Organisationen, Prüfgrenzen …)
      darstellung.py  Abschnitte und Eingaben im Formular, Übersicht, Ablage
      vorschlag.py    Vorschlag aus dem Formular, Löschgründe, Datenquellen
    hinweise.py  Hinweis-Regeln (melden nur, z. B. Sanierung vor Baujahr) und ihre Auswertung
    anlagen.py   Schreibweisen der Anlagentypen bereinigen (die Typen: linkml/)
    werte.py     Werte aus Text lesen und bereinigen (CSV, Altdaten)
    export.py    Schema für die Webseite (schema.json)
    doku.py      Reiter „Datenmodell“ der Webseite (datenmodell.json, vorschlagsformat.json)

Dieses Paket importiert nichts aus den anderen Teilen (bestand, pflege, abgleich, analysen,
webseite).
"""

from .doku import datenmodell, fuer_text, vorschlagsformat  # noqa: F401
from .export import schema  # noqa: F401
from .hinweise import abstand_m, finde_hinweise, norm_name  # noqa: F401
from .klassen import *
