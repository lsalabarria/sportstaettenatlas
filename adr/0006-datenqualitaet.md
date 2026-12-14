# ADR-0006: Datenqualität – Regeln im Modell, Prüfung im Bestand

- Status: Vorgeschlagen
- Datum: 2026-12-14
- Beteiligte: Lennart (Entwurf); Abstimmung offen
- Folgt aus: ADR-0001, ADR-0003
- Verwandt: ADR-0004
- Ersetzt: –

## Kontext und Problem

Die dateibasierte Ablage (ADR-0003) hat keine Datenbank-Constraints. Qualität und
referenzielle Integrität müssen daher aktiv geprüft werden – früh beim Einreichen
und laufend über den ganzen Bestand.

## Entscheidung

Qualität wird datengetrieben gesichert. Harte Regeln im Modell (Pflichtfelder,
Formate, `braucht`/`teil_von`/`nachkommastellen`) machen einen Datensatz
ungültig. Weiche Regeln (Hinweise) landen in `daten/erzeugt/regelverstoesse.csv`
und im Formular, ohne zu invalidieren. Dasselbe Regelwerk gilt in Python (Kern)
und im Browser-Formular – gespiegelt und durch geteilte Testfälle
(`tests/regeln_faelle.json`) gleichgehalten. Der Befehl `pruefen` prüft den
gesamten Bestand.

## Begründung

- Ein Regelwerk, an zwei Orten (Python und JavaScript), durch geteilte Tests
  gleichgehalten.
- Die Trennung hart/weich hält den Bestand gültig und macht trotzdem
  Auffälligkeiten sichtbar.
- Läuft ohne Server, passt zu ADR-0001 und ADR-0003.

## Konsequenzen

- Positiv: Fehler fallen früh (Formular) und laufend (`pruefen`, CI) auf; der
  Bestand bleibt gültig.
- Preis: Regeln an zwei Stellen pflegen – die geteilten Tests sichern die
  Gleichheit; eine neue Prüfung braucht einen Eintrag in `PRUEFUNGEN`, der README
  und den Testfällen.
- `pruefen` läuft über den ganzen Bestand; die Laufzeit ist relevant (zuletzt
  optimiert).

## Betrachtete Alternativen

- Datenbank-Constraints und Trigger – brauchen einen Server (gegen
  ADR-0001/0003).
- Validierung nur im Formular – dann driften direkt bearbeitete Daten
  unkontrolliert.
- Nur manuelle Prüfung – bei wachsendem Bestand nicht nachhaltig.

## Auslöser für Neubewertung

Das Regelwerk wird zu groß oder `pruefen` zu langsam für Pre-commit und CI, oder
es entsteht Bedarf an serverseitiger Validierung.
