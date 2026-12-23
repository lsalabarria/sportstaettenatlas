"""Verifikationsstufen der ALKIS-Sportstätten (ohne pandas, für verifikation.py und befunde.py)."""

QUELLE_ALKIS = "ALKIS"
QUELLE_ATLAS = "Sportstättenatlas RLP"
STUFE_NUR_ALKIS = "nur ALKIS"
STUFE_BESTAETIGT = "bestätigt"
STUFE_UNBESTIMMT = "nur ALKIS – unbestimmt"
# bestätigt, aber die Sportstätte des Atlas ist stillgelegt (daten/stillgelegt/): ALKIS ist hier
# nicht aktuell (befunde.stillgelegte)
STUFE_NICHT_AKTUELL = "bestätigt – aber nicht aktuell"
