# ADR-0001: Serverlos betreiben, Code-Infrastruktur nutzen, fachlicher Kern

- Status: Vorgeschlagen
- Datum: 2026-12-14
- Beteiligte: Lennart (Entwurf); Abstimmung mit Hochschule und Stakeholdern offen
- Folgt aus: –
- Verwandt: ADR-0002, ADR-0003, ADR-0004, ADR-0005, ADR-0006
- Ersetzt: –

## Kontext und Problem

Der Sportstättenatlas löst ein Alt-System (PHP/Laravel, eigener Server,
Datenbank) ab. Es ist ein Hochschulprojekt mit begrenzten Betriebsressourcen;
die Lösung soll wartbar, nachvollziehbar und nachnutzbar bleiben, und die Daten
sind öffentlich. Die Grundfrage: Wie viel eigener Betrieb (Server, Datenbank,
Dienste) ist nötig – und wie halten wir das Fachliche unabhängig von dieser
Technik?

## Entscheidung

Wir betreiben den Atlas serverlos, solange keine Anforderung einen Server
zwingend macht. Wo es geht, nutzen wir vorhandene, erprobte Code-Infrastruktur
(Git, LimeSurvey, statisches Hosting) statt eigener Dienste. Den Kern bildet das
Fachliche: die Schichten `modell`, `bestand` und `pflege` kennen weder die
Aufsätze (`abgleich`, `analysen`) noch die `webseite`; ein Test sichert diese
Importrichtung.

## Begründung

- Kein Serverbetrieb heißt kein laufender Wartungs-, Sicherheits- und
  Kostenaufwand – entscheidend für ein kleines Team.
- Git, LimeSurvey und statisches Hosting sind vorhanden, erprobt und ohne
  Eigenbetrieb nutzbar.
- Ein von der Technik unabhängiger fachlicher Kern ist testbar und überlebt
  einen späteren Technikwechsel.

## Konsequenzen

- Positiv: minimaler Betrieb, alles im Git versioniert und reproduzierbar, klarer
  Aufbau.
- Preis: keine serverseitige Logik – Schreibzugriff, Rechteprüfung und
  Auswertungen laufen nicht live, sondern über Git bzw. als Batch.
- Folgeentscheidungen: statische Seite (ADR-0002), Daten in Git (ADR-0003),
  Vorschläge über LimeSurvey (ADR-0004), offenes Nutzermodell ohne serverseitiges
  Login (ADR-0005), Datenqualität über Prüfungen statt DB-Constraints (ADR-0006).

## Betrachtete Alternativen

- Server-Stack wie LIPAS (Clojure, PostgreSQL/PostGIS, Elasticsearch, GeoServer,
  Docker) – mächtig und gut auswertbar, aber Dauerbetrieb, Personal und Kosten.
  Verworfen wegen Betriebslast.
- Klassisches CMS oder eigenes Backend mit Datenbank – verworfen aus demselben
  Grund.

## Auslöser für Neubewertung

Eine Anforderung, die serverseitige Logik zwingend macht: Schreibzugriff vieler
Nutzer in Echtzeit, serverseitige Rechteprüfung, sehr große Datenmengen oder
personenbezogene bzw. geschützte Daten, die nicht öffentlich liegen dürfen.
