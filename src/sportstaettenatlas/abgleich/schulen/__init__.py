"""Datenabgleich Schulen: Hat jede Schule eine Sportstätte in der Nähe?

Quelle: Schuldatenbank des Bildungsservers RLP (CSV-Export, https://bildung.rlp.de/schulen/service;
liegt in results/raw/schulen/, nicht im Git). Übernommen werden Schulnummer, Name, Schulart,
Adresse und Webseite – nie die Telefonnummer.

quelle.py           Export lesen (Kopf UTF-8, Zeilen Windows-1252)
lage.py             Lage aus der Adresse über Nominatim (OSM): eine Anfrage je Sekunde, Ergebnisse
                    in results/cache/schulen_lage.json – ein neuer Lauf fragt nur Neues an
umkreis.py          je Schule die Sportstätten im Umkreis (PRUEFUNG.schule_m), Ausnahmen aus
                    daten/abgleich/schulen.csv, Dateien für die Webseite (ohne Geo-Bibliotheken)
cli.py              Befehl `sportstaettenatlas schulen`; für `seite`: `fuer_webseite` speichert die
                    Schulen mit Lage (webseite/abgleich/schulen/), `auf_seite` gleicht ab
"""
