# ADR-0007: Datenschutz – keine personenbezogenen Kontaktdaten im öffentlichen Bestand

- Status: Vorgeschlagen
- Datum: 2026-12-14
- Beteiligte: Lennart (Entwurf); Abstimmung offen
- Folgt aus: ADR-0001, ADR-0003
- Verwandt: ADR-0005
- Ersetzt: –

## Kontext und Problem

Der Bestand liegt öffentlich im Git (ADR-0003), und jeder sieht alles (ADR-0005).
Zu Sportstätten und Organisationen gehören aber auch Ansprechpartner- und
Kontaktdaten (Namen, E-Mail, Telefon) – personenbezogen und nicht für die
Öffentlichkeit bestimmt. Ein öffentliches Repository ist zudem unwiderruflich:
Was einmal committet ist, bleibt in der Historie.

## Entscheidung

Personenbezogene Kontakt- und Ansprechpartnerdaten werden nicht veröffentlicht
und nicht in den öffentlichen Bestand importiert. Das Vorschlagsformular weist
E-Mail-Adressen ab. Nach außen (etwa gegenüber Datenquellen) tritt der Atlas nur
über eine feste Projekt-Kontaktadresse auf, nicht über persönliche Daten. Werden
solche Daten fachlich doch gebraucht, gehören sie in einen geschützten Teil (vgl.
den Auslöser in ADR-0003), nie ins öffentliche Repository.

## Begründung

- Datenschutz (DSGVO): Sachdaten zu Sportstätten sind öffentlich, personenbezogene
  Daten nicht.
- Ein öffentliches Git ist nicht rückholbar – ein versehentlicher Commit bleibt in
  der Historie. Deshalb gar nicht erst aufnehmen.
- Transparenz des Bestands und Schutz personenbezogener Daten lassen sich so
  zugleich wahren.

## Konsequenzen

- Positiv: kein Risiko, Personendaten öffentlich zu machen; klare Grenze für
  Importe und Formular.
- Preis: Importe müssen Kontakt- und Personendaten aktiv herausfiltern; das
  Formular verbietet E-Mails; für die Verwaltung solcher Daten braucht es den
  geschützten Teil.
- Folge: Bedarf an personenbezogenen Daten koppelt an den geschützten/privaten
  Teil aus ADR-0003 – und damit womöglich an einen Server (ADR-0001).

## Betrachtete Alternativen

- Kontaktdaten mitführen und nur in der Anzeige ausblenden – verworfen, weil sie
  im öffentlichen Git trotzdem vorhanden und dauerhaft auslesbar wären.
- Kontaktdaten pseudonymisieren – Aufwand ohne Sicherheitsgewinn, solange das Repo
  öffentlich ist.

## Auslöser für Neubewertung

Ansprechpartner- oder Kontaktdaten werden fachlich gebraucht (etwa für einen
Pflege-Workflow). Dann: geschützter Teil mit Zugriffsbeschränkung – koppelt an
ADR-0003 (privates Git) beziehungsweise ADR-0001 (Server).
