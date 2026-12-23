# ADR-0009: Definition des Datenmodells getrennt von der Umsetzung

- Status: Vorgeschlagen
- Datum: 2026-12-16
- Beteiligte: Lennart (Entwurf); Abstimmung offen
- Folgt aus: ADR-0001
- Verwandt: ADR-0006, ADR-0008
- Ergänzt durch: ADR-0010 (die Definition steht jetzt in LinkML)
- Ersetzt: –

## Kontext und Problem

Das Datenmodell stand in `src/sportstaettenatlas/modell/klassen.py` als Pydantic-Klassen. In
derselben Datei, oft im selben Feldaufruf, steckte Wissen verschiedener Art:

- die **fachliche Definition**: Klassen und Felder, Titel, Beschreibungen, Wertebereiche,
  Auswahllisten, Einheiten, Regeln zwischen Feldern, Typen der Sportanlagen und ihre Merkmale;
- das **Profil des Atlas** für Rheinland-Pfalz: Lage innerhalb des Landes, Arten von
  Organisationen wie „Sportverein im LSB RLP“, Format der LSB-Nummer, Grenzwerte der Prüfungen,
  Datenschutz-Muster, Beispiele;
- die **Darstellung** auf der Webseite: Abschnitt (`gruppe`), Eingabe (`widget`), im Formular
  oder nicht, zählt zur Übersicht, steht in der Datei;
- der **Prozess** der Pflege: das Format des Vorschlags aus dem Formular, Löschgründe,
  Datenquellen des Abgleichs und ihre Befunde.

Eine bundesweite Definition der Sportstätten soll eines Tages auf openCode stehen
(`dsa-definition`, CC BY 4.0), damit andere Länder und Werkzeuge sie nutzen können. Dort darf nur
die fachliche Definition stehen, ohne Bezug zum Atlas. Solange alles in einer Datei verwoben ist,
lässt sie sich nicht herauslösen, und jede Änderung an der Darstellung oder am Vorschlag berührt
die Definition.

## Entscheidung

Wir trennen das Modell in vier Schichten. Die fachliche Definition ist `modell/definition.py`
(Pydantic); die übrigen Schichten legen sich darüber:

| Schicht | Inhalt | Ort |
|---|---|---|
| Definition | Klassen, Felder, Auswahllisten, Regeln, Typen der Sportanlagen (`ANLAGENGRUPPEN`) und Merkmale je Typ | `modell/definition.py` |
| Profil | was der Atlas für Rheinland-Pfalz festlegt oder einschränkt | `modell/profil.py` |
| Darstellung | Abschnitte des Formulars und Besonderes je Feld; Eingaben wie Ja/Nein, Jahr oder „Anzahl je Wert“ folgen aus dem Typ; wo der Atlas die Daten ablegt (Zusatz zur Beschreibung) | `modell/darstellung.py` |
| Prozess | Vorschlag, Löschgründe, Datenquellen und Befunde | `modell/vorschlag.py` |

`modell/klassen.py` setzt die Schichten zusammen: Profil und Darstellung werden über die Klassen
der Definition gelegt, danach entsteht der Vorschlag aus den fertigen Klassen. Alle anderen Teile
(`bestand`, `pflege`, `abgleich`, `webseite`) lesen weiter nur über `modell`.

Festlegungen dazu:

- **Die Definition enthält nichts, was nur der Atlas kennt.** Ein Test prüft, dass in
  `definition.py` keine Werte zu Rheinland-Pfalz und keine Pfade der Ablage stehen und Profil,
  Darstellung und Vorschlag dort fehlen. Wo der Atlas Dateien ablegt, ergänzt die Darstellung an
  der Beschreibung des Feldes.
- **Werte bleiben Titel:** Der Atlas speichert die Titel der Auswahllisten. Das Profil darf Titel
  für das Land festlegen (z. B. „Sportverein im LSB RLP“ für „Sportverein im Landessportbund“).
