# ADR-0002: Statische Website

- Status: Vorgeschlagen
- Datum: 2026-12-14
- Beteiligte: Lennart (Entwurf); Abstimmung offen
- Folgt aus: ADR-0001
- Verwandt: ADR-0004
- Ersetzt: –

## Kontext und Problem

Der Atlas zeigt den Bestand als Karte, Liste, Übersicht und Datenabgleich und
nimmt Vorschläge entgegen. Aus ADR-0001 folgt: ohne eigenen Server. Wie wird die
Seite dann ausgeliefert?

## Entscheidung

Die Webseite ist statisch – HTML, CSS und JavaScript ohne serverseitige Logik.
Sie wird aus den Daten gebaut (`bauen.py` erzeugt `docs/` samt `schema.json` und
GeoJSON) und als statische Seite gehostet (GitHub Pages). Suche, Filter und
Formularlogik laufen im Browser.

## Begründung

- Kein Betrieb, schnelle Auslieferung, alles im Git versioniert, der Build ist
  reproduzierbar.
- Das Datenmodell wird als `schema.json` mitgeliefert, sodass Formular, Popup und
  Liste aus einer Quelle arbeiten.

## Konsequenzen

- Positiv: nichts zu betreiben, einfache Veröffentlichung, jede Version
  nachvollziehbar.
- Preis: alle Daten müssen zur Bauzeit vorliegen; alles läuft im Browser; sehr
  große Datenmengen oder serverseitige Suche sprengen das Modell.
- Folge: das Vorschlagsformular schickt an LimeSurvey statt an ein eigenes
  Backend (ADR-0004).

## Betrachtete Alternativen

- Serverseitig gerendert (SSR) oder Single-Page-App mit eigener API – braucht
  einen Server (gegen ADR-0001).
- Fertiges Kartenportal oder CMS – weniger Kontrolle, Betrieb bzw.
  Lizenzkosten.

## Auslöser für Neubewertung

Datenmenge oder Interaktion, die der Browser nicht mehr trägt – etwa wenn eine
serverseitige Suche oder Filterung über sehr viele Objekte nötig wird.
