"""Analysen: Auswertungen, die den Datenbestand lesen (nie verändern) und Ergebnisse nach
results/ schreiben; Ergebnisse für den Reiter „Analysen“ der Webseite über `seite` in
webseite/analysen/<name>/ (im Git) und docs/daten/analysen/<name>/.

    crawler.py   Webseiten für Vereine ohne Webseite suchen → results/vereinswebseiten.csv
    versorgung.py  Sportstätten und Sportanlagen je 10 000 Einwohner und Kreis (Befehl
                 `einwohner`, Ergebnis über `seite`; im Browser: ANALYSEN in
                 webseite/app/ansichten/analysen.js)
    erreichbarkeit.py  Abstand der Einwohner (Zensus-Gitter) zur nächsten Sportstätte je Art
                 (Befehl `einwohner-gitter`, Ergebnis über `seite`)

Externe Datenquellen und ihr Abgleich mit dem Bestand (ALKIS) stehen in abgleich/. Ein Aufsatz
auf den Kern: importiert aus modell und bestand, nie aus pflege, abgleich oder webseite.
"""
