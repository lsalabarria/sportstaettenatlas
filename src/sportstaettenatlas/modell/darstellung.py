"""Darstellung des Datenmodells auf der Webseite und in der Ablage (ADR-0009): gehört zum Atlas,
nicht zur fachlichen Definition (definition.py). klassen.py legt diese Angaben über die Felder;
sie landen wie bisher im Schema (json_schema_extra).

Angaben je Feld:
  gruppe      Abschnitt im Formular und in der Übersicht (Reihenfolge: GRUPPEN bzw.
              ANLAGE_GRUPPEN)
  widget      besondere Eingabe/Anzeige: ja_nein, karte, chips, organisation, ort, url,
              anlagentyp, jahr, zaehler (Anzahl je Wert, z. B. Felder je Belag),
              organisationen (Liste von Namen aus dem Verzeichnis der Organisationen),
              objektliste (Liste von Objekten, z. B. Sanierungen), sportkomplex
  formular    False: nicht im Formular (IDs)
  uebersicht  False: zählt nicht zur Vollständigkeit in der Übersicht
  datei       False: steht nicht in der JSON-Datei (Sportanlagen haben eigene Dateien)
"""

from __future__ import annotations

from typing import Any

# Abschnitte des Formulars in dieser Reihenfolge
GRUPPEN = (
    "Sportstätte",
    "Adresse und Lage",
    "Nutzung",
    "Sportarten",
    "Organisationen",
    "Gebäude und Energie",
    "Kosten",
)
ANLAGE_GRUPPEN = (
    "Allgemein",
    "Sportarten",
    "Maße",
    "Belag und Felder",
    "Becken",
    "Ausstattung",
    "Licht",
    "Nutzung",
    "Barrierefreiheit",
    "Kosten",
)

# Angaben an der Klasse (model_config, json_schema_extra)
KLASSEN: dict[str, dict[str, Any]] = {
    "Sportstaette": {"gruppen": list(GRUPPEN)},
    "Sportanlage": {"gruppen": list(ANLAGE_GRUPPEN)},
}

