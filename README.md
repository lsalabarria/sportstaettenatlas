# Sportstättenatlas Rheinland-Pfalz

Ein offener Sportstättenatlas. Der **Datenbestand** liegt im Git: nach Kreisen geordnet, ein
Ordner je Sportstätte mit einer Datei je Sportanlage, dazu ein Verzeichnis der Organisationen.
Eine **statische Webseite** auf GitHub Pages zeigt ihn als Karte, Liste und Übersicht und nimmt
Vorschläge über LimeSurvey entgegen. Der **Datenabgleich** prüft den Bestand gegen externe
Quellen (Liegenschaftskataster ALKIS, Schuldatenbank) und listet die Regelverstöße; die
**Analysen** werten ihn aus (Versorgung je Kreis).

Was im Datenbestand steht, alle Felder und wie man Daten ändert oder einliest:
**[daten/README.md](daten/README.md)**.

## Inhalt

- [Aufbau](#aufbau)
- [Installation](#installation)
- [Befehle](#befehle)
- [Datenmodell im Code](#datenmodell-im-code)
- [Prüfungen](#prüfungen)
- [Webseite](#webseite)
- [Vorschläge übernehmen (Anleitung)](#vorschläge-übernehmen-anleitung)
- [Kontaktdaten](#kontaktdaten)
- [ALKIS-Abgleich](#alkis-abgleich)
- [Versorgung je Kreis](#versorgung-je-kreis)
- [Schulen](#schulen)
- [Code](#code)
- [Tests](#tests)

## Aufbau

```
daten/      Datenbestand (im Git, von Hand gepflegt): Sportstätten, Sportkomplexe, Stützpunkte,
            Organisationen – siehe daten/README.md
webseite/   für die Webseite, was sich nicht aus daten/ erzeugen lässt (im Git): konfig.js
            (Einstellungen) und die gespeicherten Ergebnisse von Datenabgleich
            (abgleich/: ALKIS, Schulen) und Analysen (analysen/: Versorgung je Kreis)
docs/       Webseite (von `seite` erzeugt, nicht im Git; auf GitHub baut sie die Action)
results/    Arbeitsordner, nur lokal (nicht im Git): Downloads, Zwischenspeicher,
            Zwischenergebnisse von ALKIS und Schulen
src/        Code (siehe „Code“)
```

```
CSV-Dateien ──bestand──▶ daten/ ──────────────────────┐
                           └──pruefen──▶ daten/erzeugt/regelverstoesse.csv
ALKIS (WFS)     ──alkis─────▶ webseite/abgleich/ ─────┼──seite──▶ docs/ ──▶ GitHub Pages
Schuldatenbank  ──schulen───▶ webseite/abgleich/ ─────┤
BKG (VG250-EW)  ──einwohner─▶ webseite/analysen/ ─────┤
Zensus-Gitter ─einwohner-gitter▶ webseite/analysen/ ──┘
```

Jede Datei im Git hat genau einen Befehl, der sie erzeugt: `alkis`, `schulen`, `einwohner` und
`einwohner-gitter`
halten in `webseite/` fest, was aus ihrer Quelle kam – so baut auch die GitHub Action die Seite,
ohne die Quellen neu abzufragen; `pruefen` und `modell` schreiben `daten/erzeugt/` (beide als
Pre-Commit-Hook, siehe „Code prüfen“). `seite` liest nur und schreibt nur nach `docs/`. Was vom
Bestand abhängt (Abgleich, Befunde und Ausnahmen aus `daten/abgleich/`, Zählungen,
Regelverstöße auf der Seite), rechnet es bei jedem Lauf neu, lokal wie in der Action.

## Installation

Nötig sind:

- **Git**, um das Repository zu klonen
- **[uv](https://docs.astral.sh/uv/)**, verwaltet Python und alle Pakete:
  `curl -LsSf https://astral.sh/uv/install.sh | sh` (Windows: siehe Link)
- **Python 3.12 oder neuer**: Fehlt es, lädt `uv sync` es selbst herunter.

```bash
git clone https://github.com/lsalabarria/sportstaettenatlas.git
cd sportstaettenatlas
uv sync                                   # legt .venv an, mit allen Paketen und dev-Werkzeugen
uv run sportstaettenatlas --help
```

Optional:

- **Node.js**: Die Tests prüfen damit die Skripte der Webseite.
- **Chromium für Playwright**: Damit laufen die Browser-Tests (siehe [Tests](#tests)).

## Befehle

Alle mit `uv run sportstaettenatlas …`; `--help` zeigt die Optionen.

| Befehl | macht |
|---|---|
| `bestand DATEI.csv …` | CSV-Dateien in `daten/` übernehmen, auch Einträge entfernen (`--probe`, `--modus`; Regeln: [CSV einlesen](daten/README.md#csv-einlesen)) |
| `vorschlaege EXPORT.csv` | Vorschläge aus einem LimeSurvey-Export zeigen und mit `--schreiben` in `daten/` übernehmen; zeigt, welche Regelverstöße das neu erzeugt (`--nur ID…` nur bestimmte übernehmen, `--ablehnen ID…` ablehnen, `--alle`, `--ohne-neue-verstoesse`, `--ohne-pruefung`, `--karte` für eine Karte der Änderungen mit Ja/Nein; siehe [Anleitung](#vorschläge-übernehmen-anleitung)) |
| `vorlage` | Vorlagen für eigene CSV-Dateien nach `results/vorlagen/` |
| `organisationen` | Stand des Verzeichnisses; `--gebiete` legt alle Landkreise, Städte, Verbands- und Ortsgemeinden an, `--aus-bestand` fehlende Eigentümer, Betreiber und Nutzer |
| `einordnen` | Sportstätten und Sportkomplexe in den Ordner ihres Kreises, stillgelegte nach `daten/stillgelegt/` (und wieder geöffnete zurück), Organisationen in den Ordner ihrer Art verschieben |
| `sportkomplex ID ID …` | Sportkomplex anlegen (`--name`) oder ergänzen (`--zu KOMPLEX`) und die Sportstätten zuordnen; `--entfernen` nimmt sie heraus (siehe [Sportkomplexe](daten/README.md#sportkomplexe)) |
| `migrieren` | Felder in allen Dateien von `daten/` umbenennen oder entfernen (`--umbenennen ALT=NEU`, `--entfernen FELD`, `--probe`); `--bereinigen` behebt Formfehler (Hausnummer `6.0` oder als Datum wie `Aug 14` → `8-14`, PLZ ohne führende Null, Ort als Dict-Text, Webseite ohne `https://`, Fläche einer Halle, die nur Länge × Breite ist) und bringt Sanierungen und Förderungen auf Euro ohne Feld Währung (D-Mark zum amtlichen Kurs umgerechnet, mit Hinweis), `beschreibung` einer Sanierung heißt `kommentar` |
| `pruefen` | Bestand prüfen, Liste nach `daten/erzeugt/regelverstoesse.csv` (auch als Pre-Commit-Hook) |
| `seite` | Webseite nach `docs/` (`--vorschau`: lokal ansehen); liest nur, schreibt nur dorthin |
| `-v alkis` | ALKIS-Abgleich, speichert das Ergebnis für die Webseite (siehe unten) |
| `schulen` | Schulen der Schuldatenbank lesen, ihre Lage bestimmen und speichern (`--export DATEI`, `--fehlende`, `--neu`; siehe [Schulen](#schulen)) |
| `crawler` | Webseiten für Vereine ohne Webseite suchen (siehe unten) |
| `einwohner` | Einwohner je Kreis (BKG, VG250-EW) für die Versorgung je Kreis laden (siehe [Versorgung je Kreis](#versorgung-je-kreis)) |
| `einwohner-gitter` | Einwohner im 100-m-Gitter (Zensus 2022) für die Erreichbarkeit laden (`--datei` für ein schon geladenes ZIP; siehe [Erreichbarkeit](#erreichbarkeit)) |

Danach: `git add -A daten webseite && git commit -m "…" && git push` – die Webseite baut
die GitHub Action (siehe „Auf GitHub einrichten“).

**Bundesland:** Alle Befehle arbeiten für ein Land, Vorgabe `rp` (`--land rp` vor dem Befehl
oder `SPORTSTAETTENATLAS_LAND=rp`). Was am Land hängt – Name, Landesschlüssel, Postleitzahlen,
Ausschnitt, Ordner unter `daten/` –, steht an einer Stelle in `src/sportstaettenatlas/hilfen.py`
(`LAENDER`); ein weiteres Land kommt dort dazu.

**Webseiten für Vereine suchen:** `uv run sportstaettenatlas crawler` sucht für
Vereine ohne Webseite in OpenStreetMap und Wikidata und rät Domains (`tus-berg.de` …). Jede
Webseite wird am Impressum geprüft (Name, Ort, Vereinsregister → Punkte); gespeichert wird
davon nichts. Ergebnis: `results/vereinswebseiten.csv` zum Prüfen und daraus
`results/vereinswebseiten_sicher.csv` – je Verein genau eine sichere Startseite, die kein
anderer Verein hat – zum direkten Einlesen mit `bestand … --modus ergaenzen` (füllt nur die
leere Webseite). Die übrigen Zeilen von Hand prüfen; `crawler --nur-auswahl` schreibt die
Auswahl neu, ohne neu zu suchen. Probelauf: `--max 20` (zufällige, wiederholbare Stichprobe). Beachtet robots.txt,
fragt je Webseite höchstens einmal pro Sekunde, fragt Verzeichnisse wie fussball.de nicht ab
und lädt keine Seiten sozialer Netzwerke. Kontakt im User-Agent: `SPORTSTAETTENATLAS_KONTAKT`.

## Datenmodell im Code

Das Modell steht an **einer** Stelle: `src/sportstaettenatlas/modell/linkml/sportstaetten.yaml`
([LinkML](https://linkml.io)) – Klassen, Felder, Auswahllisten, Begriffe mit ihren Definitionen,
Pflicht, Wertebereiche und Muster, aufgebaut wie `dsa-definition` auf openCode (ADR-0010). Daraus
entstehen die Pydantic-Klassen (`modell/erzeugt.py`, nicht von Hand ändern):

```bash
uv run python -m sportstaettenatlas.modellbau   # nach jeder Änderung am YAML; der Pre-Commit-Hook macht es auch
```

Was LinkML nicht ausdrücken kann, steht in `modell/regeln.py`: Textlängen, Hinweis-Regeln, „Teil
von“ und Felder, die es nur bei einer Kategorie gibt. Welche Merkmale es bei welchem Anlagentyp gibt,
steht im YAML beim Typ (Annotation `felder`). Darüber liegen die Schichten des Atlas
(ADR-0009): das Profil für Rheinland-Pfalz (`profil.py`), die Darstellung auf der Webseite
(`darstellung.py`) und der Vorschlag (`vorschlag.py`); `klassen.py` setzt sie zusammen. In den
Daten stehen die Titel der Auswahllisten, nicht ihre Schlüssel. Ein Schnappschuss-Test
(`tests/test_schnappschuss.py`) meldet jede Änderung am Schema. Daraus folgt:

- `bestand`, `seite` und `alkis` prüfen `daten/` beim Lesen. Ein Fehler im Aufbau bricht ab,
  ein Wert gegen die Regeln nicht; er steht in `daten/erzeugt/regelverstoesse.csv`.
- `seite` schreibt `docs/daten/schema.json`. Formular, Popup, Liste und Übersicht der Webseite
  nehmen Felder, Beschriftungen, Regeln und Zuordnungen von dort.
- `seite` schreibt auch `docs/daten/datenmodell.json`. Der Reiter **Datenmodell** der Webseite
  zeigt daraus die Begriffe, das Klassendiagramm und alle Attribute.
- `docs/daten/vorschlagsformat.json` beschreibt getrennt davon das Format der Vorschläge aus dem
  Formular (`modell/vorschlag.py`, nicht Teil des LinkML-Modells), Unterreiter „Vorschläge“.

Ein neues Feld ist ein Eintrag unter `attributes` seiner Klasse im YAML; ein Feld der Sportstätte oder
Sportanlage kommt außerdem in einen Abschnitt in `modell/darstellung.py` (`ABSCHNITTE`, ein Test
meldet es sonst). Eingaben wie Ja/Nein, Jahr oder „Anzahl je Wert“ folgen aus dem Typ; nur
Besonderes (Karte, Organisation, URL …) steht in `BESONDERS`. Danach `modellbau` und `seite`. Wie
Definition, Profil, Darstellung und Vorschlag zusammenhängen: ADR-0009. Wird ein Feld
umbenannt oder gestrichen, passt `migrieren` die Dateien an, z. B.
`migrieren --umbenennen baukosten_eur=baukosten` oder `migrieren --entfernen quellen`.

## Prüfungen

`pruefen` schreibt alle Auffälligkeiten nach `daten/erzeugt/regelverstoesse.csv` (Datei,
Name, Prüfung, Meldung, sortiert; Name einer Sportanlage: Typ, Bezeichnung und ihre Sportstätte;
ohne Auffälligkeiten nur die Kopfzeile); es bricht nicht ab. Das übernimmt der Pre-Commit-Hook
`regelverstoesse` bei jedem Commit, die GitHub Action prüft, dass die Datei zum Bestand passt.
`seite` zeigt sie auch auf der Webseite (Datenabgleich → Regelverstöße), je Zeile mit einem
Link, der das Objekt im Formular öffnet – nur, was auch auf der Seite ist (nichts unter
`daten/outside/` oder im Ordner `ohne-kreis`); die Beschreibungen der Prüfungen unten stehen genauso
in `PRUEFUNGEN` (`bestand/pruefung.py`, ein Test vergleicht beide). Die Datei gehört ins Git: Wer nichts
installiert hat, sieht sie auf GitHub als durchsuchbare Tabelle, und weil der Hook sie mit jeder
Änderung am Bestand erneuert, zeigt jeder Commit, welche Meldungen weg und welche neu sind. Die Spalte `pruefung` nennt eine der Prüfungen unten
oder „Datenmodell“. Zu den Regeln des Datenmodells (Pflichtfelder, Formate,
Auswahllisten, mindestens 4 Nachkommastellen bei Koordinaten, `braucht`, `teil_von`) kommen
die Prüfungen unten. Die mit *(Modell)* stehen als Hinweis-Regeln im Datenmodell
(`hinweise=[…]` am Feld oder an der Klasse, Regelarten in
`src/sportstaettenatlas/modell/hinweise.py`, Grenzwerte in `PRUEFUNG`) und landen so in
`schema.json`: Das Formular rechnet sie vor der Übergabe eines Vorschlags mit derselben Rechnung
(`src/sportstaettenatlas/webseite/app/daten/hinweise.js`) und zeigt, was ein Vorschlag neu
auslöst. Die übrigen brauchen Verwaltungsgebiete, den ganzen Bestand oder die Dateien und
stehen in `src/sportstaettenatlas/bestand/pruefung.py`:

- **Organisation:** Betreiber, Eigentümer und Nutzer stehen im Verzeichnis der Organisationen. *(Modell)*
- **Art der Organisation:** `betreiber_typ`/`eigentuemer_typ` widerspricht nicht der Art im Verzeichnis. *(Modell)*
- **Eigentum der Kommune:** Eine Kommune als Eigentümer – die Sportstätte liegt in ihrem Gebiet (höchstens 250 m davor).
- **Ort:** Die Koordinate liegt in der Gemeinde aus `adresse.ort` oder höchstens 250 m davor (VG250 ist vereinfacht).
- **Lage im Land:** Die Koordinate liegt in einer Gemeinde des Landes.
- **Kreis-Ordner:** Sportstätte und Sportkomplex liegen im Ordner ihres Kreises (`einordnen` verschiebt).
- **Stillgelegt im Bestand:** Eine Sportstätte mit Betriebsstatus „stillgelegt/geschlossen“ liegt unter `daten/stillgelegt/` (`einordnen` verschiebt).
- **Gleiche Koordinate:** Höchstens zwei Sportstätten auf genau derselben Koordinate (sonst wohl ein Ersatzwert; im selben Sportkomplex wohl dessen Lage).
- **Doppelung:** Keine zwei Sportstätten mit ähnlichem Namen näher als 60 m (Regel wie im Formular); im selben Sportkomplex nur bei gleichem Namen.
- **PLZ:** Die Postleitzahl beginnt wie eine im Land (Sportstätten und Sportkomplexe). *(Modell)*
- **Straße und Hausnummer:** Keine Hausnummer in der Straße, keine Hausnummer ohne Straße. *(Modell)*
- **Sanierung:** Die letzte Sanierung liegt nicht vor dem Baujahr. *(Modell)*
- **Stilllegung:** Das Jahr der Stilllegung liegt nicht vor dem Baujahr. *(Modell)*
- **Baujahr:** Keine Sportanlage ist älter als ihre Sportstätte (gleiches Jahr ist in Ordnung, fehlende Jahre zählen nicht). *(Modell)*
- **Anlagentyp:** Kein Feld ist befüllt, das nicht zum Typ der Sportanlage passt (Annotation `felder` am Typ). *(Modell)*
- **Kategorie:** Kein Feld ist befüllt, das nicht zur Sportstättenkategorie passt (`KATEGORIE_MERKMALE`). *(Modell)*
- **Wettkampfanlage:** Eine Wettkampfanlage Typ A/B/C (am Sportplatz) hat eine Rundlaufbahn als Anlage. *(Modell)*
- **Typische Anlage:** Jede Sportstätte hat mindestens eine Sportanlage, und mindestens eine hat einen Typ, der für ihre Kategorie typisch ist (Reiter „Datenmodell“, Begriffe). Typen ohne Zuordnung zählen nicht als Verstoß. *(Modell)*
- **Sportarten:** Die Sportarten einer Anlage stehen auch bei ihrer Sportstätte. *(Modell)*
- **Schreibweise der Sportarten:** Keine Varianten wie „Fussball“ neben „Fußball“.
- **Name nur Sportart:** Eine Sportstätte heißt nicht nur wie eine Sportart (z. B. „Segeln“).
- **Licht:** Kein Lux-Wert oder Leuchtmittel, wenn Flutlicht „nein“ ist. *(Modell)*
- **Fläche:** Weicht höchstens 25 % von Länge × Breite ab. *(Modell)*
- **Betriebsstatus:** Keine Öffnungsstunden, wenn die Anlage stillgelegt ist; ein Jahr der Stilllegung nur, wenn die Sportstätte stillgelegt ist. *(Modell)*
- **Organisation ohne Art:** Jede Organisation im Verzeichnis hat eine Art. *(Modell)*
- **Fast gleiche Organisationen:** Keine zwei Einträge mit fast gleichem Namen (ohne Rechtsform wie „e.V.“); zwei Vereine mit LSB-Nummer gelten als verschieden.
- **Sportkomplex:** Der Sportkomplex in `sportkomplex` gibt es.
- **Kleiner Sportkomplex:** Zu jedem Sportkomplex gehören mindestens zwei Sportstätten. *(Modell)*
- **Ausdehnung des Sportkomplexes:** Seine Sportstätten liegen höchstens 1 km auseinander. *(Modell)*
- **Stützpunkt abgelaufen:** `gueltig_bis` eines Stützpunkts liegt nicht in der Vergangenheit. *(Modell)*
- **Stützpunkt-Verweis:** Die Sportstätten und Sportkomplexe eines Stützpunkts gibt es.
- **Verweis auf stillgelegte Sportstätte:** Kein Stützpunkt nennt eine stillgelegte Sportstätte, und keine gehört noch zu einem Sportkomplex.
- **Stützpunkt doppelt:** Eine Sportstätte steht nicht zusätzlich einzeln drin, wenn ihr Sportkomplex schon dazugehört. *(Modell)*
- **Träger des Stützpunkts:** Der Träger steht im Verzeichnis der Organisationen. *(Modell)*

Sportstätten und Sportkomplexe unter `daten/outside/<Land>/` liegen außerhalb des Landes.
Für sie entfallen Ort, Lage im Land, PLZ, Kreis-Ordner und Eigentum der
Kommune; `einordnen` lässt sie liegen, und `seite` zeigt sie nicht an.
Liegt die Lage einer Sportstätte unter `daten/RP/` in keiner Gemeinde des Landes (Ordner
`ohne-kreis`), zeigt `seite` sie ebenfalls nicht an und meldet sie als Regelverstoß: entweder
ist die Koordinate falsch, oder die Sportstätte gehört nach `daten/outside/<Land>/`.

## Webseite

`seite` liest `daten/` und `webseite/` und schreibt die Webseite nach `docs/`. GitHub Pages
liefert den Ordner aus, ohne Server und Datenbank. Lokal ansehen: `seite --vorschau`.

### Reiter

| Reiter | Inhalt |
|---|---|
| **Karte** | ein Punkt je Sportstätte, herausgezoomt zusammengefasst je Kreis (bis Zoomstufe 11) und je Gemeinde (bis 13; jedes Gebiet mit Sportstätten, auch mit nur einer, dazu dünn die Kreisgrenzen), mit dem Umriss beim Darüberfahren; außerhalb von Rheinland-Pfalz grau; Filter nach Sportanlagen (nach Gruppen), Kategorie, Art des Betreibers, Sportarten, Sportkomplex und Stützpunkt (je Ebene oder einzeln); das Fenster einer Sportstätte listet ihre Anlagen und Stützpunkte; ist das Fenster einer Sportstätte offen, steht ihre ID in der Adresse (`#id=…`): Der Link öffnet die Karte herangezoomt mit diesem Fenster; nah herangezoomt (ab Stufe 14) tragen die Punkte ein Symbol ihrer Kategorie (dieselben Symbole in Filter, Liste und Änderungsliste, `src/sportstaettenatlas/webseite/app/karte/symbole.js`) |
| **Datenmodell** | was die Daten bedeuten: Begriffe (Kategorien, Anlagentypen) mit Definition und Suche, Klassendiagramm mit den Merkmalen je Anlagentyp, Attribute mit Typ und Regeln, Auswahllisten; daneben das Format der Vorschläge aus dem Formular |
| **Liste** | alle Sportstätten, Sportanlagen, Sportkomplexe, Stützpunkte bzw. Organisationen (als Eigentümer, Betreiber oder Nutzer), filterbar nach Sportart, Kategorie, Typ, Sportkomplex, Stützpunkt und Text, sortierbar (auch nach Befüllung); bei Sportstätten der Tag der letzten Änderung im Git mit Link auf ihren Ordner bei GitHub (dort die Historie; `webseite/versionen.py`, nicht Teil des Datenmodells); ein Klick zeigt alle Angaben, „Karte“ springt zum Punkt |
| **Übersicht** | Zahlen (auch Olympia-, Bundes- und Landesstützpunkte), filterbar nach Sportart; Diagramme zum Bestand, nur gezählt (Baujahr und letzte Sanierung nach Jahrzehnt, Hallen nach Typ, Spielfelder nach Belag und Flutlicht, Bäder mit Becken und Wasserfläche, Art von Betreiber und Eigentümer je Kategorie, häufigste Organisationen und Sportarten, Sportkomplexe, Stützpunkte nach Sportart), je mit Basis „n von N mit Angabe“; Befüllung der Angaben von Sportstätten, Sportanlagen, Sportkomplexen und Organisationen nach Abschnitten (Felder nur unter den Einträgen, für die sie gedacht sind), Kategorien und Typen, je Kreis |
| **Datenabgleich** | zuerst die Regelverstöße des Bestands (siehe [Prüfungen](#prüfungen)) als Liste mit Link je Zeile ins Formular, ohne Verstöße die Liste der geprüften Regeln; dahinter externe Quellen im Vergleich mit dem Bestand: Schulen (Sportstätte im Umkreis?) und ALKIS, je als Karte oder Liste (Gruppen: bestätigt, bestätigt – aber nicht aktuell, Lage prüfen, nicht in ALKIS, nur in ALKIS, Fehler in ALKIS, unklar; auf der ALKIS-Karte filtert „Befund“ nach ohne Befund, unklar und Fehler in ALKIS); lädt erst beim Öffnen (alte Links `#ansicht=analysen&analyse=alkis` führen hierher) |
| **Analysen** | Auswertungen des Bestands: Versorgung je Kreis (Sportstätten und Sportanlagen je 10.000 Einwohner) als Karte und Tabelle; erscheint erst, wenn es eine gibt |
| **Vorschlag** | Formular für neue Sportstätten, Änderungen (auch Löschen einer Sportstätte mit Grund), Organisationen, Sportkomplexe und Stützpunkte; Prüfschritt, dann weiter zu LimeSurvey |

Oben lässt sich ein Kreis, eine Verbandsgemeinde oder Gemeinde wählen. Reiter, Gebiet und
Auswahl stehen in der Adresse (`…/#ansicht=liste&teil=anlagen&sportart=Fußball&gebiet=07137`).
Rechts neben der Karte steht die Leiste: oben die Suche, darunter der Filter. Beim Tippen schlägt
die Suche Sportstätten, Anlagentypen und Gebiete zum Anspringen vor; Enter zeigt auf der Karte nur
die passenden Sportstätten (alle Wörter müssen passen), passt keine, sucht sie Orte über
OpenStreetMap. Die Filter stehen unter „Erweiterte Suche anzeigen“ (offen oder zu merkt sich der
Browser) und lassen sich mit Enter bedienen. Ist ein Filter oder eine Suche gesetzt, listet die
Leiste darunter die passenden Sportstätten nach Namen, mit „Mehr Details anzeigen“ auch
Kategorie, Ort, Zahl der Sportanlagen und ID; ein Klick öffnet die Sportstätte auf der Karte,
mit der Maus darüber zeigt ein Ring, wo sie liegt. Enter zoomt auf die Treffer; die Suche der
Karte bleibt beim Wechsel des Reiters stehen. Ein Knopf oben rechts in der Karte blendet die
Leiste aus und ein (der Browser merkt es sich).

### Vorschläge

Das Formular kennt fünf Arten: **neue Sportstätte** mit ihren Sportanlagen, **Sportstätte
ändern** (Angaben, Sportkomplex und Sportanlagen: hinzufügen, ändern, entfernen),
**Organisation** eintragen, ändern oder löschen, **Sportkomplex** anlegen, ändern (Name,
Adresse, welche Sportstätten dazugehören) oder auflösen und **Stützpunkt** eintragen (Art,
Sportarten, Träger, Gültigkeit, Sportstätten oder Sportkomplexe), ändern oder löschen.
Dazu kommt aus dem Datenabgleich der **Befund zu einer Datenquelle** („Als Fehler in ALKIS
melden“: keine Sportstätte, gibt es nicht mehr, gehört zu einer Sportstätte des Atlas; bei
Schulen „Ausnahme melden“); er landet in `daten/abgleich/<quelle>.csv` (siehe [daten/README.md](daten/README.md#befunde-zu-datenquellen)).

Neues lässt sich im selben Vorschlag mit anlegen:

- **Organisationen:** Steht ein Eigentümer, Betreiber, Nutzer, Träger oder eine übergeordnete
  Organisation noch nicht im Verzeichnis, bietet das Formular an, sie mit Art und Webseite
  einzutragen (`neue_organisationen`).
- **Sportstätten** beim Sportkomplex und beim Stützpunkt: „+ neue Sportstätte“ öffnet das
  Formular der Sportstätte, „Sportstätte übernehmen“ führt zurück (`neue_sportstaetten`). Oben
  zeigt ein Pfad, wo man ist (Sportkomplex › neue Sportstätte); zurück, zu einer anderen neuen
  oder zu einer weiteren wechseln geht jederzeit, die Eingaben bleiben als Entwurf (unvollständige
  sind mit ⚠ markiert und halten das Übergeben auf, bis sie ergänzt sind).
- **Sportkomplex** bei einer Sportstätte: „+ neuer Sportkomplex …“ mit Name, Adresse und den
  weiteren Sportstätten (`neuer_sportkomplex`).

Das Formular prüft die Regeln des Modells und meldet mögliche Doppelungen (höchstens 60 m
entfernt, gleiche Kategorie in 250 m, sehr ähnlicher Name oder gleiche Adresse; bei
Organisationen: Name schon im Verzeichnis oder sehr ähnlich). Eine mögliche Doppelung muss
man bestätigen, bevor der Vorschlag weitergeht.

**Was sich ändert, sieht man laufend:** Rechts steht die Änderungsliste wie bei Git (`+` neu,
`~` geändert, `−` entfernt), gegliedert nach Sportkomplex bzw. Stützpunkt, Sportstätte und
Sportanlage, dazu neue Organisationen; ein Klick springt zum Feld, zur Sportanlage oder zur
neuen Sportstätte. Im Formular selbst sind geänderte Felder markiert, mit dem bisherigen Wert und
„zurücksetzen“; Sportanlagen grün (neu), gelb (geändert) oder rot durchgestrichen (wird entfernt).

**Prüfschritt:** „Vorschlag prüfen“ zeigt den Vorschlag in Sätzen, als Tabelle bisher/neu und
als Änderungsliste. „Zurück und bearbeiten“ führt ins Formular, „An LimeSurvey übergeben“ öffnet
die Umfrage aus `konfig.js`. Oben steht, ob der Vorschlag neue Auffälligkeiten auslöst: Das
Formular rechnet die Hinweis-Regeln des Datenmodells (siehe „Prüfungen“, *(Modell)*) für den
Stand vorher und nachher und zeigt nur, was dazukommt – an der Sportstätte, ihren Anlagen,
betroffenen Sportkomplexen, Organisationen und Stützpunkten (z. B. Sportstätten, die eine
gelöschte Organisation noch nennen). Dann lässt er sich nur mit einer Begründung übergeben;
sie kommt nach der Anmerkung in den Kommentar der Umfrage („Begründung zu neuen
Auffälligkeiten (PLZ, …): …“). Prüfungen mit Verwaltungsgebieten oder über den ganzen Bestand
zeigt erst `vorschlaege` beim Übernehmen.

**Nichts geht still verloren:** Wer mit Eingaben zu etwas anderem wechselt (andere Art,
Sportstätte, Sportkomplex, Stützpunkt oder Organisation, „Formular leeren“, ein Link aus Karte
oder Liste), wird vorher gefragt („Hier bleiben“ oder „Verwerfen und wechseln“). Nach dem
Übergeben fragt das Formular nicht mehr. Sie hat zwei Fragen: `data`
(versteckt) bekommt den ganzen Vorschlag als JSON nach dem Modell `Vorschlag` (Felder im
Reiter „Datenmodell“ der Webseite unter „Attribute“), `kommentar` die Anmerkung. Ändert sich das
Datenmodell, bleibt die Umfrage, wie sie ist. Die Umfrage zum Importieren:
`sportstaette_vorschlagen.lss` (nicht im Repository, enthält die Adresse der Verwaltung).

**Übernehmen** (Schritt für Schritt: [Anleitung](#vorschläge-übernehmen-anleitung)): In
LimeSurvey die Antworten als CSV exportieren, dann
`uv run sportstaettenatlas vorschlaege EXPORT.csv` – ein Probelauf, der nur zeigt, was sich
ändern würde – und mit `--schreiben` wirklich übernehmen. Eine Änderung überschreibt den Wert in `daten/`; bei vorhandenen Sportanlagen nur
die Felder, die im Formular geändert wurden. Setzen zwei Vorschläge im selben Export dasselbe
Feld verschieden, gibt es eine Warnung, und die Karte (`--karte`) markiert beide. Bei Text steht
dann „a|b“ im Feld (von Hand auflösen; `seite` meldet es als Regelverstoß, bis es aufgelöst
ist), bei Zahlen, Listen und Objekten bleibt der Wert des ersten Vorschlags – besser vorher
einen der beiden ablehnen. Übernommene Antwort-IDs stehen in
`daten/vorschlaege_uebernommen.txt` und werden beim nächsten Export übersprungen. Kommentare
zeigt der Befehl nur an, gespeichert werden sie nicht. Liegt eine geänderte Lage danach in
einem anderen Kreis, verschiebt `einordnen` die Sportstätte.

**Neue Regelverstöße vorher sehen:** Das Formular prüft die Regeln des Modells und zeigt neue
Hinweise, aber nicht die Prüfungen über den ganzen Bestand (z. B. Ort, Kreis-Ordner, Doppelungen
zwischen Vorschlägen eines Exports). Darum übernimmt `vorschlaege` die Antworten
zuerst in eine Kopie von `daten/`, prüft vorher und nachher wie `pruefen` und zeigt den
Unterschied: je Antwort die neuen und geänderten Meldungen an dem, was sie geändert hat, dann
Folgen an anderer Stelle (mit „vermutlich durch Antwort …“, wenn die Meldung ein geändertes
Objekt nennt, etwa eine gelöschte Organisation), dann die Zahl der behobenen
([src/sportstaettenatlas/pflege/regelfolgen.py](src/sportstaettenatlas/pflege/regelfolgen.py)).
`--ohne-neue-verstoesse` übernimmt Antworten mit eigenen neuen Meldungen nicht (sie bleiben für
später); `--ohne-pruefung` lässt den Vergleich weg. Ohne Verwaltungsgebiete entfallen Ort, Lage
im Land, Eigentum und Kreis-Ordner. Ein vorgeschlagener Sportkomplex
wird angelegt und bei seinen Sportstätten eingetragen; Sportstätten, die ein Vorschlag aus
einem Komplex nimmt, verlieren ihn, ein aufgelöster Komplex verschwindet ganz. Ein Stützpunkt
wird angelegt, geändert (die geänderten Felder) oder gelöscht. Eine Sportstätte, die ein
Vorschlag löscht (Grund: Doppelung oder nie vorhanden), verschwindet
mit ihren Sportanlagen und steht mit Datum und Grund in `daten/entfernt.csv` (wie bei
`entfernen`); Stützpunkte nennen sie nicht mehr, bei einer Doppelung stattdessen die Sportstätte,
die bleibt. Mit dem Grund „abgerissen oder aufgegeben“ (und dem Jahr, wenn angegeben) – und
ebenso, wenn ihr Betriebsstatus
„stillgelegt/geschlossen“ wird – kommt sie stattdessen mit ihren Sportanlagen nach
`daten/stillgelegt/` ([Stillgelegte Sportstätten](daten/README.md#stillgelegte-sportstätten));
Verweise von Stützpunkten und ihrem Sportkomplex bleiben und erscheinen als Regelverstoß. Ändert ein anderer Vorschlag desselben Exports sie, bleibt sie (Warnung). Was ein Vorschlag mit anlegt,
kommt zuerst: neue Organisationen (steht der Name schon im Verzeichnis, nur eine Warnung) und
neue Sportstätten (die Listen des Sportkomplexes bzw. Stützpunkts bekommen ihre IDs).

„Bug melden“ oben öffnet ein öffentliches Ticket auf GitHub (Vorlage
`.github/ISSUE_TEMPLATE/fehler.yml`).

### Einstellungen (konfig.js)

`webseite/konfig.js` wird beim ersten `seite` angelegt und danach nie überschrieben; am
einfachsten auf GitHub bearbeiten. `seite` kopiert sie nach `docs/`, die Seite lädt sie
immer frisch.

- `vorschlag_url`: Umfrage für Vorschläge; `vorschlag_felder` nur, wenn die Fragen dort nicht
  `data` und `kommentar` heißen
- `fehler_url`: Link für „Bug melden“; leer = kein Link
- `impressum_url`, `datenschutz_url`: Pflicht für eine öffentliche Seite, hier Links auf die
  Seiten der Hochschule Koblenz (unten rechts; leer = kein Link).
- `lizenz`, `lizenz_url`, `namensnennung`: Lizenz der Daten
- `ortssuche`: `false` schaltet die Suche über OpenStreetMap ab

### Auf GitHub einrichten

Repository → *Settings* → *Pages*: Source „GitHub Actions“. Die Action
`.github/workflows/seite.yml` läuft bei jedem Push und Pull Request:

1. **Tests**: `pytest` mit den Browser-Tests
2. **Webseite**: `pruefen` muss dieselbe `daten/erzeugt/regelverstoesse.csv` ergeben wie im
   Git (sonst: lokal `uv run sportstaettenatlas pruefen` und die Datei committen; sie liegt
   auch unter *Actions* → Lauf → *Artifacts*); dann baut `seite` `docs/` aus `daten/` und
   `webseite/`
3. **Veröffentlichen**: nur für `main`, wenn 1. und 2. durchlaufen

Einige Minuten nach dem Push ist die Seite unter
`https://<benutzer>.github.io/<repository>/` aktuell. Schlägt ein Schritt fehl, bleibt die
alte Seite stehen. Von Hand starten: *Actions* → *Tests und Webseite* → *Run workflow*.

## Vorschläge übernehmen (Anleitung)

So kommen die Vorschläge aus der Umfrage in den Bestand – etwa einmal im Monat oder wenn sich
einige gesammelt haben. Wie die Übernahme im Einzelnen arbeitet: [Vorschläge](#vorschläge).

**Einmal vorher:** Zugang zur Umfrage in LimeSurvey; das Repository mit
[Installation](#installation) eingerichtet (mit `uv run pre-commit install`). Die
Verwaltungsgebiete lädt der erste Lauf einmal herunter (braucht Netz).

1. **Auf den neuesten Stand bringen:**
   ```bash
   git pull
   uv sync
   ```
2. **Antworten exportieren:** In LimeSurvey die Antworten der Umfrage als CSV exportieren (nur
   vollständige Antworten; Fragetexte oder Fragecodes, Zeichensatz und Trennzeichen sind egal).
   Die Datei nach `results/` legen, z. B. `results/vorschlaege/2026-12.csv` – nicht ins Git,
   die Kommentare können persönliche Angaben enthalten. Es darf immer der ganze Export sein:
   Schon übernommene Antworten stehen in `daten/vorschlaege_uebernommen.txt`, abgelehnte in
   der Datei `vorschlaege_abgelehnt.txt` daneben; beide werden übersprungen (beide ins Git, damit
   nichts wieder auftaucht). Wer mit `--schreiben` etwas übernimmt oder ablehnt, setzt
   `daten/datenstand.txt` auf heute – das steht oben rechts auf der Webseite als „Letztes
   Datenupdate“ (von Hand änderbar: ein Datum `JJJJ-MM-TT`).
3. **Probelauf:**
   ```bash
   uv run sportstaettenatlas vorschlaege results/vorschlaege/2026-12.csv
   ```
   Er prüft dafür den ganzen Bestand vor und nach der Übernahme, das dauert; der Stand und zwei
   Balken (Prüfen vorher/nachher) laufen auf stderr mit. Er schreibt nichts (erste und letzte
   Zeile sagen das) und zeigt:
   - wie viele Antworten welcher Art übernommen würden, neue Sportstätten, Befunde;
   - **„würde gelöscht“**: Sportstätten, die ein Vorschlag löschen will – jede ansehen;
   - Kommentare der Einsendenden (werden nicht gespeichert, nur hier gezeigt);
   - `WARNUNG`: etwa „widersprüchlich“ (zwei Antworten setzen dasselbe Feld verschieden),
     „passt nicht zum Modell“ (wird nicht übernommen), „fehlt“ / „gibt es nicht“;
   - **Regelverstöße durch die Übernahme**: je Antwort, was sie neu auslöst (`NEU`), dazu Folgen
     an anderer Stelle und wie viele Meldungen behoben sind.
   - Mit `--karte` schreibt der Lauf zusätzlich `results/vorschlaege_karte.html` und öffnet sie
     im Browser (`--nicht-oeffnen` lässt das): eine Karte mit den Punkten, die übernommen würden
     (neu, geändert, gelöscht, Befund), farbig nach Art, daneben eine Liste mit Antwort-Nummer,
     Objekt-ID und – bei „geändert“ – den geänderten Feldern und Links zur Sportstätte – „Auf der Karte“ (herangezoomt, ihr Fenster offen) und „Alle Angaben“
     (Basis-URL mit `--seite-url`, Standard die GitHub-Pages-Seite). Je Vorschlag „Annehmen“ oder
     „Ablehnen“ wählen; unten baut die Seite daraus den Befehl (`--nur` für die Angenommenen,
     `--ablehnen` für die Abgelehnten). Gezeigt wird nur, was auch übernommen würde: schon
     übernommene, abgelehnte und mit `--ohne-neue-verstoesse` zurückgehaltene Antworten fehlen.
     Änderungen ohne Ort (Organisation, Sportkomplex, Stützpunkt) stehen unter der Karte.
     Widersprechen sich zwei Vorschläge (dasselbe Feld, anderer Wert), steht bei beiden
     „Widerspricht Antwort …“ – nur einen annehmen.
4. **Entscheiden:**
   - Ist ein Vorschlag offensichtlich falsch oder Unsinn, ihn ablehnen: `--ablehnen ID …` (oder
     über die Ja/Nein-Karte). Er landet in `vorschlaege_abgelehnt.txt` (in `daten/`) und taucht
     nicht wieder auf. Nur einzelne übernehmen: `--nur ID …`.
   - Neue Regelverstöße sind oft echte Fehler im Vorschlag (PLZ, Ort). Mit
     `--ohne-neue-verstoesse` bleiben diese Antworten zurück und kommen bei einem späteren Lauf
     wieder, nachdem sie korrigiert sind; ohne die Option kommen sie mit.
   - Den Probelauf beliebig oft wiederholen, er ändert nichts.
5. **Übernehmen:** derselbe Befehl mit `--schreiben` (die letzte Zeile des Probelaufs nennt ihn
   genau so):
   ```bash
   uv run sportstaettenatlas vorschlaege results/vorschlaege/2026-12.csv --schreiben
   ```
6. **Nacharbeiten:**
   - Steht in einem Feld „a|b“ (widersprüchlicher Text), die Datei in `daten/` öffnen und einen
     Wert wählen. Bei widersprüchlichen Zahlen oder Listen steht der erste Wert dort – prüfen,
     ob er stimmt.
   - Liegt eine geänderte Lage jetzt in einem anderen Kreis: `uv run sportstaettenatlas einordnen`.
   - Ansehen, was sich geändert hat: `git status`, `git diff` (gelöschte Sportstätten stehen auch
     in `daten/entfernt.csv`). Lokal ansehen: `uv run sportstaettenatlas seite --vorschau`.
7. **Committen und hochladen:**
   ```bash
   git add daten/
   git commit -m "Vorschläge bis Antwort 123 übernommen"
   git push
   ```
   Der Pre-Commit-Hook erneuert `daten/erzeugt/regelverstoesse.csv`; bricht der Commit deshalb
   ab, die Datei mit `git add daten/erzeugt/regelverstoesse.csv` dazunehmen und noch einmal
   committen. Nach dem Push baut die GitHub Action die Seite (einige Minuten).

**Etwas ging schief:** Vor dem Commit setzt `git restore daten/` alles zurück; neu angelegte
Dateien entfernt `git clean -fd daten/` (vorher mit `git clean -nd daten/` ansehen, was weg
käme) – auch die Liste der übernommenen Antworten, der nächste Lauf
übernimmt sie also wieder. Nach dem Commit nimmt `git revert <commit>` ihn zurück. Bricht der
Befehl mit „Vorschlag ist kein JSON“ ab, ist der Export beschädigt (neu exportieren); fehlen die
Verwaltungsgebiete (kein Netz), läuft er weiter, vergleicht aber Ort, Lage im Land, Eigentum und
Kreis-Ordner nicht.

## Kontaktdaten

E-Mail-Adressen und Telefonnummern werden weder gespeichert noch veröffentlicht – im Bestand,
im Verzeichnis der Organisationen, in Vorschlägen und im ALKIS-Abgleich. Felder und Spalten,
die so heißen, werden nie gelesen, und jeder Wert mit einer E-Mail-Adresse entfällt (Muster
`EMAIL_MUSTER` und `KONTAKT_NAME` in `modell/profil.py`). Exporte und andere CSV-Dateien mit solchen
Angaben gehören nicht ins Repository.

## ALKIS-Abgleich

```bash
uv run sportstaettenatlas -v alkis   # ALKIS laden, Sportstätten bauen, mit daten/ abgleichen
uv run sportstaettenatlas seite      # Ergebnis auf die Webseite bringen
```

Der Abgleich leitet aus dem Liegenschaftskataster (ALKIS, WFS des LVermGeo RLP,
dl-de/by-2-0) eigene Sportstätten und Sportanlagen ab und vergleicht sie mit `daten/`. Er
schreibt nur nach `results/`, nie nach `daten/`; was er findet, kommt über einen Vorschlag
in den Bestand.

1. **Laden:** Sport-, Freizeit- und Erholungsflächen sowie Gebäude und Bauwerke mit
   Sportfunktion, kachelweise für ganz Rheinland-Pfalz. Der erste Lauf dauert lange; danach
   kommen die Daten aus `results/raw/` (`--neu` lädt neu). Zum Ausprobieren:
   `--gebiet koblenz-innenstadt`.
2. **Bauen:** Eine Sportfläche wird zur Sportstätte, die Gebäude und Plätze darauf zu ihren
   Sportanlagen. Welche ALKIS-Werte als was gelten, steht in
   `src/sportstaettenatlas/abgleich/alkis/regeln.toml`, welche Typgruppe zu welcher Kategorie
   des Atlas passt in `kategorien.py`.
3. **Abgleichen:** Jede Sportstätte aus `daten/` wird der ALKIS-Fläche zugeordnet, in der sie
   liegt oder die ihr am nächsten ist (bis 100 m); die unter `daten/outside/` nicht, ALKIS
   deckt nur Rheinland-Pfalz ab. Ergebnis je Sportstätte: „in ALKIS“, „in
   der Nähe“ (100–200 m, Lage prüfen) oder „nicht in ALKIS“. ALKIS-Flächen ohne Gegenstück
   im Bestand sind Kandidaten für neue Sportstätten.

Nicht jede Sport-, Freizeit- und Erholungsfläche wird zur Sportstätte: Bezeichnungen ohne
Regel („Grünanlage“, „Campingplatz“ …) bleiben außen vor. Eine „Freizeitanlage“ zählt nur,
wenn eine Sportstätte des Bestands darin liegt (`nur_mit_bestand` in `regeln.toml`).

Für Sportstätten des Bestands ohne ALKIS-Sportstätte fragt der Abgleich ALKIS an genau
dieser Stelle ab: Nutzung der Fläche und Gebäude im Umkreis von 25 m (Spalten
`alkis_nutzung_vor_ort` und `alkis_gebaeude_vor_ort`, auf der Karte „ALKIS-Nutzung hier“
und „ALKIS-Gebäude hier“). Daran sieht man, ob eine Regel fehlt oder die Lage falsch ist.
Die Antworten liegen in `results/cache/alkis_vor_ort.json`; ein neuer Lauf fragt nur neue
Orte ab.

Das Ergebnis steht in `results/out/` (`sportstaetten.gpkg` zum Öffnen in QGIS,
`abgleich_altbestand.csv` mit einer Zeile je Sportstätte des Bestands). Die Dateien für die
Webseite daraus legt `alkis` in `webseite/abgleich/alkis/` ab (ohne Kontaktdaten); erst
mit diesem Ordner im Git zeigt auch die Seite auf GitHub den neuen Stand. Nur nach einem
Lauf für ganz Rheinland-Pfalz einchecken, nicht nach `--gebiet koblenz-innenstadt`. Auf der Webseite
zeigt der Reiter „Datenabgleich“ ALKIS-Flächen und -Anlagen, die Sportstätten des Bestands ohne
passende Fläche und je Gebiet, wie viele im Kataster stehen. Von dort führt „Als neue
Sportstätte vorschlagen“ ins Formular. „Als Liste zeigen“ listet dieselben Einträge des gewählten
Gebiets nach Gruppen – bestätigt (ALKIS-Sportstätte mit Eintrag im Atlas), bestätigt – aber
nicht aktuell (der Eintrag im Atlas ist stillgelegt, ALKIS führt die Fläche noch; der Abgleich
nimmt `daten/stillgelegt/` dafür mit), Lage prüfen (nächste
ALKIS-Sportstätte 100–200 m entfernt), nicht in ALKIS, nur in ALKIS, Fehler in ALKIS, unklar – mit Suche,
Sortierung, CSV-Download, „Karte“ und den Vorschlägen.

**Befunde:** „Befund zu ALKIS melden“ (keine Sportstätte, gibt es nicht mehr, gehört zu einer
Sportstätte des Atlas, unklar) schickt einen Vorschlag; übernommen steht er in
`daten/abgleich/alkis.csv`. `seite` wendet die Befunde bei jedem Lauf an, auch in der GitHub
Action (`abgleich/alkis/befunde.py`); in `webseite/abgleich/alkis/` steht das Ergebnis ohne
Befunde. Jeder
gilt für die ALKIS-Sportstätte, die höchstens 100 m von seinem Punkt am nächsten liegt; liegt
keine so nah, warnt das Log. Beim Speichern vergleicht `alkis` mit dem letzten Ergebnis in
`webseite/abgleich/alkis/`: neue ALKIS-Flächen stehen im Log und in
`results/out/alkis_neu.csv` (mit Warnung, wenn eine nah an einem Befund liegt; ohne neue
Flächen gibt es die Datei nicht), verschwundene werden gezählt.

ALKIS kennt Lage, Umriss und einen groben Typ, aber keine Betreiber, Beläge oder Sportarten.
Ein Bad besteht dort oft aus mehreren Gebäudeteilen, und auch private Becken heißen
„Hallenbad“.

## Versorgung je Kreis

```bash
uv run sportstaettenatlas einwohner   # Einwohner je Kreis vom BKG laden (einmal im Jahr)
uv run sportstaettenatlas seite       # zählen, auf die Webseite
```

Sportstätten und Sportanlagen des Bestands je 10.000 Einwohner und Kreis, auch je Gruppe der
Sportanlagen (Spielfelder, Hallen und Räume, Bäder …) – nur Ist-Werte, keine Richtwerte, und
so vollständig wie der Bestand. Die Einwohner kommen aus den Verwaltungsgebieten mit
Einwohnerzahlen (VG250-EW, Stand 31.12.) des BKG über den offenen WFS `wfs_vg250-ew`
(dl-de/by-2-0, Einwohnerzahlen © Statistische Ämter des Bundes und der Länder); `einwohner`
legt sie unter `webseite/analysen/versorgung/` ab (ins Git), `seite` zählt bei jedem Lauf neu. Im Reiter „Analysen“: die Kreise in fünf Stufen einer Farbe (je etwa gleich viele
Kreise), Kennzahl wählbar, Tooltip mit Anzahl und Landeswert; als Tabelle sortierbar mit
Landeszeile und CSV.

## Erreichbarkeit

```bash
uv run sportstaettenatlas einwohner-gitter   # Einwohner im 100-m-Gitter laden (einmalig, einige Minuten)
uv run sportstaettenatlas seite              # Abstände rechnen, auf die Webseite
```

Wie weit es für die Einwohner bis zur nächsten Sportstätte einer Art ist: jede Sportstätte,
Sporthalle, Hallenbad (auch Kombi- und Cabriobad), Großspielfeld, Rundlaufbahn (die Arten und
ihre Schwellen stehen in `ARTEN` in `analysen/erreichbarkeit.py`). Je bewohnter 100-m-Zelle des
Zensus 2022 der Abstand in Luftlinie vom Mittelpunkt der Zelle zur nächsten solchen Sportstätte,
mit den Einwohnern gewichtet: Mittel, Median und Anteil der Einwohner innerhalb der Schwellen,
je Kreis, Verbandsgemeinde und Gemeinde. Gezählt werden alle Sportstätten des Bestands, auch
außerhalb des Landes; stillgelegte, im Bau oder in Planung nicht. So vollständig wie der
Bestand: Fehlt eine Sportstätte, wird der Weg zu lang.

Quelle: Zensus 2022, Bevölkerungszahl im 100-m-Gitter (Stichtag 15.05.2022), © Statistische
Ämter des Bundes und der Länder, dl-de/by-2-0. `einwohner-gitter` lädt das ZIP vom
Statistischen Bundesamt (etwa 18 MB), behält die bewohnten Zellen im Land mit ihrer Gemeinde und
legt sie unter `webseite/analysen/erreichbarkeit/` ab (ins Git); `seite` rechnet bei jedem Lauf
neu. Im Reiter „Analysen“: die Gebiete einer Ebene in fünf Stufen nach dem mittleren Abstand,
als Tabelle sortierbar mit Landeszeile und CSV.

## Schulen

```bash
uv run sportstaettenatlas schulen   # Export lesen, Lage über Nominatim (einmalig ~30 min), speichern
uv run sportstaettenatlas seite     # mit dem Bestand abgleichen, auf die Webseite
```

Quelle ist der CSV-Export der Schuldatenbank des Bildungsservers
(https://bildung.rlp.de/schulen/service). Er gehört nach `results/raw/schulen/` (nicht ins Git);
übernommen werden Schulnummer, Name, Schulart, Adresse und Webseite, nie die Telefonnummer.
Die Lage kommt aus der Adresse über Nominatim (OpenStreetMap), sonst aus dem Namen der Schule:
eine Anfrage je Sekunde, alle Antworten in `results/cache/schulen_lage.json`. Ein neuer Lauf
(z. B. mit einem neuen Export) fragt nur Adressen an, die dort fehlen; `--fehlende` dazu die
bisher nicht gefundenen, `--neu` alle (bricht der Lauf ab, bleibt das Bisherige im
Zwischenspeicher). Die Schulen mit ihrer Lage legt `schulen` unter `webseite/abgleich/schulen/`
ab (`lagen.json`, ins Git), was nicht gefunden wurde zum Prüfen in
`results/out/schulen_ohne_lage.csv`.

`seite` sucht bei jedem Lauf (auch in der GitHub Action) je Schule die Sportstätten des Atlas im Umkreis
von 1 km (`PRUEFUNG["schule_m"]`). Im Reiter „Datenabgleich“ → Schulen
sind Schulen mit einer Sporthalle im Umkreis grün, mit anderen Sportstätten, aber ohne Halle orange,
ohne Sportstätte rot. Als Halle zählen die Kategorie Sporthalle und Anlagen mit einem Hallentyp
(`HALLEN` in `umkreis.py`; keine Reit-, Tennis- oder Eissporthallen). Klick auf eine Schule zeigt den Umkreis
und die Sportstätten darin; als Liste nach Status. **Ausnahmen** („Ausnahme melden“, über
LimeSurvey) stehen in `daten/abgleich/schulen.csv` – keine eigene Sportstätte, nutzt eine weiter
entfernte Sportstätte, Lage korrigiert (siehe [daten/README.md](daten/README.md#befunde-zu-datenquellen)).

## Code

Der **Kern** rund um die Daten (`modell`, `bestand`, `pflege`), darauf zwei **Aufsätze**, die
`daten/` nur lesen (`abgleich`: externe Quellen wie ALKIS und Schulen mit dem Bestand vergleichen;
`analysen`: Auswertungen), und die **Webseite**, die Bestand und Ergebnisse der Aufsätze zeigt.
Ein Teil importiert nur aus den Teilen darüber, die Aufsätze nicht voneinander und der Kern nie
aus Aufsätzen oder Webseite; `tests/test_aufbau.py` meldet, wenn jemand das verletzt.

```
src/sportstaettenatlas/
  hilfen.py          Ordner, User-Agent – für alle
  modellbau.py       modell/erzeugt.py aus dem LinkML-Schema erzeugen (braucht `linkml`)
  modell/            Daten: das Datenmodell (importiert nichts aus den anderen Teilen)
    klassen.py         setzt das Modell aus den Schichten zusammen (ADR-0009); hier liest der Rest
    linkml/            die Quelle: sportstaetten.yaml, dazu die Vorlagen für die Pydantic-Klassen
    erzeugt.py         daraus erzeugte Pydantic-Klassen (modellbau.py)
    basis.py           gemeinsame Basisklasse, Regeln zwischen Feldern
    regeln.py          Regeln, die LinkML nicht ausdrücken kann; Felder je Anlagentyp
    definition.py      fachliche Definition: erzeugte Klassen mit diesen Regeln
    profil.py          Profil Rheinland-Pfalz: Lage im Land, Arten von Organisationen,
                       Grenzwerte der Prüfungen, Datenschutz-Muster, Beispiele
    darstellung.py     Abschnitte und Eingaben im Formular, Übersicht, Ablage
    vorschlag.py       Vorschlag aus dem Formular, Löschgründe, Datenquellen und Befunde
    anlagen.py         Schreibweisen der Anlagentypen bereinigen (Typen selbst: linkml/)
    werte.py           Werte aus Text lesen und bereinigen
    export.py          schema.json für die Webseite
    doku.py            datenmodell.json und vorschlagsformat.json für den Reiter „Datenmodell“
  bestand/           Daten: daten/ lesen, schreiben, prüfen (Befehle `pruefen`, `einordnen`,
                     `sportkomplex`)
    ablage.py          Ordner, Dateien, Organisationen, Sportkomplexe, Stützpunkte
    pruefung.py        Prüfungen über das Modell hinaus → daten/erzeugt/regelverstoesse.csv
    gebiete.py         Verwaltungsgebiete (VG250) und Zuordnung zur Gemeinde
    ergebnisse.py      gespeicherte Ergebnisse von Abgleich und Analysen in webseite/
  pflege/            Befüllung und Integration – verändert daten/ (Befehle `bestand`,
                     `organisationen`, `vorschlaege`, `vorlage`, `migrieren`)
    einlesen.py        CSV-Dateien lesen (Spalten über das Modell), Vorlagen
    entfernen.py       Einträge entfernen (Tabelle art, id, begruendung, grund, jahr); „abgerissen“: stilllegen
    vorschlaege.py     Vorschläge aus dem Formular übernehmen
    regelfolgen.py     Regelverstöße vor und nach der Übernahme vergleichen
    kommunen.py        Gebietskörperschaften als Organisationen
    atlas_export.py    Export des bisherigen Atlas lesen
  abgleich/          Aufsatz: externe Quellen mit dem Bestand vergleichen – liest daten/ nur
                     (Befehle `alkis`, `schulen`)
    raum.py            Umkreissuche (Raster) und Zählung je Gemeinde, ohne Geo-Bibliotheken
    alkis/             ALKIS-Abgleich (Aufbau im Kopf von __init__.py)
    schulen/           Schulen: Sportstätte im Umkreis? (Befehl `schulen`)
  analysen/          Aufsatz: Auswertungen – lesen daten/ nur (Befehle `crawler`, `einwohner`,
                     `einwohner-gitter`)
    crawler.py         Webseiten für Vereine suchen
    versorgung.py      Versorgung je Kreis (je 10.000 Einwohner)
  webseite/          Darstellung (Befehl `seite`)
    cli.py             Befehl `seite`: aus den gespeicherten Ergebnissen für die Seite rechnen
                       (auf_seite, siehe hilfen.Kontext)
    bauen.py           docs/ schreiben
    app/               die Seite: HTML, Stil, Schrift, Vorlagen und JavaScript als
                       ES-Module in lib/, daten/, karte/, ansichten/ (siehe app/__init__.py)
  cli.py             verteilt auf die Befehle der Teile (jeder Teil hat seine cli.py)
```

Erzeugte Dateien, die ins Git gehören: `daten/erzeugt/regelverstoesse.csv` (von `pruefen`) und
`src/sportstaettenatlas/modell/erzeugt.py` (von `modellbau`); der
Rest von `daten/` ist der Bestand und von Hand geschriebener Text.

## Tests

```bash
uv run pytest
```

### Code prüfen

Neben den Tests prüft die CI bei jedem Push den Stil (ruff: Formatierung, typische Fehler,
sortierte Importe), die Typen (mypy, Einstellungen in `pyproject.toml`) und die Skripte der
Webseite (ESLint: undefinierte und unbenutzte Namen, doppelte Schlüssel … – keine Stilregeln;
Einstellungen in `eslint.config.js`, braucht Node.js). Dieselben
Prüfungen laufen auf Wunsch vor jedem Commit (`.pre-commit-config.yaml`); ruff behebt dabei,
was sicher geht, und der Commit muss dann noch einmal mit den Korrekturen. Zwei Hooks erzeugen
bei jedem Commit Dateien neu: `datenmodell` (`modell/erzeugt.py`) und `regelverstoesse` (`daten/erzeugt/regelverstoesse.csv`).
Ändert einer etwas, die Dateien mit `git add` aufnehmen und noch einmal committen – sonst
scheitert in der CI `test_erzeugte_klassen_sind_aktuell` bzw. die Prüfung der
Regelverstöße:

```bash
npm install                               # einmal: ESLint nach node_modules/
uv run pre-commit install                 # einmal je Rechner
uv run pre-commit run --all-files         # alles prüfen, ohne zu committen
uv run ruff check --fix && uv run ruff format && uv run mypy && npm run lint   # von Hand
git commit --no-verify                    # im Notfall ohne Prüfung
```

Die Tests nutzen nur ausgedachte Daten. Die Skripte der Webseite werden mit `node --check`
geprüft, wenn Node.js installiert ist.

`tests/test_web.py` öffnet die Webseite in einem unsichtbaren Browser (Playwright): Jede
Ansicht lädt ohne JavaScript-Fehler, jede Art von Vorschlag ergibt JSON, das das Modell
`Vorschlag` annimmt, das Formular lehnt ab, was das Modell ablehnt, Änderungsliste,
Markierungen und Prüfschritt, Wechsel zwischen neuen Sportstätten ohne Verlust, dazu Organisationssuche,
Liste und Übersicht. Einmalig den Browser installieren, sonst werden diese Tests übersprungen:

```bash
uv run playwright install chromium        # unter Linux ggf. mit --with-deps
uv run pytest tests/test_web.py           # nur die Browser-Tests (gut 30 Sekunden)
```

Manches rechnen Python und das Formular je für sich. Gemeinsame Testfälle prüfen beide Seiten
(in Python und in `test_web.py`); wer daran etwas ändert, ergänzt dort einen Fall:

| Datei | was | Python | Formular (unter `src/sportstaettenatlas/webseite/app/`) |
|---|---|---|---|
| `tests/regeln_faelle.json` | Regeln zwischen Feldern (`braucht`, `nachkommastellen`, `teil_von`), Hinweis-Regeln, Hilfen für Doppelungen (Namen normalisieren, Ähnlichkeit, Abstand, Name ohne Rechtsform) | `test_regeln_faelle.py` | daten/schema.js, daten/hinweise.js, lib/vergleich.js |
| `tests/felder_faelle.json` | Regeln je Feld: Pflicht, Zahl, Auswahlliste, Grenzen, Format, Länge – auch in Unterobjekten und Zählern | `modell.pruefe` (`test_regeln_faelle.py`) | objektFehler in daten/schema.js |
| `tests/vorschlag_faelle.json` | der Weg vom Formular bis `daten/`: Werte des Formulars → Vorschlag → Bestand | `pflege/vorschlaege.py` (`test_vorschlaege.py`) | vorschlagDaten in ansichten/vorschlag/pruefung.js |

Grenzwerte und Meldungen stehen nur in `modell/profil.py` (`PRUEFUNG`) und `modell/basis.py`
(`MELDUNGEN`) und kommen
über `schema.json` ins Formular.

Leaflet kommt dabei aus `docs/vendor/leaflet` oder wird einmal nach `results/cache/` geladen.
