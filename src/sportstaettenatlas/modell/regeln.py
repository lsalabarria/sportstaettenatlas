"""Regeln und Angaben, die LinkML nicht ausdrücken kann (oder nicht prüft).

Das Modell selbst – Klassen, Merkmale, Auswahllisten, Pflicht, Wertebereiche, Muster, Einheiten,
„Baukosten braucht Währung“ – steht in linkml/sportstaetten.yaml. definition.py legt die Angaben
von hier über die daraus erzeugten Klassen (erzeugt.py):

  min_length, max_length   Länge eines Textes
  nachkommastellen         Zahl braucht mindestens so viele (Koordinaten: 4, etwa 10 m)
  teil_von                 Werte müssen auch im genannten Feld stehen (Wettkampf → Sportarten)
  einheit_aus              Einheit steht in einem anderen Feld (Baukosten → Währung)
  hinweise                 Regeln aus hinweise.py; sie machen den Datensatz nicht ungültig
  MERKMALE                 welche Felder es bei welchem Anlagentyp gibt, KATEGORIE_MERKMALE
                           ebenso je Kategorie

Hier steht nichts, was nur der Atlas festlegt (dafür: profil.py, darstellung.py).
"""

from __future__ import annotations

from typing import Any

from . import hinweise as h
from . import linkml

# Arten von Kommunen, die zu „Stadt/Gemeinde“ (Ebene unbekannt) passen
GEMEINDE_EBENEN = (
    "Kreisfreie Stadt",
    "Ortsgemeinde",
    "Stadt/Gemeinde",
    "Verbandsangehörige Stadt",
    "Verbandsfreie Gemeinde",
    "Verbandsgemeinde",
)
# eine Zahl am Ende der Straße, die keine Hausnummer ist („Bundesstraße 412“, „K 85“)
STRASSENNUMMER = (
    r"(bundes|landes|kreis|staats)stra(ss|ß)e\s*\d+$|\b[blk]\s*\d+$|geb(ä|ae)ude\s*\d+$"
)
GESCHLOSSEN = ("stillgelegt/geschlossen",)  # Betriebsstatus ohne Öffnungszeiten
OFFEN = tuple(
    b["titel"] for b in linkml.begriffe("Betriebsstatus") if b["titel"] not in GESCHLOSSEN
)

