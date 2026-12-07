"""Datenabgleich: externe Datenquellen holen und mit dem Bestand vergleichen. Die Ergebnisse
landen in results/ und – für den Reiter „Datenabgleich“ der Webseite – über `seite` in
webseite/abgleich/<name>/ (im Git) und docs/daten/abgleich/<name>/.

    alkis/       Abgleich mit dem Liegenschaftskataster (Befehl `alkis`; im Browser gehört dazu
                 ein Eintrag in ABGLEICH in webseite/app/ansichten/abgleich.js)
    schulen/     Schulen der Schuldatenbank: Sportstätte im Umkreis? (Befehl `schulen`)

Befunde zu Einträgen einer Quelle (keine Sportstätte, gibt es nicht mehr, gehört zu einer
Sportstätte) stehen in daten/abgleich/<quelle>.csv (bestand/befunde.py); der Abgleich liest
und wendet sie an, schreibt sie aber nie.

Später kommen weitere Quellen dazu (z. B. Fußballplätze). Ein Aufsatz auf den Kern:
liest daten/ nur über bestand und ändert es nie; importiert aus modell und bestand, nie aus
pflege, analysen oder webseite (tests/test_aufbau.py).
"""
