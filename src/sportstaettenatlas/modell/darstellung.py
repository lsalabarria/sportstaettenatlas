"""Darstellung des Datenmodells auf der Webseite und in der Ablage (ADR-0009): gehört zum Atlas,
nicht zur fachlichen Definition (definition.py). klassen.py legt diese Angaben über die Felder;
sie landen wie bisher im Schema (json_schema_extra).

Angaben je Feld:
  gruppe      Abschnitt im Formular und in der Übersicht – aus ABSCHNITTE
  widget      besondere Eingabe/Anzeige. Folgt aus dem Typ (klassen.abgeleitet):
                ja_nein      Auswahlliste Ja/Nein
                jahr         Typ Jahr
                zaehler      Anzahl je Wert, z. B. Felder je Belag
                objektliste  Liste von Objekten, z. B. Sanierungen
              sonst in BESONDERS: karte, ort, organisation, organisationen (Liste von Namen aus
              dem Verzeichnis der Organisationen), anlagentyp, sportkomplex, chips, url
  formular    False: nicht im Formular (`id` immer, sonst in BESONDERS)
  uebersicht  False: zählt nicht zur Vollständigkeit in der Übersicht (`id` immer)
  datei       False: steht nicht in der JSON-Datei (Sportanlagen haben eigene Dateien)
  ablage      Zusatz zur Beschreibung: wo der Atlas die Daten ablegt – aus ABLAGE
"""

from __future__ import annotations

from typing import Any

# Abschnitte des Formulars und der Übersicht in dieser Reihenfolge, je Abschnitt seine Felder.
# Jedes Feld im Formular gehört zu genau einem (tests/test_modell.py prüft das).
ABSCHNITTE: dict[str, dict[str, tuple[str, ...]]] = {
    "Sportstaette": {
        "Sportstätte": (
            "name",
            "kategorie",
            "betriebsstatus",
            "stillgelegt_seit",
            "sportkomplex",
            "anlagen",
        ),
        "Adresse und Lage": ("adresse", "lage", "entfernung_oepnv"),
        "Nutzung": ("oeffentlicher_zugang", "schulsport", "wlan", "zuschauerplaetze"),
        "Sportarten": ("sportarten", "wettkampfanlage"),
        "Organisationen": (
            "eigentuemer",
            "eigentuemer_typ",
            "betreiber",
            "betreiber_typ",
            "website",
            "nutzer",
        ),
        "Gebäude und Energie": (
            "baujahr",
            "letzte_sanierung",
            "fassadenmaterial",
            "funktionsraeume",
            "energietraeger",
            "verbraeuche",
        ),
        "Kosten": ("sanierungen", "foerderungen"),
    },
    "Sportanlage": {
        "Allgemein": (
            "typ",
            "bezeichnung",
            "beschreibung",
            "betriebsstatus",
            "baujahr",
            "letzte_sanierung",
        ),
        "Sportarten": ("sportarten", "wettkampf"),
        "Maße": ("laenge", "breite", "hoehe", "flaeche", "bahnlaenge", "bahnen"),
        "Belag und Felder": (
            "bodenbelag",
            "felder_je_belag",
            "spielfelder",
            "felder_je_sportart",
            "kleinfelder_je_sportart",
            "loecher",
        ),
        "Becken": (
            "wasserflaeche",
            "wasserflaeche_relevant",
            "wasserflaeche_lehrbecken",
            "becken_bis_25m",
            "becken_25_bis_50m",
            "becken_ueber_50m",
            "becken_tiefer_3m",
            "nichtschwimmerbecken",
            "lehrbecken",
            "kinderbecken",
            "erholungsbecken",
            "sprungturm",
            "sprungtuerme_3m",
            "sprungtuerme_5m",
            "sprungtuerme_10m",
            "baederleben_id",
        ),
        "Ausstattung": (
            "trennvorhang",
            "bewaesserung",
            "hoehenverstellbares_netz",
            "kletterwand",
            "boulderwand",
            "dressurplatz",
            "springplatz",
            "schiessstaende_gedeckt",
            "schiessstaende_teilgedeckt",
            "schiessstaende_offen",
            "lifte",
            "spielgeraete",
            "ausstattung",
        ),
        "Licht": ("flutlicht", "leuchtmittel", "lux"),
        "Nutzung": (
            "oeffnungsstunden",
            "oeffnungsstunden_schule",
            "oeffnungsstunden_verein",
            "altersempfehlung",
        ),
        "Barrierefreiheit": (
            "barrierefrei_erreichbar",
            "geeignet_mobilitaet",
            "geeignet_sehen",
            "geeignet_kleinwuchs",
            "geeignet_mental",
        ),
        "Kosten": ("baukosten", "waehrung", "sanierungen", "foerderungen"),
    },
}
GRUPPEN = tuple(ABSCHNITTE["Sportstaette"])
ANLAGE_GRUPPEN = tuple(ABSCHNITTE["Sportanlage"])

