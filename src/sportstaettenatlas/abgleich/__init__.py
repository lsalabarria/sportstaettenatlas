"""Datenabgleich: externe Datenquellen holen und mit dem Bestand vergleichen. Die Ergebnisse
landen in results/ und – für den Reiter „Datenabgleich“ der Webseite – über `seite` in
webseite/abgleich/<name>/ (im Git) und docs/daten/abgleich/<name>/.

    alkis/       Abgleich mit dem Liegenschaftskataster (Befehl `alkis`; im Browser gehört dazu
                 ein Eintrag in ANALYSEN in webseite/app/ansichten/analysen.js)

Später kommen weitere Quellen dazu (Schulregister, Fußballplätze). Ein Aufsatz auf den Kern:
liest daten/ nur über bestand und ändert es nie; importiert aus modell und bestand, nie aus
pflege, analysen oder webseite (tests/test_aufbau.py).
"""
