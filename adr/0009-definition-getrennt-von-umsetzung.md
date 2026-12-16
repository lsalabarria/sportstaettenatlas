# ADR-0009: Definition des Datenmodells getrennt von der Umsetzung

- Status: Vorgeschlagen
- Datum: 2026-12-16
- Beteiligte: Lennart (Entwurf); Abstimmung offen
- Folgt aus: ADR-0001
- Verwandt: ADR-0006, ADR-0008
- Ersetzt: –

## Kontext und Problem

Das Datenmodell steht in `src/sportstaettenatlas/modell/klassen.py` als Pydantic-Klassen. In
derselben Datei, oft im selben Feldaufruf, steckt Wissen verschiedener Art:

- die **fachliche Definition**: Klassen und Felder, Titel, Beschreibungen, Wertebereiche,
  Auswahllisten, Einheiten, Regeln zwischen Feldern, Merkmale je Anlagentyp;
- das **Profil des Atlas** für Rheinland-Pfalz: Lage innerhalb des Landes, Arten von
  Organisationen wie „Sportverein im LSB RLP“, Format der LSB-Nummer, Grenzwerte der Prüfungen,
  Datenschutz-Muster, Beispiele;
- die **Darstellung** auf der Webseite: Abschnitt (`gruppe`), Eingabe (`widget`), im Formular
  oder nicht, zählt zur Übersicht, steht in der Datei;
- der **Prozess** der Pflege: das Format des Vorschlags aus dem Formular, Löschgründe,
  Datenquellen des Abgleichs und ihre Befunde.

Eine bundesweite Definition der Sportstätten soll eines Tages auf openCode stehen
(`dsa-definition`, LinkML, CC BY 4.0), damit andere Länder und Werkzeuge sie nutzen können. Dort
darf nur die fachliche Definition stehen, ohne Bezug zum Atlas. Solange alles in einer Datei
verwoben ist, lässt sie sich nicht herauslösen, und jede Änderung an der Darstellung oder am
Vorschlag berührt die Definition.

## Entscheidung

Wir trennen das Modell in vier Schichten und machen die fachliche Definition zur einzigen Quelle,
aus der die Pydantic-Klassen entstehen:

| Schicht | Inhalt | Ort heute | Ort später |
|---|---|---|---|
| Definition | Klassen, Felder, Auswahllisten, Regeln, Merkmale je Typ | `modell/definition.py` | `dsa-definition` (LinkML-YAML), im Atlas in fester Version eingebunden |
| Profil | was der Atlas für Rheinland-Pfalz festlegt oder einschränkt | `modell/profil.py` | Atlas |
| Darstellung | Angaben für Formular, Übersicht und Ablage je Feld | `modell/darstellung.py` | Atlas |
| Prozess | Vorschlag, Löschgründe, Datenquellen und Befunde | `modell/vorschlag.py` | Atlas |

`modell/klassen.py` setzt die Schichten zusammen: Profil und Darstellung werden über die Klassen
der Definition gelegt, danach entsteht der Vorschlag aus den fertigen Klassen. Alle anderen Teile
(`bestand`, `pflege`, `abgleich`, `webseite`) lesen weiter nur über `modell`.

Festlegungen dazu:

- **Format der Definition:** LinkML wie in `dsa-definition`. Was LinkML selbst kann (Pflicht,
  Wertebereich, Muster, Auswahllisten), steht dort; die eigenen Regeln (`braucht`, `teil_von`,
  Hinweise wie „nicht vor dem Baujahr“) als `annotations` mit einem beschriebenen Vokabular.
- **Pydantic ist Umsetzung:** Ein kleiner eigener Lader baut die Klassen aus der Definition und
  legt Profil und Darstellung darüber. Kein Code-Generator von LinkML.
