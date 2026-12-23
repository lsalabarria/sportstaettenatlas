# ADR-0010: Fachliche Definition des Datenmodells in LinkML

- Status: Vorgeschlagen
- Datum: 2026-12-23
- Beteiligte: Lennart (Entscheidung)
- Folgt aus: ADR-0009
- Verwandt: ADR-0001, ADR-0008
- Ersetzt: – (den Punkt „Später LinkML“ und die verworfene Alternative `gen-pydantic` in ADR-0009)

## Kontext und Problem

ADR-0009 hat die fachliche Definition vom Atlas getrennt, sie blieb aber Python-Code. Zugleich
stehen die Begriffe (Kategorien, Anlagentypen) mit ihren Definitionen in `dsa-definition` auf
openCode in LinkML – doppelt gepflegt und mit der Zeit verschieden. `dsa-definition` soll später
auch Merkmale, Sportkomplexe und Stützpunkte bekommen und dann vom Atlas eingebunden werden.

## Entscheidung

Die Definition steht in `modell/linkml/sportstaetten.yaml`, aufgebaut wie `dsa-definition`:
Klassen und Merkmale, Auswahllisten mit Schlüssel, Titel und Definition, Anlagentypen mit
`is_a` unter ihrem Oberbegriff.

- **Pydantic wird erzeugt.** `modellbau.py` nutzt den PydanticGenerator von LinkML mit eigenen
  Vorlagen und schreibt `modell/erzeugt.py`. Die Datei liegt im Git; `linkml` ist nur für die
  Entwicklung nötig (Gruppe `dev`), nicht zum Bauen der Webseite. Ein Test vergleicht beides.
- **Regeln, die LinkML nicht ausdrücken kann,** stehen in `modell/regeln.py` und werden über die
  erzeugten Klassen gelegt: Textlängen, Hinweise, Teilmengen. Die Merkmale je Anlagentyp stehen
  als Annotation `felder` am Typ im Schema.
- **In den Daten bleiben die Titel.** Der Generator macht sie zu den Werten der Auswahllisten.
- **Der Reiter „Datenmodell“** der Webseite ersetzt die erzeugte Datei
  `daten/erzeugt/datenmodell.md` und das mit Graphviz gezeichnete Diagramm.

## Konsequenzen

- Positiv: eine Quelle für Begriffe, Klassen und Webseite; ein Umzug nach openCode ist nur noch ein
  Umzug der Datei; Graphviz und erdantic entfallen.
- Preis: Nach einer Änderung am YAML muss `erzeugt.py` neu entstehen (macht der Pre-Commit-Hook);
  `linkml` bringt viele Pakete in die Entwicklungsumgebung; ein Feld mit besonderen Regeln steht an
  zwei Stellen (YAML und `regeln.py`).
- Die Anlagentypen sind seit Ende Dezember 2026 dieselben wie auf openCode; bei den Kategorien hat der
  Atlas zusätzlich „Leistungsstützpunkt“.
  Für fünf Typen nennt der Atlas mehr typische Kategorien (Bouleanlage, Bahnengolf, Kleinspielfeld,
  Skateplatz, Volleyballfeld); openCode zieht später nach.
- Offen: Umstieg der Daten von Titeln auf Schlüssel; Einbindung von `dsa-definition` als
  Paket in fester Version.

## Betrachtete Alternativen

- Eigener Lader, der Pydantic-Klassen beim Start aus dem YAML baut – verworfen: Die Klassen wären im
  Code nicht sichtbar, Typprüfung und Editor kennen sie nicht.
- `gen-pydantic` ohne Anpassung – verworfen: Auswahllisten hätten die Schlüssel als Werte, „Anzahl je
  Wert“ und die Grenzen eigener Typen gingen verloren.

## Auslöser für Neubewertung

`dsa-definition` enthält auch die Merkmale: Dann kommt das YAML von dort.