# Klasse → Feld → Angaben; Felder ohne Angaben fehlen
FELDER: dict[str, dict[str, dict[str, Any]]] = {
    "Adresse": {
        "adresszusatz": {"uebersicht": False},
        "ort": {"widget": "ort"},
    },
    "Energietraeger": {
        "einbaujahr": {"widget": "jahr"},
    },
    "Verbrauch": {
        "jahr": {"widget": "jahr"},
    },
    "Sanierung": {
        "jahr": {"widget": "jahr"},
    },
    "Foerderung": {
        "jahr": {"widget": "jahr"},
    },
    "Sportanlage": {
        "id": {"formular": False, "uebersicht": False},
        # Allgemein
        "typ": {"gruppe": "Allgemein", "widget": "anlagentyp", "uebersicht": False},
        "bezeichnung": {"gruppe": "Allgemein"},
        "betriebsstatus": {"gruppe": "Allgemein"},
        "baujahr": {"gruppe": "Allgemein", "widget": "jahr"},
        "letzte_sanierung": {"gruppe": "Allgemein", "widget": "jahr"},
        # Sportarten
        "sportarten": {"gruppe": "Sportarten"},
        "wettkampf": {"gruppe": "Sportarten"},
        # Maße
        "laenge": {"gruppe": "Maße"},
        "breite": {"gruppe": "Maße"},
        "hoehe": {"gruppe": "Maße"},
        "flaeche": {"gruppe": "Maße"},
        "bahnlaenge": {"gruppe": "Maße"},
        "bahnen": {"gruppe": "Maße"},
        # Belag und Felder
        "bodenbelag": {"gruppe": "Belag und Felder"},
        "felder_je_belag": {"gruppe": "Belag und Felder", "widget": "zaehler"},
        "spielfelder": {"gruppe": "Belag und Felder"},
        "felder_je_sportart": {"gruppe": "Belag und Felder", "widget": "zaehler"},
        "kleinfelder_je_sportart": {"gruppe": "Belag und Felder", "widget": "zaehler"},
        "loecher": {"gruppe": "Belag und Felder"},
        # Becken
        "wasserflaeche": {"gruppe": "Becken"},
        "wasserflaeche_relevant": {"gruppe": "Becken"},
        "wasserflaeche_lehrbecken": {"gruppe": "Becken"},
        "becken_bis_25m": {"gruppe": "Becken"},
        "becken_25_bis_50m": {"gruppe": "Becken"},
        "becken_ueber_50m": {"gruppe": "Becken"},
        "becken_tiefer_3m": {"gruppe": "Becken"},
        "nichtschwimmerbecken": {"gruppe": "Becken"},
        "lehrbecken": {"gruppe": "Becken"},
        "kinderbecken": {"gruppe": "Becken"},
        "erholungsbecken": {"gruppe": "Becken"},
        "sprungturm": {"gruppe": "Becken", "widget": "ja_nein"},
        "sprungtuerme_3m": {"gruppe": "Becken"},
        "sprungtuerme_5m": {"gruppe": "Becken"},
        "sprungtuerme_10m": {"gruppe": "Becken"},
        "baederleben_id": {"gruppe": "Becken", "uebersicht": False},
        # Ausstattung
        "trennvorhang": {"gruppe": "Ausstattung", "widget": "ja_nein"},
        "bewaesserung": {"gruppe": "Ausstattung", "widget": "ja_nein"},
        "hoehenverstellbares_netz": {"gruppe": "Ausstattung", "widget": "ja_nein"},
        "kletterwand": {"gruppe": "Ausstattung", "widget": "ja_nein"},
        "boulderwand": {"gruppe": "Ausstattung", "widget": "ja_nein"},
        "dressurplatz": {"gruppe": "Ausstattung", "widget": "ja_nein"},
        "springplatz": {"gruppe": "Ausstattung", "widget": "ja_nein"},
        "schiessstaende_gedeckt": {"gruppe": "Ausstattung"},
        "schiessstaende_teilgedeckt": {"gruppe": "Ausstattung"},
        "schiessstaende_offen": {"gruppe": "Ausstattung"},
        "lifte": {"gruppe": "Ausstattung"},
        "spielgeraete": {"gruppe": "Ausstattung"},
        "ausstattung": {"gruppe": "Ausstattung"},
        # Licht
        "flutlicht": {"gruppe": "Licht", "widget": "ja_nein"},
        "leuchtmittel": {"gruppe": "Licht"},
        "lux": {"gruppe": "Licht"},
        # Nutzung
        "oeffnungsstunden": {"gruppe": "Nutzung"},
        "oeffnungsstunden_schule": {"gruppe": "Nutzung"},
        "oeffnungsstunden_verein": {"gruppe": "Nutzung"},
        "altersempfehlung": {"gruppe": "Nutzung"},
        # Barrierefreiheit
        "barrierefrei_erreichbar": {"gruppe": "Barrierefreiheit", "widget": "ja_nein"},
        "geeignet_mobilitaet": {"gruppe": "Barrierefreiheit", "widget": "ja_nein"},
        "geeignet_sehen": {"gruppe": "Barrierefreiheit", "widget": "ja_nein"},
        "geeignet_kleinwuchs": {"gruppe": "Barrierefreiheit", "widget": "ja_nein"},
        "geeignet_mental": {"gruppe": "Barrierefreiheit", "widget": "ja_nein"},
        # Kosten
        "baukosten": {"gruppe": "Kosten"},
        "waehrung": {"gruppe": "Kosten", "uebersicht": False},
        "sanierungen": {"gruppe": "Kosten", "widget": "objektliste"},
        "foerderungen": {"gruppe": "Kosten", "widget": "objektliste"},
    },
    "Sportstaette": {
        "id": {"formular": False, "uebersicht": False},
        # Sportstätte
        "name": {"gruppe": "Sportstätte"},
        "kategorie": {"gruppe": "Sportstätte"},
        # Adresse und Lage
        "adresse": {"gruppe": "Adresse und Lage"},
        "lage": {"gruppe": "Adresse und Lage", "widget": "karte", "uebersicht": False},
        "entfernung_oepnv": {"gruppe": "Adresse und Lage"},
        # Nutzung
        "oeffentlicher_zugang": {"gruppe": "Nutzung", "widget": "ja_nein"},
        "schulsport": {"gruppe": "Nutzung", "widget": "ja_nein"},
        "wlan": {"gruppe": "Nutzung", "widget": "ja_nein"},
        "zuschauerplaetze": {"gruppe": "Nutzung"},
        # Sportstätte
        "betriebsstatus": {"gruppe": "Sportstätte"},
        "stillgelegt_seit": {"gruppe": "Sportstätte", "widget": "jahr"},
        "sportkomplex": {"gruppe": "Sportstätte", "widget": "sportkomplex"},
        # Organisationen
        "eigentuemer": {"gruppe": "Organisationen", "widget": "organisation"},
        "eigentuemer_typ": {"gruppe": "Organisationen"},
        "betreiber": {"gruppe": "Organisationen", "widget": "organisation"},
        "betreiber_typ": {"gruppe": "Organisationen"},
        "website": {"gruppe": "Organisationen", "widget": "url"},
        "nutzer": {"gruppe": "Organisationen", "widget": "organisationen"},
        # Sportarten
        "sportarten": {"gruppe": "Sportarten", "widget": "chips"},
        "wettkampfanlage": {"gruppe": "Sportarten"},
        # Gebäude und Energie
        "baujahr": {"gruppe": "Gebäude und Energie", "widget": "jahr"},
        "letzte_sanierung": {"gruppe": "Gebäude und Energie", "widget": "jahr"},
        "fassadenmaterial": {"gruppe": "Gebäude und Energie"},
        "funktionsraeume": {"gruppe": "Gebäude und Energie", "widget": "zaehler"},
        "energietraeger": {"gruppe": "Gebäude und Energie", "widget": "objektliste"},
        "verbraeuche": {"gruppe": "Gebäude und Energie", "widget": "objektliste"},
        # Kosten
        "sanierungen": {"gruppe": "Kosten", "widget": "objektliste"},
        "foerderungen": {"gruppe": "Kosten", "widget": "objektliste"},
        # Sportstätte
        "anlagen": {"formular": False, "datei": False, "gruppe": "Sportstätte"},
    },
    "Sportkomplex": {
        "id": {"formular": False, "uebersicht": False},
        "lage": {"uebersicht": False},
    },
    "Stuetzpunkt": {
        "id": {"formular": False, "uebersicht": False},
        "sportarten": {"widget": "chips"},
        "traeger": {"widget": "organisation"},
        "quelle": {"widget": "url"},
        "sportstaetten": {"formular": False},
        "sportkomplexe": {"formular": False},
    },
    "Organisation": {
        "id": {"formular": False, "uebersicht": False},
        "ars": {"formular": False},
        "website": {"widget": "url"},
        "uebergeordnet": {"widget": "organisation"},
    },
}