# Welche Felder es je Anlagentyp gibt (MERKMALE); MERKMALE_ALLE und jedes Feld, das dort
# nicht steht, gelten für alle Typen. Daraus folgt die Angabe „fuer“ im Schema (fuer_von): das
# Formular zeigt ein Feld nur bei diesen Typen, die Übersicht zählt es nur unter ihnen.
MERKMALE_ALLE = (
    "bezeichnung",
    "betriebsstatus",
    "baujahr",
    "letzte_sanierung",
    "baukosten",
    "waehrung",
    "oeffnungsstunden",
    "oeffnungsstunden_schule",
    "oeffnungsstunden_verein",
    "flutlicht",
    "leuchtmittel",
    "lux",
    "barrierefrei_erreichbar",
)
MERKMALE: tuple[tuple[tuple[str, ...], tuple[str, ...]], ...] = (
    (
        (
            "Sport-/Turnhalle untermaßig",
            "Einfachsporthalle",
            "Zweifachsporthalle",
            "Dreifachsporthalle",
            "Großsporthalle",
            "Freilufthalle",
            "Sporthalle Sondermaße",
            "Sporthalle (Größe unbekannt)",
        ),
        ("laenge", "breite", "hoehe", "bodenbelag", "felder_je_sportart"),
    ),
    (("Bühne",), ("laenge", "breite", "hoehe", "trennvorhang")),
    (("Squashhalle", "Padelplatz"), ("laenge", "breite", "hoehe", "bodenbelag", "spielfelder")),
    (
        ("Kurs-/Übungsraum", "Kraftraum", "Skateplatz", "Rollsportplatz"),
        ("bodenbelag", "flaeche"),
    ),
    (
        ("Großspielfeld",),
        (
            "laenge",
            "breite",
            "bodenbelag",
            "bewaesserung",
            "felder_je_sportart",
            "kleinfelder_je_sportart",
        ),
    ),
    (
        ("Kleinspielfeld", "Nicht normiertes Spielfeld"),
        ("laenge", "breite", "bodenbelag", "bewaesserung", "felder_je_sportart"),
    ),
    (("Rundlaufbahn", "Kurzstreckenbahn", "Radrennbahn"), ("bodenbelag", "laenge", "bahnen")),
    (("Tennishalle",), ("laenge", "breite", "hoehe", "felder_je_belag")),
    (("Tennisplatz",), ("bodenbelag", "bewaesserung", "felder_je_belag")),
    (
        ("Bogenschießanlage", "Schießstand", "Wurfscheibenanlage"),
        ("schiessstaende_gedeckt", "schiessstaende_offen", "schiessstaende_teilgedeckt"),
    ),
    (("Führ- und Longierplatz", "Sportkindergarten"), ("flaeche",)),
    (
        ("Führ- und Longierhalle", "Stall", "Eissporthalle", "Bootshaus/-halle"),
        ("laenge", "breite", "hoehe"),
    ),
    (("Pferde-Rennbahn", "Eisschnelllaufbahn"), ("laenge", "bahnen")),
    (
        (
            "Pferde-Fahrparcours",
            "Bob-/Rodelbahn",
            "Mountainbikestrecke",
            "BMX-Strecke",
            "Enduro-Strecke",
            "Kartbahn",
            "Motocross-Strecke",
            "Motorsport-Rennstrecke",
            "SuperMoto-Strecke",
        ),
        ("laenge",),
    ),
    (("Reitplatz",), ("bodenbelag", "flaeche", "bewaesserung", "dressurplatz")),
    (
        ("Reithalle", "Radsporthalle", "Rollsporthalle", "Skatehalle"),
        ("laenge", "breite", "hoehe", "bodenbelag"),
    ),
    (
        (
            "Hallenbad",
            "Freibad",
            "Cabriobad",
            "Kombibad",
            "Schulbad",
            "Freizeitbad",
            "Hotelbad",
            "Klinikbad",
        ),
        (
            "becken_bis_25m",
            "becken_25_bis_50m",
            "becken_ueber_50m",
            "nichtschwimmerbecken",
            "kinderbecken",
            "erholungsbecken",
            "lehrbecken",
            "wasserflaeche",
            "wasserflaeche_lehrbecken",
            "bahnlaenge",
            "wasserflaeche_relevant",
            "becken_tiefer_3m",
            "sprungturm",
            "sprungtuerme_3m",
            "sprungtuerme_5m",
            "sprungtuerme_10m",
            "baederleben_id",
        ),
    ),
    (
        ("Naturbad", "Natürliche Badestelle"),
        (
            "wasserflaeche",
            "nichtschwimmerbecken",
            "kinderbecken",
            "bahnlaenge",
            "wasserflaeche_relevant",
            "becken_tiefer_3m",
            "sprungturm",
            "sprungtuerme_3m",
            "sprungtuerme_5m",
            "sprungtuerme_10m",
            "baederleben_id",
        ),
    ),
    (("Golfplatz",), ("loecher",)),
    (("Bahnengolf", "Bowlingbahn", "Kegelbahn"), ("bahnen",)),
    (
        ("Eissportanlage ungedeckt", "Segelfluggelände", "Sonderlandeplatz", "Sportflugplatz"),
        ("laenge", "breite"),
    ),
    (("Alpine Skianlage",), ("laenge", "lifte")),
    (("Skisprungschanze",), ("laenge", "hoehe")),
    (("Klettersporthalle",), ("laenge", "breite", "hoehe", "boulderwand", "kletterwand")),
    (("Klettersportanlage Outdoor",), ("boulderwand", "kletterwand")),
    (("Sporthafen",), ("wasserflaeche", "flaeche")),
    (("Regattastrecke",), ("wasserflaeche", "flaeche", "bahnen")),
    (("Wildwasseranlage",), ("laenge", "breite", "wasserflaeche")),
    (("Rundrennstrecke (Motorboot)",), ("laenge", "wasserflaeche")),
    (("Bouleanlage",), ("bodenbelag", "bahnen")),
    (("Volleyballfeld",), ("bodenbelag", "bewaesserung", "hoehenverstellbares_netz")),
    (
        (
            "Weit- und Dreisprunganlage",
            "Kugelstoßanlage",
            "Hindernislauf mit Wassergraben",
            "Hochsprunganlage",
            "Stabhochsprunganlage",
            "Diskus- und Hammerwurfanlage",
            "Speerwurfanlage",
            "Ballwand",
            "Polofeld",
            "Springparcours",
            "Geländeparcours",
            "Freestyleanlage",
            "Skilanglauf- und Biathlonanlage",
            "Bewegungsparcours",
            "Calisthenicsanlage",
        ),
        (),
    ),
)


def fuer_von(feld: str) -> list[str] | None:
    """Anlagentypen, für die ein Feld gedacht ist (MERKMALE); None: für alle."""
    if feld in MERKMALE_ALLE:
        return None
    typen = [t for typen_, felder in MERKMALE if feld in felder for t in typen_]
    return list(dict.fromkeys(typen)) or None


