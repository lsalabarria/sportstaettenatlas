"""Profil des Atlas für Rheinland-Pfalz (ADR-0009): was der Atlas über die fachliche Definition
(definition.py) hinaus festlegt oder einschränkt. klassen.py legt es über die Klassen.

Ein weiteres Land bekäme ein eigenes Profil; die Definition bliebe dieselbe.
"""

from __future__ import annotations

from typing import Any

# Titel, die im Atlas statt der Titel der Definition gelten (Arten von Organisationen)
ORGANISATIONSTYPEN_TITEL = {
    "Land": "Land Rheinland-Pfalz",
    "Sportverein im Landessportbund": "Sportverein im LSB RLP",
    "Sportverband im Landessportbund": "Sportverband im LSB RLP",
}

# Lage innerhalb des Landes (WGS84, mit Rand)
LAGE_IM_LAND = {"lon": {"ge": 5.8, "le": 9.0}, "lat": {"ge": 48.8, "le": 51.1}}

# Klasse → Feld → Regeln (ge, le, pattern …) und Beschreibung, die hier statt der Definition gelten
FELDER: dict[str, dict[str, dict[str, Any]]] = {
    "Lage": LAGE_IM_LAND,
    "Bezugspunkt": LAGE_IM_LAND,
    "Organisation": {
        "lsb_nummer": {
            "beschreibung": "siebenstellig, nur bei Vereinen im LSB RLP",
            "pattern": r"^\d{7}$",
        }
    },
}

# Kontaktdaten werden nie gespeichert oder veröffentlicht: Werte mit einer E-Mail-Adresse
# (EMAIL_MUSTER, auch im Formular) und Felder bzw. Spalten, deren Name so aussieht (KONTAKT_NAME)
EMAIL_MUSTER = r"[\w.+-]+@[\w-]+(\.[\w-]+)+"
KONTAKT_NAME = r"e-?mail|telefon|telefax|(^|[^a-z])fax([^a-z]|$)|handy|mobilnummer|mobiltelefon|kontakt|ansprechpartner"

# Grenzen und Muster der Prüfungen auf Doppelungen. Sie gelten in bestand/pruefung.py und im Formular
# (schema.json → atlas.pruefung); tests/regeln_faelle.json prüft, dass beide gleich rechnen.
PRUEFUNG: dict[str, Any] = {
    "aehnlich": 0.8,  # Namen mindestens so ähnlich (Dice-Koeffizient der Buchstabenpaare) …
    "nah_m": 60,  # … und höchstens so weit auseinander: wohl dieselbe Sportstätte
    "gleicher_name": 0.99,  # Formular: ab hier „gleicher Name“
    "kategorie_nah_m": 250,  # Formular: gleiche Kategorie so nah – mögliche Doppelung
    "name_nah_m": 3000,  # Formular: ein ähnlicher Name zählt nur so nah
    "komplex_nah_m": 3000,  # Formular: Sportkomplexe in diesem Umkreis zur Auswahl
    # Ort der Adresse ↔ Gemeinde an der Koordinate (Prüfung „Ort“, auch im Formular): VG250 ist
    # generalisiert (1:250 000), Grenzen weichen so weit ab
    "ort_toleranz_m": 250,
    # Rechtsform, zählt beim Vergleich von Organisationen nicht (auf den Namen nach norm_name)
    "rechtsform": r"\b(e ?v|g?gmbh|mbh|ag|kg|ug|gbr)\b",
    # Hinweis-Regeln (hinweise.py): Grenzwerte des Atlas; die Postleitzahlen des Landes ergänzt
    # bestand/pruefung.profil
    "flaeche_abweichung": 0.25,  # Fläche gegenüber Länge × Breite höchstens 25 % daneben
    "komplex_ab": 2,  # so viele Sportstätten braucht ein Sportkomplex mindestens
    "komplex_ausdehnung_m": 1000,  # Sportstätten eines Komplexes höchstens so weit auseinander
    # Datenabgleich: ein Befund gilt für die Sportstätte der Quelle, die höchstens so weit von
    # seinem Bezugspunkt liegt; ebenso gilt eine Sportstätte der Quelle beim nächsten Lauf als
    # dieselbe (sonst neu)
    "quelle_m": 100,
    # Datenabgleich Schulen: so weit darf die nächste Sportstätte von der Schule entfernt sein
    "schule_m": 500,
}