- **Umfang:** Zur Definition gehört alles Fachliche, also auch Energieträger, Verbräuche,
  Sanierungen und Förderungen, Sportkomplex, Stützpunkt und Organisation. Die Vereinsnummer im
  Landessportbund (`lsb_nummer`) ist Teil der Definition; ihr Format legt das Profil fest.
- **Später LinkML:** Die Definition kann zu einem späteren Zeitpunkt in LinkML überführt werden
  (wie in `dsa-definition`) und dann auf openCode liegen; der Atlas bindet sie dann in fester
  Version ein und baut die Pydantic-Klassen daraus. Bis dahin ist `definition.py` die Definition.

## Begründung

- Nur eine getrennte Definition lässt sich später veröffentlichen und von anderen nutzen, ohne den
  Atlas mitzunehmen.
- Wer die Darstellung oder den Vorschlag ändert, berührt die Definition nicht mehr – und
  umgekehrt ist sichtbar, wenn sich die Definition ändert.
- Die Trennung in Python kostet wenig und ändert am Ergebnis nichts: Ein Schnappschuss-Test
  (`tests/test_schnappschuss.py`) hält das Schema der Webseite und die Feldtabellen fest.
- Eine Überführung in LinkML lohnt erst, wenn die Definition tatsächlich außerhalb des Atlas
  gebraucht wird. Bis dahin wäre sie Aufwand ohne Nutzer, und einiges müsste über eigene
  Annotationen laufen (siehe Alternativen).

## Konsequenzen

- Positiv: Definition, Profil, Darstellung und Prozess lassen sich einzeln lesen und ändern; ein
  weiteres Land braucht nur ein eigenes Profil; die Definition kann eigene Versionen und eine
  eigene Lizenz (ADR-0008) bekommen.
- Preis: Ein Feld der Sportstätte oder Sportanlage steht in der Definition und in einem Abschnitt
  der Darstellung (ein Test meldet, wenn es fehlt); `klassen.py` legt Angaben nachträglich über
  fertige Pydantic-Klassen und baut sie neu (`model_rebuild`), das ist weniger offensichtlich als
  ein einzelner Feldaufruf. Die Definition ist vorerst Python-Code und nur mit Python nutzbar.
- Folgeentscheidungen: Überführung in LinkML und Einbindung in den Atlas (Kopie mit
  Versionsangabe oder Git-Submodul); ob die Daten auf Schlüssel statt Titel umsteigen.

## Betrachtete Alternativen

- Alles bleibt in `klassen.py`, nur besser kommentiert – verworfen, weil sich so nichts
  auslagern lässt.
- Die Definition gleich in LinkML schreiben – vorerst zurückgestellt. Vieles kann LinkML selbst
  (Pflicht, Wertebereiche, Muster, Auswahllisten mit Schlüssel und Titel, Typen in Gruppen,
  Einheiten, einfache Regeln wie „Baukosten braucht Währung“). Anderes nicht direkt: „Anzahl je
  Wert“ (z. B. Felder je Belag), Auswahllisten aus Zahlen (Beleuchtungsstärke), Textlängen, weiche
  Regeln (Hinweise), Teilmengen zwischen Feldern und die Merkmale je Typ – das liefe über eigene
  Annotationen, die nur der Atlas versteht.
- Code-Generator von LinkML (`gen-pydantic`) für die spätere Überführung – eher nicht, weil er
  weder die eigenen Regeln noch Profil und Darstellung kennt und `linkml` eine schwere Abhängigkeit
  ist; ein kleiner eigener Lader genügt.

## Auslöser für Neubewertung

Die Definition soll außerhalb des Atlas genutzt werden (ein anderes Land, ein anderes Werkzeug,
Veröffentlichung auf openCode): dann ist die Überführung in LinkML zu entscheiden. Ebenso, wenn
die Trennung im Alltag mehr stört als nützt, etwa weil fast jede Änderung alle Schichten berührt.