# Was nicht aus dem Typ folgt: Klasse → Feld → Angaben
BESONDERS: dict[str, dict[str, dict[str, Any]]] = {
    "Adresse": {
        "adresszusatz": {"uebersicht": False},
        "ort": {"widget": "ort"},
    },
    "Sportanlage": {
        "typ": {"widget": "anlagentyp", "uebersicht": False},
        "baederleben_id": {"uebersicht": False},
        "waehrung": {"uebersicht": False},
    },
    "Sportstaette": {
        "lage": {"widget": "karte", "uebersicht": False},
        "sportkomplex": {"widget": "sportkomplex"},
        "eigentuemer": {"widget": "organisation"},
        "betreiber": {"widget": "organisation"},
        "website": {"widget": "url"},
        "nutzer": {"widget": "organisationen"},
        "sportarten": {"widget": "chips"},
        "anlagen": {"formular": False, "datei": False},
    },
    "Sportkomplex": {
        "lage": {"uebersicht": False},
    },
    "Stuetzpunkt": {
        "sportarten": {"widget": "chips"},
        "traeger": {"widget": "organisation"},
        "quelle": {"widget": "url"},
        "sportstaetten": {"formular": False},
        "sportkomplexe": {"formular": False},
    },
    "Organisation": {
        "ars": {"formular": False},
        "website": {"widget": "url"},
        "uebergeordnet": {"widget": "organisation"},
    },
}

# Wo der Atlas die Daten ablegt (bestand/ablage.py): ergänzt die Beschreibung eines Feldes aus der
# Definition, die selbst keine Pfade nennt. Klasse → Feld → Zusatz.
ABLAGE: dict[str, dict[str, str]] = {
    "Sportstaette": {
        "id": "zugleich Name des Ordners, in der Datei Pflicht",
        "sportkomplex": "Sportkomplexe liegen in daten/<LAND>/<Kreis>/sportkomplexe/",
        "eigentuemer": "abgelegt in daten/organisationen/",
        "betreiber": "abgelegt in daten/organisationen/",
        "nutzer": "abgelegt in daten/organisationen/",
        "anlagen": "eigene Dateien im Ordner der Sportstätte, nicht in `<id>_meta.json`",
    },
    "Sportanlage": {"id": "zugleich der Dateiname, in der Datei Pflicht"},
    "Sportkomplex": {
        "id": "zugleich der Dateiname, in der Datei Pflicht",
        "lage": "ohne Lage bestimmen die Sportstätten den Kreis-Ordner",
    },
    "Stuetzpunkt": {
        "id": "zugleich der Dateiname, in der Datei Pflicht",
        "traeger": "abgelegt in daten/organisationen/",
    },
    "Organisation": {
        "id": "zugleich der Dateiname, in der Datei Pflicht",
        "typ": "bestimmt den Ordner in daten/organisationen/",
    },
}
# … und zu einer Klasse (im Reiter „Datenmodell“ nach ihrer Beschreibung)
ABLAGE_KLASSEN: dict[str, str] = {
    "Sportanlage": "Zu welcher Sportstätte sie gehört, sagt der Ordner, in dem ihre Datei liegt.",
}
