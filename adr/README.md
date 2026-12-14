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
| 0001 | Serverlos betreiben, Code-Infrastruktur nutzen, fachlicher Kern (Technikwahl) | geplant | – |
| 0002 | Statische Website | geplant | 0001 |
| 0003 | Daten dateibasiert in Git ablegen (Option: privates Git) | geplant | 0001 |
| 0004 | Vorschlagsprozess über LimeSurvey und Git | geplant | 0001 |
| 0005 | Nutzermanagement | geplant | 0001, 0004 |
| 0006 | Datenqualität: Regeln im Modell, Prüfung im Bestand | geplant | 0001, 0003 |
