"""ALKIS-Abgleich: Sportstätten aus dem Liegenschaftskataster ableiten, mit daten/ vergleichen.

quellen.py          ALKIS-Dienst (WFS) und Ausschnitte
wfs.py              Laden, gekachelt und mit Zwischenspeicher in results/raw
regeln.toml,        Zuordnung von ALKIS-Nutzungen und Gebäudefunktionen zu Typen
klassifikation.py
kategorien.py       Kategorie des Atlas ↔ Typgruppe
pipeline.py         Sportstätten (Flächen) und Sportanlagen (Gebäude, Plätze) bauen
zuordnung.py        Sportstätten aus daten/ den ALKIS-Flächen zuordnen, Bericht
vor_ort.py          was ALKIS dort führt, wo nur daten/ eine Sportstätte kennt
stufen.py           Namen der Verifikationsstufen (ohne pandas)
verifikation.py     Verifikationsstufe und zusammengeführte Felder mit Herkunft
webdaten.py         Dateien für die Webseite
befunde.py          Befunde aus daten/abgleich/alkis.csv anwenden, neue Flächen finden
cli.py              Befehl `sportstaettenatlas alkis`
"""