# Beispiele je Klasse (model_config, json_schema_extra.examples), aus Rheinland-Pfalz
BEISPIELE: dict[str, list[dict[str, Any]]] = {
    "Sportanlage": [
        {
            "id": "17abb3c4-7493-5549-a6ca-f432ef00fba3",
            "typ": "Großspielfeld",
            "bezeichnung": "Kunstrasen B",
            "betriebsstatus": "in Betrieb",
            "baujahr": 1998,
            "sportarten": ["Fußball"],
            "wettkampf": ["Fußball"],
            "laenge": 105,
            "breite": 68,
            "bodenbelag": "Kunstrasen",
            "flutlicht": "ja",
            "baukosten": 1200000,
            "waehrung": "DM",
        }
    ],
    "Sportstaette": [
        {
            "id": "9c24bfa6-71c1-4164-b226-061f0a139997",
            "name": "Sportplatz Musterdorf",
            "kategorie": "Sportplatz",
            "adresse": {"strasse": "Am Weg", "hausnummer": "1", "plz": "56068", "ort": "Koblenz"},
            "lage": {"lon": 7.5938, "lat": 50.3512},
            "betreiber": "TuS Musterdorf e.V.",
            "betreiber_typ": "Sportverein im LSB RLP",
            "sportarten": ["Fußball", "Leichtathletik"],
        }
    ],
    "Sportkomplex": [
        {
            "id": "b1f3e6a2-4c8d-4e1f-9a7b-2d5c0e8f1a36",
            "name": "Sportzentrum Musterdorf",
            "adresse": {"strasse": "Am Weg", "plz": "56068", "ort": "Koblenz"},
            "lage": {"lon": 7.5941, "lat": 50.3515},
        }
    ],
    "Stuetzpunkt": [
        {
            "id": "c4d2a7e1-5b3f-4a9c-8e6d-1f0b2c3d4e5f",
            "name": "Bundesstützpunkt Leichtathletik Musterdorf",
            "art": "Bundesstützpunkt",
            "sportarten": ["Leichtathletik"],
            "traeger": "TuS Musterdorf e.V.",
            "anerkannt_von": "BMI und DOSB",
            "gueltig_ab": "2025-01-01",
            "gueltig_bis": "2028-12-31",
            "quelle": "https://www.example.org/bundesstuetzpunkte",
            "sportstaetten": ["9c24bfa6-3d2e-4b8f-a1c7-5e6f7a8b9c0d"],
        }
    ],
    "Organisation": [
        {
            "id": "3f0c2a8e-5b1d-4e57-9a0c-6d2e1b7f4a90",
            "name": "TuS Musterdorf e.V.",
            "typ": "Sportverein im LSB RLP",
            "website": "https://tus-musterdorf.example",
            "weitere_namen": ["TuS Musterdorf", "Turn- und Sportverein Musterdorf"],
        }
    ],
    "Energietraeger": [{"bereich": "Heizung", "art": "Erdgas", "einbaujahr": 2012}],
    "Verbrauch": [{"art": "Strom", "menge": 48000, "einheit": "kWh", "jahr": 2024}],
    # Sanierung und Förderung: die erste an der Sportstätte, die zweite an einer Sportanlage
    "Sanierung": [
        {
            "objekt": "Umkleidegebäude",
            "kosten": 250000,
            "jahr": 2015,
            "kommentar": "Dach gedämmt, Duschen erneuert",
        },
        {"objekt": "Kunstrasen", "kosten": 380000, "jahr": 2021, "kommentar": "Belag erneuert"},
    ],
    "Foerderung": [
        {"objekt": "Umkleidegebäude", "hoehe": 100000, "jahr": 2015, "programm": "Landesförderung"},
        {"objekt": "Kunstrasen", "hoehe": 150000, "jahr": 2021, "programm": "Landesförderung"},
    ],
}