# Welche Sportstätten-Felder es nur bei bestimmten Kategorien gibt (wie MERKMALE, aber nach
# Sportstättenkategorie statt Anlagentyp). Felder, die hier nicht stehen, gelten für alle
# Kategorien. „Wettkampfanlage“ (Bauart Typ A/B/C) ist nur am Sportplatz sinnvoll.
KATEGORIE_MERKMALE: tuple[tuple[tuple[str, ...], tuple[str, ...]], ...] = (
    (("Sportplatz",), ("wettkampfanlage",)),
)


def kat_fuer_von(feld: str) -> list[str] | None:
    """Kategorien, für die ein Sportstätten-Feld gedacht ist (KATEGORIE_MERKMALE); None: alle."""
    kats = [k for kats_, felder in KATEGORIE_MERKMALE if feld in felder for k in kats_]
    return list(dict.fromkeys(kats)) or None


# --- Hinweise, die an mehreren Feldern gelten ---

_SANIERUNG_NICHT_VOR_BAUJAHR = h.nicht_vor(
    "baujahr", "Sanierung", "{feld}: {wert} liegt vor dem Baujahr {bezug}"
)
_LEER_OHNE_FLUTLICHT = h.leer_wenn(
    "flutlicht", ["nein"], "Licht", "{feld}: angegeben, aber Flutlicht „{bezug}“"
)
# Öffnungsstunden: leer, wenn die Anlage (oder sonst ihre Sportstätte) stillgelegt ist
_LEER_WENN_GESCHLOSSEN = h.leer_wenn(
    ["betriebsstatus", "../betriebsstatus"],
    list(GESCHLOSSEN),
    "Betriebsstatus",
    "{feld}: angegeben, aber Betriebsstatus „{bezug}“",
)
_IM_VERZEICHNIS = h.im_verzeichnis(
    "Organisation", "{feld}: „{wert}“ steht nicht im Verzeichnis der Organisationen"
)


def _art_wie_verzeichnis(artfeld: str) -> dict:
    """Die Art im Feld `artfeld` passt zur Art der Organisation im Verzeichnis."""
    return h.art_wie_verzeichnis(
        artfeld,
        "Stadt/Gemeinde",
        list(GEMEINDE_EBENEN),
        "Art der Organisation",
        "{artfeld}: „{art}“, im Verzeichnis ist „{name}“ aber „{art_verzeichnis}“",
    )


