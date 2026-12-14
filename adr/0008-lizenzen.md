# ADR-0008: Lizenzen für Code und Daten

- Status: Vorgeschlagen
- Datum: 2026-12-14
- Beteiligte: Lennart (Entwurf); Lizenzwahl mit der Hochschule abzustimmen
- Folgt aus: ADR-0001
- Verwandt: ADR-0003
- Ersetzt: –

## Kontext und Problem

Der Atlas soll nachnutzbar sein. Dafür müssen Code und Daten unter klaren Lizenzen
stehen. Die Daten stammen teils aus Quellen mit eigenen Lizenzbedingungen (z. B.
die Verwaltungsgrenzen des BKG unter dl-de/by-2-0), deren Pflichten – vor allem
die Namensnennung – erhalten bleiben müssen.

## Entscheidung

Vorgeschlagen (Lizenznamen mit der Hochschule zu bestätigen):

- **Code** unter einer permissiven Open-Source-Lizenz (z. B. MIT).
- **Eigene Daten** unter einer offenen Lizenz mit Namensnennung (z. B. CC BY 4.0
  oder dl-de/by-2-0).
- **Fremddaten** unter ihrer jeweiligen Lizenz; deren Bedingungen und
  Attributionen werden erhalten und ausgewiesen (z. B. BKG VG250, dl-de/by-2-0).

Lizenzdateien und eine Herkunfts-/Attributionsangabe gehören ins Repository und
auf die Seite.

## Begründung

- Nachnutzbarkeit ist ein Ziel; ohne klare Lizenz ist Nachnutzung rechtlich
  unsicher.
- Permissiver Code und offene Daten mit Namensnennung sind im Umfeld offener
  Geodaten üblich (zum Vergleich: LIPAS nutzt MIT für den Code und CC BY 4.0 für
  die Daten).
- Fremddaten-Lizenzen sind bindend und müssen sauber getrennt ausgewiesen werden.

## Konsequenzen

- Positiv: klare Rechtslage für Nachnutzende; getrennte Lizenz für eigene und
  fremde Daten.
- Preis: Herkunft und Attribution jeder Fremdquelle müssen gepflegt werden; die
  konkrete Lizenzwahl ist eine organisatorische/rechtliche Entscheidung (Hochschule).
- Offen: die endgültigen Lizenznamen sind noch zu bestätigen.

## Betrachtete Alternativen

- Keine Lizenz – rechtlich „alle Rechte vorbehalten", damit faktisch nicht
  nachnutzbar. Verworfen.
- Eine Copyleft-Lizenz (z. B. GPL/ODbL) – stärkere Weitergabepflichten; möglich,
  aber höhere Hürde für Nachnutzung. Als Standard nicht vorgeschlagen.

## Auslöser für Neubewertung

Eine neue Datenquelle mit unvereinbarer Lizenz, oder eine Vorgabe der Hochschule
bzw. des Fördergebers zur Lizenzierung.