- **Werte bleiben Titel:** Die Definition bekommt feste Schlüssel und Titel; der Atlas speichert
  vorerst weiter die Titel. Das Profil darf Titel für das Land festlegen (z. B. „Sportverein im
  LSB RLP“ für „Sportverein im Landessportbund“). Ein Umstieg der Daten auf Schlüssel wäre eine
  eigene Migration.
- **Umfang:** Am Ende gehört die ganze fachliche Definition nach openCode, also auch
  Energieträger, Verbräuche, Sanierungen und Förderungen, Sportkomplex, Stützpunkt und
  Organisation. Die Vereinsnummer im Landessportbund (`lsb_nummer`) ist Teil der bundesweiten
  Definition; ihr Format legt das Profil fest.

Vorgehen in Schritten, jeder ohne sichtbare Änderung am Ergebnis:

1. Ein Schnappschuss-Test hält das Schema der Webseite und die Feldtabellen fest
   (`tests/test_schnappschuss.py`).
2. `klassen.py` wird in Definition, Profil, Darstellung und Vorschlag getrennt (Python).
3. Die Definition wird LinkML-YAML im Atlas; der Lader baut daraus die Klassen.
4. Die YAML-Datei zieht nach `dsa-definition`; der Atlas bindet eine feste Version ein, ein Test
   meldet, wenn die eingebundene Fassung nicht zur angegebenen Version passt.

## Begründung

- Nur eine getrennte Definition lässt sich auf openCode veröffentlichen und von anderen nutzen,
  ohne den Atlas mitzunehmen.
- Wer die Darstellung oder den Vorschlag ändert, berührt die Definition nicht mehr – und
  umgekehrt ist sichtbar, wenn sich die Definition ändert.
- LinkML ist das Format, das `dsa-definition` schon nutzt; es beschreibt Schemas unabhängig von
  einer Programmiersprache, auch das Formular (JavaScript) könnte es lesen.
- Der Schnappschuss macht jeden Schritt überprüfbar: Schema und Doku bleiben Zeichen für Zeichen
  gleich.

## Konsequenzen

- Positiv: Definition, Profil, Darstellung und Prozess lassen sich einzeln lesen und ändern; ein
  weiteres Land braucht nur ein eigenes Profil; die Definition kann eigene Versionen und eine
  eigene Lizenz (ADR-0008) bekommen.
- Preis: Ein Feld steht an bis zu drei Stellen (Definition, Darstellung, gegebenenfalls Profil);
  `klassen.py` legt Angaben nachträglich über fertige Pydantic-Klassen und baut sie neu
  (`model_rebuild`), das ist weniger offensichtlich als ein einzelner Feldaufruf. Bis Schritt 4
  ist die Definition Python-Code im Atlas.
- Folgeentscheidungen: Versionierung und Einbindung der Definition (Kopie mit Versionsangabe
  oder Git-Submodul) bei Schritt 4; ob die Daten auf Schlüssel statt Titel umsteigen; wie
  Beschreibungen ohne Pfade des Atlas formuliert werden (heute nennen einige
  `daten/organisationen/`).

## Betrachtete Alternativen

- Pydantic bleibt die Quelle, die Definition wird für openCode daraus erzeugt – verworfen, weil
  dann die Pydantic-Klassen (mit Darstellung und Prozess) führend blieben und eine Änderung auf
  openCode nicht zurückfließen könnte.
- Code-Generator von LinkML (`gen-pydantic`) – verworfen, weil er weder die eigenen Regeln noch
  Profil und Darstellung kennt und `linkml` eine schwere Abhängigkeit ist.
- Alles bleibt in `klassen.py`, nur besser kommentiert – verworfen, weil sich so nichts
  auslagern lässt.

## Auslöser für Neubewertung

Die Definition wird auf openCode nicht weitergeführt oder von niemandem außer dem Atlas genutzt;
dann kann sie wieder ganz in den Atlas zurück. Ebenso, wenn LinkML die Regeln dauerhaft nur über
eigene `annotations` ausdrücken kann und ein anderes Format sie besser trägt.