# Klasse → Feld → Angaben
FELDER: dict[str, dict[str, dict[str, Any]]] = {
    "Sportstaette": {
        "name": {"min_length": 1, "max_length": 200},
        "stillgelegt_seit": {
            "hinweise": [
                h.nur_mit(
                    "betriebsstatus",
                    "Betriebsstatus",
                    "{feld}: angegeben, aber kein Betriebsstatus",
                ),
                h.leer_wenn(
                    "betriebsstatus",
                    list(OFFEN),
                    "Betriebsstatus",
                    "{feld}: angegeben, aber Betriebsstatus „{bezug}“",
                ),
                h.nicht_vor(
                    "baujahr", "Stilllegung", "{feld}: {wert} liegt vor dem Baujahr {bezug}"
                ),
            ]
        },
        "eigentuemer": {
            "max_length": 200,
            "hinweise": [
                _IM_VERZEICHNIS,
                _art_wie_verzeichnis("eigentuemer_typ"),
            ],
        },
        "betreiber": {
            "max_length": 200,
            "hinweise": [
                _IM_VERZEICHNIS,
                _art_wie_verzeichnis("betreiber_typ"),
            ],
        },
        "nutzer": {"hinweise": [_IM_VERZEICHNIS]},
        "letzte_sanierung": {"hinweise": [_SANIERUNG_NICHT_VOR_BAUJAHR]},
    },
    "Sportanlage": {
        "typ": {"min_length": 1, "max_length": 100},
        "bezeichnung": {"max_length": 100},
        "baujahr": {
            "hinweise": [
                h.nicht_vor(
                    "../baujahr",
                    "Baujahr",
                    "{feld}: {wert} liegt vor dem Baujahr der Sportstätte ({bezug})",
                )
            ]
        },
        "letzte_sanierung": {"hinweise": [_SANIERUNG_NICHT_VOR_BAUJAHR]},
        "sportarten": {
            "hinweise": [
                h.enthalten_in(
                    "../sportarten", "Sportarten", "{feld}: {fehlt} fehlt bei der Sportstätte"
                )
            ]
        },
        "wettkampf": {"teil_von": "sportarten"},
        "flaeche": {
            "hinweise": [
                h.etwa_produkt(
                    ["laenge", "breite"],
                    "flaeche_abweichung",
                    "Fläche",
                    "{feld}: {wert} m², Länge × Breite ergibt aber {soll} m²",
                )
            ]
        },
        "baederleben_id": {"max_length": 50},
        "leuchtmittel": {"hinweise": [_LEER_OHNE_FLUTLICHT]},
        "lux": {"hinweise": [_LEER_OHNE_FLUTLICHT]},
        "oeffnungsstunden": {"hinweise": [_LEER_WENN_GESCHLOSSEN]},
        "oeffnungsstunden_schule": {"hinweise": [_LEER_WENN_GESCHLOSSEN]},
        "oeffnungsstunden_verein": {"hinweise": [_LEER_WENN_GESCHLOSSEN]},
        "altersempfehlung": {"max_length": 50},
        "baukosten": {"einheit_aus": "waehrung"},
    },
    "Adresse": {
        "strasse": {
            "max_length": 150,
            "hinweise": [
                h.verdacht(
                    r"\s\d+\s*[a-z]?$",
                    STRASSENNUMMER,
                    "Straße und Hausnummer",
                    "{feld}: „{wert}“ – steht die Hausnummer in der Straße?",
                )
            ],
        },
        "hausnummer": {
            "max_length": 12,
            "hinweise": [
                h.nur_mit(
                    "strasse", "Straße und Hausnummer", "{feld}: angegeben, aber keine Straße"
                )
            ],
        },
        "adresszusatz": {"max_length": 150},
        "plz": {
            "hinweise": [
                h.beginnt_mit("plz", "PLZ", "{feld}: {wert} ist keine Postleitzahl in {land}")
            ]
        },
        "ort": {"max_length": 100},
    },
    "Lage": {
        "lon": {"nachkommastellen": 4},
        "lat": {"nachkommastellen": 4},
    },
    "Energietraeger": {
        "beschreibung": {"max_length": 500},
    },
    "Sanierung": {
        "objekt": {"max_length": 200},
        "kommentar": {"max_length": 1000},
    },
    "Foerderung": {
        "objekt": {"max_length": 200},
        "programm": {"max_length": 300},
    },
    "Sportkomplex": {
        "name": {"min_length": 1, "max_length": 200},
    },
    "Stuetzpunkt": {
        "name": {"min_length": 1, "max_length": 200},
        "traeger": {
            "max_length": 200,
            "hinweise": [
                h.im_verzeichnis(
                    "Träger des Stützpunkts",
                    "{feld}: „{wert}“ steht nicht im Verzeichnis der Organisationen",
                )
            ],
        },
        "anerkannt_von": {"max_length": 200},
        "gueltig_bis": {
            "hinweise": [
                h.nicht_vor_heute("Stützpunkt abgelaufen", "{feld}: Anerkennung endete am {wert}")
            ]
        },
        "sportstaetten": {
            "hinweise": [
                h.nicht_doppelt_ueber(
                    "sportkomplexe",
                    "Stützpunkt doppelt",
                    "{feld}: {wert} gehört schon über den Sportkomplex „{komplex}“ dazu",
                )
            ]
        },
    },
    "Organisation": {
        "name": {"min_length": 1, "max_length": 200},
        "typ": {
            "hinweise": [h.angeben("Organisation ohne Art", "{feld}: Art der Organisation fehlt")]
        },
        "uebergeordnet": {"max_length": 200},
    },
}

# Klasse → Hinweise, die mehrere Felder betreffen
KLASSEN: dict[str, list[dict]] = {
    "Sportanlage": [
        h.passt_zum_typ(
            "typ",
            sorted({t for typen, _ in MERKMALE for t in typen}),
            "Anlagentyp",
            "{feld}: ist befüllt, gehört aber nicht zum Typ „{typ}“",
        )
    ],
    "Sportstaette": [
        h.passt_zur_kategorie(
            "kategorie",
            "Kategorie",
            "{feld}: ist befüllt, gehört aber nicht zur Kategorie „{kategorie}“",
        ),
        h.braucht_anlage(
            "wettkampfanlage",
            ["Wettkampfanlage Typ A", "Wettkampfanlage Typ B", "Wettkampfanlage Typ C"],
            "Rundlaufbahn",
            "Wettkampfanlage",
            "{feld}: „{wert}“ braucht eine Anlage vom Typ „{anlage}“",
        ),
        h.typische_anlage(
            "kategorie",
            linkml.typisch_fuer(),
            "Typische Anlage",
            "anlagen: keine ist typisch für die Kategorie „{kategorie}“",
            "anlagen: keine Sportanlage eingetragen",
        ),
    ],
    "Sportkomplex": [
        h.mindestens_mitglieder(
            "komplex_ab",
            "Sportstätte",
            "Sportstätten",
            "Kleiner Sportkomplex",
            "name: „{name}“ hat {n} – ein Sportkomplex braucht mindestens {mindestens}",
        ),
        h.hoechstens_ausdehnung(
            "komplex_ausdehnung_m",
            "Ausdehnung des Sportkomplexes",
            "lage: Sportstätten von „{name}“ liegen bis zu {weit} m auseinander",
        ),
    ],
}
