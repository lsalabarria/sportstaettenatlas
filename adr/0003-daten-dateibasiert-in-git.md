# ADR-0003: Daten dateibasiert in Git ablegen

- Status: Vorgeschlagen
- Datum: 2026-12-14
- Beteiligte: Lennart (Entwurf); Abstimmung offen
- Folgt aus: ADR-0001
- Verwandt: ADR-0006
- Ersetzt: –

## Kontext und Problem

Der Bestand braucht Versionierung, Nachvollziehbarkeit und Review – ohne
Datenbankbetrieb (ADR-0001). Wie und wo liegen die Daten?

## Entscheidung

Die Daten liegen dokumentorientiert als einzelne JSON-Dateien im
Git-Repository („NoSQL in Dateien"): je Sportstätte ein Ordner mit
`<id>_meta.json` und je Sportanlage eine eigene Datei; Organisationen,
Sportkomplexe und Stützpunkte als eigene Dateien. Struktur und Gültigkeit kommen
aus dem Pydantic-Modell. Der Verlauf ist die Git-Historie.

## Begründung

- Git liefert Versionierung, Historie, Diffs und Review ohne Eigenbetrieb.
- Eine Datei je Objekt ist gut les-, diff- und prüfbar; das Modell erzwingt die
  Struktur.
- Passt zu ADR-0001: kein Datenbankbetrieb.

## Konsequenzen

- Positiv: jede Änderung nachvollziehbar, Review über Git, keine Datenbank nötig.
- Preis: Schreibzugriff läuft über Git (Commit/Pull-Request), nicht live; keine
  Fremdschlüssel – referenzielle Integrität sichern Prüfungen (ADR-0006);
  Auswertungen laufen als Batch.
- Personen- und Kontaktdaten gehören nicht in ein öffentliches Repository und
  werden weder importiert noch veröffentlicht.

## Betrachtete Alternativen

- Relationale Datenbank mit `meldung`/`historie`/`quelle` und bitemporaler
  Historie (siehe `datenmodell/sportstaettenregister_schema.sql`) – besser direkt
  auswertbar, aber Serverbetrieb nötig.
- Dokumentdatenbank (JSONB je Typ wie bei LIPAS) – flexibel, aber Server und
  schwerer über Git nachvollziehbar.

## Auslöser für Neubewertung

Beschränkungen, die ein öffentliches Repository ausschließen – etwa
personenbezogene oder anderweitig geschützte Daten oder nötige
Zugriffsbeschränkung. Dann: Daten in ein privates Git verlagern, gegebenenfalls
als öffentlicher plus geschützter Teil.
