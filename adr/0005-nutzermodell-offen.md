# ADR-0005: Offenes Nutzermodell, Nachschärfen nur bei Missbrauch

- Status: Vorgeschlagen
- Datum: 2026-12-14
- Beteiligte: Lennart (Entwurf); Abstimmung offen
- Folgt aus: ADR-0001, ADR-0004
- Verwandt: ADR-0006
- Ersetzt: –

## Kontext und Problem

Wer darf was sehen und vorschlagen? Ziel ist niederschwellige Beteiligung bei
öffentlichen Daten – ohne eigenes Nutzer- und Rechtesystem (ADR-0001) und ohne
Missbrauch Tür und Tor zu öffnen.

## Entscheidung

Jeder sieht alles. Solange keine Manipulation festgestellt wird, kann jeder
überall Vorschläge machen – ohne Konto und ohne Anmeldung. Wird Manipulation
festgestellt, schärfen wir innerhalb von LimeSurvey nach (zum Beispiel
IP-Adresse prüfen, Registrierung beziehungsweise Anmeldung bei LimeSurvey
verlangen), statt ein eigenes Nutzersystem zu bauen.

## Begründung

- Maximale Offenheit und Transparenz, minimale Hürde für Beiträge.
- Missbrauchsschutz erst bei Bedarf und mit Bordmitteln von LimeSurvey – kein
  eigenes Rollen- und Rechtesystem, kein Server.
- Integrität und Qualität tragen ohnehin der Prüfschritt (ADR-0004) und die
  Prüfungen (ADR-0006).

## Konsequenzen

- Positiv: jeder kann mitmachen, nichts zu betreiben, keine Kontenverwaltung.
- Preis: standardmäßig keine verlässliche Zuordnung „wer hat vorgeschlagen";
  gegen Missbrauch wird erst reagiert, wenn er auffällt.
- Die Eskalationsstufen (IP-Prüfung, Registrierung) sind als Option in LimeSurvey
  vorgesehen, aber nicht aktiv.

## Betrachtete Alternativen

- Rollen und Rechte wie bei LIPAS (city-, type-, site-manager,
  Admin-Freischaltung, Login per JWT) – bildet Zuständigkeiten gut ab, braucht
  aber Server und Verwaltung.
- Pflicht-Anmeldung für alle Vorschläge – höhere Hürde, als Standard verworfen.

## Auslöser für Neubewertung

Festgestellte Manipulation oder Spam, oder Bedarf an verlässlicher Zuordnung
beziehungsweise Rollen. Erste Stufe: IP-Prüfung und Registrierung in LimeSurvey.
Reicht das nicht, ist ein echtes Nutzermanagement zu prüfen – das berührt dann
ADR-0001 (Server).
