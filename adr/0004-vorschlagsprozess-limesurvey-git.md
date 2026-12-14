# ADR-0004: Vorschlagsprozess über LimeSurvey und Git

- Status: Vorgeschlagen
- Datum: 2026-12-14
- Beteiligte: Lennart (Entwurf); Abstimmung offen
- Folgt aus: ADR-0001
- Verwandt: ADR-0002, ADR-0005, ADR-0006
- Ersetzt: –

## Kontext und Problem

Nutzer sollen Korrekturen und Ergänzungen melden können. Ohne eigenes Backend
(ADR-0001) braucht es einen Weg, Einreichungen entgegenzunehmen, zu prüfen und
nachvollziehbar in den Bestand zu übernehmen.

## Entscheidung

Das Formular der statischen Seite übergibt einen Vorschlag als JSON an eine
LimeSurvey-Umfrage. Aus dem LimeSurvey-Export erzeugt der Befehl `vorschlaege`
die Vorschläge; sie werden über Git geprüft und übernommen oder abgelehnt. Die
Provenienz steht im Git (`daten/vorschlaege_uebernommen.txt`,
`daten/vorschlaege_abgelehnt.txt`), sodass nichts doppelt auftaucht.

## Begründung

- LimeSurvey ist vorhanden und nimmt Einreichungen ohne Eigenbetrieb entgegen.
- Die Übernahme über Git bringt Review und Historie mit.
- Einreichen, Prüfen und Übernehmen sind getrennt – ein bewusster Prüfschritt vor
  der Veröffentlichung.

## Konsequenzen

- Positiv: kein eigenes Formular-Backend, Vorschläge nachvollziehbar, Qualität
  durch den Prüfschritt.
- Preis: Vorschläge sind nicht sofort live (Batch-Übernahme); LimeSurvey ist eine
  Abhängigkeit; die URL-Länge begrenzt die Größe eines Vorschlags (große
  Vorschläge aufteilen).

## Betrachtete Alternativen

- Eigenes Formular-Backend oder eine API – braucht einen Server (gegen ADR-0001).
- Direkte Git-Pull-Requests durch Nutzer – für die Zielgruppe zu technisch.
- Direkte Veröffentlichung ohne Prüfschritt (wie bei LIPAS, wo Berechtigte sofort
  publizieren) – verworfen, weil ein Prüfschritt zur Qualitätssicherung gewollt
  ist.

## Auslöser für Neubewertung

Bedarf an sofortiger Übernahme, an verlässlicher Zuordnung des Einreichers oder
an Rollen – dann greift ADR-0005 beziehungsweise ein Server (ADR-0001).
