# Architekturentscheidungen (ADR)

Hier steht je Datei eine wesentliche Entscheidung über Aufbau und Betrieb des
Sportstättenatlas: worum es ging, wie wir uns entschieden haben und was daraus
folgt. So bleibt nachvollziehbar, warum etwas so ist – für uns später und für
Mitlesende (Hochschule, Fachleute, Stakeholder).

## Wie wir ADRs führen

- Eine Entscheidung, eine Datei: `NNNN-kurztitel.md`, fortlaufend nummeriert
  (`0001-…`, `0002-…`). Vorlage: `0000-vorlage.md`.
- Eine Entscheidung wird nicht gelöscht oder umgeschrieben. Ändert sie sich,
  bekommt die alte den Status „Abgelöst durch ADR-XXXX“, und die neue verweist
  mit „Ersetzt“ zurück. Der Verlauf steht ohnehin im Git.
- Status: **Vorgeschlagen** (zur Diskussion), **Angenommen** (gilt),
  **Abgelöst** (durch eine neue ersetzt), **Überholt** (gilt nicht mehr, ohne
  Nachfolger).

## Aufbau: eine Leitentscheidung, aus der vieles folgt

Viele Festlegungen sind keine eigenständigen Entscheidungen, sondern folgen aus
einer Leitentscheidung. Damit die ADRs nicht dasselbe mehrfach begründen, gibt
es **ADR-0001** als Leitentscheidung; die übrigen verweisen mit „Folgt aus:
ADR-0001“ darauf und begründen nur noch das Eigene.

Die Leitentscheidung in Kürze: Die Seite läuft serverlos, solange keine
Anforderung einen Server nötig macht; wo möglich wird vorhandene
Code-Infrastruktur genutzt (Git, LimeSurvey, statisches Hosting) statt eigenem
Betrieb; den Kern bildet das Fachliche (`modell`, `bestand`, `pflege`), auf das
Aufsätze und Webseite nur zugreifen. Daraus folgen die statische Seite, die
Datenablage in Git, der Vorschlagsprozess über LimeSurvey und weiteres.

## Bedingte Entscheidungen

Mehrere Entscheidungen gelten nur „bis“ bzw. „solange“ – serverlos, bis eine
Anforderung einen Server verlangt; Daten im öffentlichen Git, bis Beschränkungen
ein privates nötig machen. Solche ADRs nennen im Feld „Auslöser für
Neubewertung“ die Bedingung, bei der neu zu entscheiden ist. So ist die
Alternative schon festgehalten, bevor sie gebraucht wird.

## Bezug zum Code

Betrifft eine Entscheidung den Code, nennt der ADR die betroffenen Stellen (etwa
die Schichten unter `src/sportstaettenatlas/`). Größere Umsetzungen nennen die
ADR-Nummer in der Commit-Message, damit Entscheidung und Code nicht
auseinanderlaufen.

## Übersicht

| Nr | Titel | Status | Folgt aus |
|----|-------|--------|-----------|
| [0001](0001-technikwahl-serverlos-code-infrastruktur.md) | Serverlos betreiben, Code-Infrastruktur nutzen, fachlicher Kern (Technikwahl) | Vorgeschlagen | – |
| [0002](0002-statische-website.md) | Statische Website | Vorgeschlagen | 0001 |
| [0003](0003-daten-dateibasiert-in-git.md) | Daten dateibasiert in Git ablegen (Option: privates Git) | Vorgeschlagen | 0001 |
| [0004](0004-vorschlagsprozess-limesurvey-git.md) | Vorschlagsprozess über LimeSurvey und Git | Vorgeschlagen | 0001 |
| [0005](0005-nutzermodell-offen.md) | Offenes Nutzermodell, Nachschärfen bei Missbrauch | Vorgeschlagen | 0001, 0004 |
| [0006](0006-datenqualitaet.md) | Datenqualität: Regeln im Modell, Prüfung im Bestand | Vorgeschlagen | 0001, 0003 |
| [0007](0007-datenschutz-kontaktdaten.md) | Datenschutz: keine personenbezogenen Kontaktdaten im öffentlichen Bestand | Vorgeschlagen | 0001, 0003 |
| [0008](0008-lizenzen.md) | Lizenzen für Code und Daten | Vorgeschlagen | 0001 |
| [0009](0009-definition-getrennt-von-umsetzung.md) | Definition des Datenmodells getrennt von der Umsetzung | Vorgeschlagen | 0001 |
| [0010](0010-datenmodell-in-linkml.md) | Fachliche Definition des Datenmodells in LinkML | Vorgeschlagen | 0009 |

## Mögliche weitere ADRs

Themen, die noch eine eigene Entscheidung verdienen könnten:

- **Verwaltungsgrenzen und Geodaten** – Bezug der Gebiete (BKG VG250,
  dl-de/by-2-0), Koordinatensystem, Vereinfachung.
- **Typ- und Merkmalssystem** – datengetriebene Felder je Anlagentyp und
  Kategorie (`MERKMALE`, `KATEGORIE_MERKMALE`), eigene Typcodes.
- **Abgleich mit externen Quellen** – ALKIS, Schulregister, fussball.de (nur über
  eine geklärte Lieferung, nicht crawlen).
- **Bauen und Auslieferung** – die GitHub Action hält die erzeugten Dateien
  aktuell; Pre-commit-Hooks prüfen vor jedem Commit.
- **Mehrere Länder** – Struktur für weitere Bundesländer (zuerst Rheinland-Pfalz).
