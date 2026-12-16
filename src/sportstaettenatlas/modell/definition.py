"""Fachliche Definition des Datenmodells: Klassen, Felder, Auswahllisten und Regeln (ADR-0009).

Diese Schicht soll eines Tages nach openCode (dsa-definition); sie enthält deshalb nichts, was nur
der Atlas festlegt. Das steht in
  profil.py       Profil des Atlas für Rheinland-Pfalz (Lage im Land, Arten von Organisationen,
                  LSB-Nummer, Grenzwerte der Prüfungen, Beispiele)
  darstellung.py  Abschnitte und Eingaben im Formular, Übersicht, Ablage
  vorschlag.py    Vorschlag aus dem Formular, Löschgründe, Datenquellen des Abgleichs
klassen.py setzt alles zusammen; der übrige Code liest nur dort (über `modell`).

Angaben je Feld (json_schema_extra, landen im Schema):
  einheit     wird hinter Zahlen angezeigt (z. B. m²); einheit_aus: aus einem anderen Feld
              (Baukosten → Währung)
  (fuer       steht nicht am Feld: folgt aus MERKMALE, siehe fuer_von)
Regeln zwischen Feldern (prüft Basis, das Formular ebenso):
  braucht     dieses Feld braucht das genannte (Baukosten → Währung)
  teil_von    Werte müssen auch im genannten Feld stehen (Wettkampfeignung → Sportarten)
  nachkommastellen  Zahl braucht mindestens so viele (Koordinaten: 4, etwa 10 m)
Hinweise (machen den Datensatz nicht ungültig; regelverstoesse.csv und das Formular melden sie):
  hinweise    Liste von Regeln aus hinweise.py, am Feld oder an der Klasse (model_config)
"""

from __future__ import annotations

from datetime import date
from enum import Enum
from functools import cache
from typing import Annotated, Any, cast

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic.fields import FieldInfo

from ..hilfen import leer as _leer
from . import hinweise as h

# --- Auswahllisten ----------------------------------------------------------------------

KATEGORIEN = (
    "Sportplatz",
    "Sporthalle",
    "Tennissportstätte",
    "Öffentlicher Sport- und Bewegungsraum",
    "Reitsportstätte",
    "Schwimmsportstätte",
    "Schießsportstätte",
    "Fitnessstudio",
    "Golfsportstätte",
    "Roll- und Skatesportstätte",
    "Sportgelegenheiten in sonstigen Gebäuden",
    "Radsportstätte",
    "Flugsportstätte",
    "Wintersportstätte",
    "Wassersportstätte",
    "Klettersportstätte",
    "Motorsportstätte",
    "Eissportstätte",
    "Leistungsstützpunkt",
    "Segelsportstätte",
)
BETRIEBSSTATUS = (
    "in Betrieb",
    "vorübergehend geschlossen",
    "stillgelegt/geschlossen",
    "im Bau",
    "in Planung",
)
# Arten von Stützpunkten, je Ebene (Übersicht und Filter der Webseite zählen nach Ebene)
STUETZPUNKTARTEN = {
    "Olympiastützpunkt": "Olympia",
    "Bundesstützpunkt": "Bund",
    "Bundesstützpunkt Nachwuchs": "Bund",
    "Bundesstützpunkt Para Sport": "Bund",
    "Landesleistungszentrum": "Land",
    "Landesstützpunkt": "Land",
}

# Arten von Organisationen und ihre Art auf der Karte (Kommune, Verein, sonstige). Das Profil
# kann Titel für das Land festlegen (profil.ORGANISATIONSTYPEN_TITEL, z. B. „Sportverein im LSB
# RLP“); im Atlas gelten dann diese.
ORGANISATIONSTYPEN = {
    "Bund": "sonstige",
    "Land": "sonstige",
    "Landkreis": "Kommune",
    "Kreisfreie Stadt": "Kommune",
    "Verbandsgemeinde": "Kommune",
    "Verbandsfreie Gemeinde": "Kommune",
    "Verbandsangehörige Stadt": "Kommune",
    "Ortsgemeinde": "Kommune",
    "Stadt/Gemeinde": "Kommune",
    "Kommunales Unternehmen": "Kommune",
    "Zweckverband": "Kommune",
    "Sportverein im Landessportbund": "Verein",
    "Sonstiger Sportverein": "Verein",
    "Sportverband im Landessportbund": "sonstige",
    "Sonstiger Sportverband": "sonstige",
    "Privatwirtschaftlich/kommerziell": "sonstige",
    "Sonstige": "sonstige",
}
WAEHRUNGEN = ("€", "DM", "DDR-Mark", "RM")
FASSADEN = (
    "Klinker",
    "Vorhangfassade",
    "Putz",
    "Sichtbeton",
    "Glas",
    "Wärmedämmverbundsystem",
    "Holz",
    "Mauerwerk mit Anstrich",
    "Sonstiges",
    "nicht zutreffend",
)
WETTKAMPFANLAGEN = (
    "keine Wettkampfanlage",
    "Wettkampfanlage Typ A",
    "Wettkampfanlage Typ B",
    "Wettkampfanlage Typ C",
)
FUNKTIONSRAEUME = (
    "Umkleide- und Sanitärräume - Sporttreibende",
    "Umkleide- und Sanitärräume - Personal",
    "Sanitärräume - Publikum",
    "Erste-Hilfe-Räume",
    "Büro- und Verwaltungsräume",
    "Material- und Lagerräume",
    "Geräteräume",
    "Technikräume",
    "Schulungs- / Seminarraum",
    "Gastronomie",
    "Sauna",
)
ENERGIEBEREICHE = ("Heizung", "Warmwasser", "Strom")
ENERGIETRAEGER = (
    "Erdgas",
    "Flüssiggas",
    "Heizöl",
    "Holz/Pellets/Hackschnitzel",
    "Fernwärme",
    "Umweltwärme (Wärmepumpe)",
    "Solarthermie",
    "Strom (z.B. Nachtspeicherofen, Konvektoren etc.)",
    "Strom (z.B. Durchlauferhitzer, Boiler)",
    "Betrieb über Heizanlage",
    "Photovoltaik-Anlage",
    "Windkraftanlage",
    "Sonstige",
)
VERBRAUCHSARTEN = (
    "Erdgas",
    "Fernwärme",
    "Flüssiggas",
    "Heizöl",
    "Holz/Pellets/Hackschnitzel",
    "Strom",
)
EINHEITEN = ("kWh", "Liter", "m³", "Festmeter", "Tonnen", "Schüttraummeter")
BODENBELAEGE = (
    "Sportparkett",
    "Rasen",
    "Kunstrasen",
    "Hartplatz/Tenne",
    "Beton",
    "Sand",
    "Kunststoff",
    "Teppich",
    "Granulat",
    "Linoleum",
    "Sonstiges",
)
SPIELFELDER = (
    "Fußball",
    "Handball",
    "Basketball",
    "Volleyball",
    "Beachvolleyball",
    "Badminton",
    "Futsal",
    "Funino",
    "Hallenhockey",
    "Feldhockey",
    "Faustball",
    "American Football",
    "Rugby",
    "Baseball",
    "Softball",
    "Cricket",
    "Streetball",
    "Sonstige",
)
KLEINFELDER = ("Fußball", "Hockey", "Basketball", "Streetball", "Sonstige")
LEUCHTMITTEL = ("LED", "Leuchtröhren", "Sonstige")
LUXWERTE = (100, 150, 200, 300, 500, 750, 1000)


def _auswahl(name: str, werte, typ=str) -> type[Enum]:
    """Auswahlliste als Enum: im Diagramm und im Modell einmal benannt statt bei jedem Feld
    ausgeschrieben. Die Werte bleiben Text bzw. Zahlen (schema löst sie im Schema wieder auf)."""
    return cast(type[Enum], Enum(name, [(f"w{i}", w) for i, w in enumerate(werte)], type=typ))


Kategorie = _auswahl("Kategorie", KATEGORIEN)
Betriebsstatus = _auswahl("Betriebsstatus", BETRIEBSSTATUS)
Organisationstyp = _auswahl("Organisationstyp", ORGANISATIONSTYPEN)
Stuetzpunktart = _auswahl("Stuetzpunktart", STUETZPUNKTARTEN)
Fassade = _auswahl("Fassade", FASSADEN)
Wettkampfanlage = _auswahl("Wettkampfanlage", WETTKAMPFANLAGEN)
Funktionsraum = _auswahl("Funktionsraum", FUNKTIONSRAEUME)
Energiebereich = _auswahl("Energiebereich", ENERGIEBEREICHE)
Energietraegerart = _auswahl("Energietraegerart", ENERGIETRAEGER)
Verbrauchsart = _auswahl("Verbrauchsart", VERBRAUCHSARTEN)
Einheit = _auswahl("Einheit", EINHEITEN)
JaNein = _auswahl("JaNein", ("ja", "nein"))
Waehrung = _auswahl("Waehrung", WAEHRUNGEN)
Bodenbelag = _auswahl("Bodenbelag", BODENBELAEGE)
Spielfeldart = _auswahl("Spielfeldart", SPIELFELDER)
Kleinfeldart = _auswahl("Kleinfeldart", KLEINFELDER)
Leuchtmittel = _auswahl("Leuchtmittel", LEUCHTMITTEL)
Luxwert = _auswahl("Luxwert", LUXWERTE, int)
AUSWAHL: tuple[type[Enum], ...] = (
    Kategorie,
    Betriebsstatus,
    Organisationstyp,
    Stuetzpunktart,
    Fassade,
    Wettkampfanlage,
    Funktionsraum,
    Energiebereich,
    Energietraegerart,
    Verbrauchsart,
    Einheit,
    JaNein,
    Waehrung,
    Bodenbelag,
    Spielfeldart,
    Kleinfeldart,
    Leuchtmittel,
    Luxwert,
)
Anzahl = Annotated[int, Field(ge=0, le=10_000)]


class _Jahr:
    """Kennzeichen des Typs Jahr (eine ganze Zahl, die ein Kalenderjahr ist)."""

    def __repr__(self) -> str:
        return "Jahr"


# Ein Kalenderjahr (Baujahr, Sanierungsjahr …); die Grenzen stehen am Feld
JAHR = _Jahr()
Jahr = Annotated[int, JAHR]

UUID_MUSTER = r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"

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
# Meldungen der Regeln zwischen Feldern (zwischen_feldern; im Formular webseite/app/daten/schema.js). {feld}
# ist in Python der Name des Feldes (die Regelverstöße zählen danach), im Formular sein Titel.
MELDUNGEN = {
    "braucht": "{feld}: nötig, wenn {wenn} angegeben ist",
    "nachkommastellen": "{feld}: mindestens {n} Nachkommastellen ({wert} ist zu ungenau)",
    "teil_von": "{feld}: {fehlt} fehlt unter {unter}",
}


def _field(titel: str, beschreibung: str | None = None, pflicht: bool = False, **angaben):
    """Feld mit Beschriftung; Regeln (ge, le, pattern …), Vorgabe und Angaben für die Webseite."""
    regeln = {
        k: angaben.pop(k)
        for k in ("ge", "le", "pattern", "min_length", "max_length", "default", "default_factory")
        if k in angaben
    }
    if pflicht:
        regeln["default"] = ...
    elif "default_factory" not in regeln:
        regeln.setdefault("default", None)
    return Field(title=titel, description=beschreibung, json_schema_extra=angaben or None, **regeln)


class Basis(BaseModel):
    """Gemeinsame Einstellungen und die Regeln zwischen Feldern (Angaben braucht, teil_von)."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, use_enum_values=True)

    @model_validator(mode="after")
    def _regeln_zwischen_feldern(self):
        werte = {name: getattr(self, name) for name in type(self).model_fields}
        if fehler := zwischen_feldern(type(self), werte):
            raise ValueError("; ".join(m for _, _, m in fehler))
        return self


def feld_angaben(feld: FieldInfo) -> dict[str, Any]:
    """Die Angaben eines Feldes (json_schema_extra aus _field) – immer ein dict."""
    extra = feld.json_schema_extra
    return extra if isinstance(extra, dict) else {}


def beispiel(modell: type[BaseModel]) -> dict[str, Any]:
    """Das erste Beispiel aus model_config (json_schema_extra.examples)."""
    extra = modell.model_config.get("json_schema_extra")
    beispiele = extra.get("examples") if isinstance(extra, dict) else None
    erstes = beispiele[0] if isinstance(beispiele, list) and beispiele else None
    return dict(erstes) if isinstance(erstes, dict) else {}


@cache
def _zwischen_plan(
    modell: type[BaseModel],
) -> tuple[tuple[str, str | None, str | None, int | None, str | None, str | None], ...]:
    """Je Modelltyp einmal: pro Feld (Name, Titel, braucht, nachkommastellen, teil_von,
    Titel des teil_von-Feldes) – die wertunabhängigen Angaben für zwischen_feldern."""
    felder = modell.model_fields
    plan = []
    for name, feld in felder.items():
        extra = feld_angaben(feld)
        teil_von = extra.get("teil_von")
        plan.append(
            (
                name,
                feld.title,
                extra.get("braucht"),
                extra.get("nachkommastellen"),
                teil_von,
                felder[teil_von].title if teil_von else None,
            )
        )
    return tuple(plan)


def zwischen_feldern(modell: type[BaseModel], werte: dict) -> list[tuple[str, str, str]]:
    """Regeln zwischen Feldern (Angaben braucht, nachkommastellen, teil_von) für die Werte eines
    Objekts → [(Regel, Feld, Meldung)]. Dieselbe Rechnung wie regelFunde in webseite/app/daten/schema.js."""
    out = []
    for name, titel, braucht, nachkommastellen, teil_von, teil_von_titel in _zwischen_plan(modell):
        wert = werte.get(name)
        if braucht and not _leer(wert) and _leer(werte.get(braucht)):
            out.append(("braucht", braucht, MELDUNGEN["braucht"].format(feld=braucht, wenn=titel)))
        zahl = isinstance(wert, (int, float)) and not isinstance(wert, bool)
        if nachkommastellen and zahl and len(repr(wert).partition(".")[2]) < nachkommastellen:
            m = MELDUNGEN["nachkommastellen"].format(feld=name, n=nachkommastellen, wert=wert)
            out.append(("nachkommastellen", name, m))
        if teil_von and isinstance(wert, list) and wert:
            alle = werte.get(teil_von) or []
            if fehlt := [w for w in wert if w not in alle]:
                m = MELDUNGEN["teil_von"].format(
                    feld=name, fehlt=", ".join(map(str, fehlt)), unter=teil_von_titel
                )
                out.append(("teil_von", name, m))
    return out


# --- Datenbestand -----------------------------------------------------------------------


class Adresse(Basis):
    strasse: str | None = _field(
        "Straße",
        max_length=150,
        hinweise=[
            h.verdacht(
                r"\s\d+\s*[a-z]?$",
                STRASSENNUMMER,
                "Straße und Hausnummer",
                "{feld}: „{wert}“ – steht die Hausnummer in der Straße?",
            )
        ],
    )
    hausnummer: str | None = _field(
        "Hausnummer",
        "z. B. 12, 12a oder 2-4",
        max_length=12,
        hinweise=[
            h.nur_mit("strasse", "Straße und Hausnummer", "{feld}: angegeben, aber keine Straße")
        ],
        pattern=r"^\d+\s?[a-zA-Z]?(\s?[-/]\s?\d+\s?[a-zA-Z]?)?$",
    )
    adresszusatz: str | None = _field(
        "Adresszusatz",
        "z. B. Eingang Schulhof",
        max_length=150,
    )
    plz: str | None = _field(
        "PLZ",
        "fünf Ziffern",
        pattern=r"^\d{5}$",
        hinweise=[h.beginnt_mit("plz", "PLZ", "{feld}: {wert} ist keine Postleitzahl in {land}")],
    )
    ort: str | None = _field("Ort", max_length=100)


class Lage(Basis):
    """Immer WGS84 (EPSG:4326), Grad mit Dezimalstellen."""

    lon: float = _field("Längengrad", "WGS84", pflicht=True, ge=-180, le=180, nachkommastellen=4)
    lat: float = _field("Breitengrad", "WGS84", pflicht=True, ge=-90, le=90, nachkommastellen=4)


class Bezugspunkt(Basis):
    """Punkt eines Eintrags einer Datenquelle (WGS84) – ohne Mindestzahl an Nachkommastellen,
    er kommt aus der Quelle."""

    lon: float = _field("Längengrad", "WGS84", pflicht=True, ge=-180, le=180)
    lat: float = _field("Breitengrad", "WGS84", pflicht=True, ge=-90, le=90)


# Typen der Sportanlagen in Gruppen: Gruppe → (Titel, Typen). Die Reihenfolge zählt (Filter der
# Karte, Übersicht). Ein Typ, der hier fehlt, ist erlaubt (Sportanlage.typ ist Text).
ANLAGENGRUPPEN: dict[str, tuple[str, tuple[str, ...]]] = {
    "spielfeld": (
        "Spielfelder",
        (
            "Großspielfeld",
            "Kleinspielfeld",
            "Nicht normiertes Spielfeld",
            "Volleyballfeld",
            "Beachvolleyballfeld",
            "Rollsportplatz",
        ),
    ),
    "tennis": ("Tennis", ("Tennisplatz", "Tennishalle", "Ballwand", "Paddleplatz")),
    "halle": (
        "Hallen und Räume",
        (
            "Sporthalle (Größe unbekannt)",
            "Sport-/Turnhalle",
            "Sport-/Turnhalle untermaßig",
            "Einfachsporthalle",
            "Zweifachsporthalle",
            "Dreifachsporthalle",
            "Großsporthalle",
            "Sporthalle Sondermaße",
            "Freilufthalle",
            "Übungsraum",
            "Kurs-/Übungsraum",
            "Kraftraum",
            "Squashhalle",
        ),
    ),
    "leichtathletik": (
        "Leichtathletik",
        (
            "Rundlaufbahn",
            "Kurzstreckenbahn",
            "Weit- und Dreisprunganlage",
            "Hochsprunganlage",
            "Stabhochsprunganlage",
            "Kugelstoßanlage",
            "Speerwurfanlage",
            "Diskus- und Hammerwurfanlage",
            "Hindernislauf mit Wassergraben",
        ),
    ),
    "bad": ("Bäder", ("Freibad", "Hallenbad", "Naturbad", "Kombibad", "Cabriobad")),
    "reiten": (
        "Reiten",
        (
            "Reitplatz",
            "Reithalle",
            "Springparcours",
            "Geländeparcours",
            "Führ- und Longierplatz",
            "Führ- und Longierhalle",
            "Polofeld",
        ),
    ),
    "schiessen": ("Schießen", ("Schießstand", "Bogenschießanlage", "Wurfscheibenanlage")),
    "freizeit": (
        "Freizeit und Bewegung",
        (
            "Bouleanlage",
            "Skateplatz",
            "Skatehalle",
            "Bahnengolf",
            "Calisthenicsanlage",
            "Bewegungsparcours",
            "Klettersportanlage Outdoor",
            "Klettersporthalle",
            "Freestyleanlage",
            "Rollsporthalle",
            "Tischtennistisch",
            "Spielplatz",
        ),
    ),
    "rad_motor": (
        "Rad- und Motorsport",
        (
            "Mountainbikestrecke",
            "BMX-Strecke",
            "Radrennbahn",
            "Rennbahn",
            "Motocross-Strecke",
            "Kartbahn",
            "Motorsport-Rennstrecke",
            "Enduro-Strecke",
            "SuperMoto-Strecke",
            "Radsporthalle",
            "Fahrparcours",
        ),
    ),
    "wasser": (
        "Wassersport",
        (
            "Regattastrecke",
            "Rudersportanlage",
            "Sporthafen",
            "Wildwasseranlage",
            "Rundrennstrecke (Motorboot)",
        ),
    ),
    "winter": (
        "Eis- und Wintersport",
        (
            "Eissporthalle",
            "Eissportanlage ungedeckt",
            "Skilanglauf- und Biathlonanlage",
            "Alpine Skianlage",
            "Skisprungschanze",
            "Eisschnelllaufbahn",
            "Bob-/Rodelbahn",
        ),
    ),
    "luft": ("Luftsport", ("Sportflugplatz", "Segelfluggelände", "Sonderlandeplatz")),
    "neben": (
        "Nebenräume und Zubehör",
        ("Geräteraum", "Gerätebereich", "Stall", "Bootshaus/-halle", "Bühne"),
    ),
    "weitere": (
        "Weitere",
        ("Golfplatz", "Kegelbahn", "Bowlingbahn", "Sportkindergarten", "sonstige Sportanlage"),
    ),
}
ANLAGENGRUPPE_VON = {t: g for g, (_, typen) in ANLAGENGRUPPEN.items() for t in typen}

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
    (("Squashhalle", "Paddleplatz"), ("laenge", "breite", "hoehe", "bodenbelag", "spielfelder")),
    (
        ("Kurs-/Übungsraum", "Gerätebereich", "Skateplatz", "Rollsportplatz"),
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
    (("Rennbahn", "Eisschnelllaufbahn"), ("laenge", "bahnen")),
    (
        (
            "Fahrparcours",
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
        ("Hallenbad", "Freibad", "Cabriobad", "Kombibad"),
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
        ("Naturbad",),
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


class Energietraeger(Basis):
    """Ein Energieträger einer Sportstätte, z. B. Erdgas für die Heizung."""

    bereich: Energiebereich | None = _field("Bereich", "Heizung, Warmwasser oder Strom")
    art: Energietraegerart = _field("Art", pflicht=True)
    einbaujahr: Jahr | None = _field("Einbaujahr", ge=1800, le=2100)
    beschreibung: str | None = _field("Beschreibung", max_length=500)


class Verbrauch(Basis):
    """Ein Jahresverbrauch einer Sportstätte (Menge und Einheit)."""

    art: Verbrauchsart = _field("Art", pflicht=True)
    menge: float = _field("Menge", pflicht=True, ge=0)
    einheit: Einheit | None = _field("Einheit")
    jahr: Jahr | None = _field("Jahr", ge=1990, le=2100)


class Sanierung(Basis):
    """Eine Sanierung (Sportstätte oder Sportanlage)."""

    objekt: str | None = _field(
        "Objekt der Sanierung", "was saniert wurde, z. B. „Dach der Halle“", max_length=200
    )
    kosten: float | None = _field("Sanierungskosten", "in Euro", ge=0, einheit="€")
    jahr: Jahr | None = _field("Sanierungsjahr", ge=1800, le=2100)
    kommentar: str | None = _field("Kommentar", "was wurde saniert", max_length=1000)


class Foerderung(Basis):
    """Eine Förderung (Sportstätte oder Sportanlage)."""

    objekt: str | None = _field(
        "Objekt der Förderung", "was gefördert wurde, z. B. „Kunstrasenplatz“", max_length=200
    )
    hoehe: float | None = _field("Förderhöhe", "in Euro", ge=0, einheit="€")
    jahr: Jahr | None = _field("Förderjahr", ge=1800, le=2100)
    programm: str | None = _field("Förderprogramm", max_length=300)


class Sportanlage(Basis):
    """Eine Einheit einer Sportstätte, z. B. ein Großspielfeld, eine Halle oder ein Becken.
    Zu welcher Sportstätte sie gehört, sagt der Ordner, in dem ihre Datei liegt."""

    model_config = ConfigDict(
        json_schema_extra={
            "hinweise": [
                h.passt_zum_typ(
                    "typ",
                    sorted({t for typen, _ in MERKMALE for t in typen}),
                    "Anlagentyp",
                    "{feld}: ist befüllt, gehört aber nicht zum Typ „{typ}“",
                )
            ],
        }
    )

    id: str | None = _field(
        "ID",
        "UUID, zugleich der Dateiname (in der Datei Pflicht)",
    )
    # Sportanlage
    typ: str = _field(
        "Typ",
        "einheitlicher Typ einer Sportanlage (ANLAGENGRUPPEN), z. B. „Großspielfeld“",
        pflicht=True,
        min_length=1,
        max_length=100,
    )
    bezeichnung: str | None = _field(
        "Name",
        "eigener Name der Anlage, z. B. „Halle 1“, „Kunstrasen B“",
        max_length=100,
    )
    betriebsstatus: Betriebsstatus | None = _field("Betriebsstatus")
    baujahr: Jahr | None = _field(
        "Baujahr",
        ge=1800,
        le=2100,
        hinweise=[
            h.nicht_vor(
                "../baujahr",
                "Baujahr",
                "{feld}: {wert} liegt vor dem Baujahr der Sportstätte ({bezug})",
            )
        ],
    )
    letzte_sanierung: Jahr | None = _field(
        "Letzte Sanierung",
        "Jahr",
        ge=1800,
        le=2100,
        hinweise=[
            h.nicht_vor("baujahr", "Sanierung", "{feld}: {wert} liegt vor dem Baujahr {bezug}")
        ],
    )
    # Sportarten
    sportarten: list[str] = _field(
        "Sportarten",
        default_factory=list,
        hinweise=[
            h.enthalten_in(
                "../sportarten", "Sportarten", "{feld}: {fehlt} fehlt bei der Sportstätte"
            )
        ],
    )
    wettkampf: list[str] = _field(
        "Wettkampfeignung",
        "Sportarten, für die die Anlage wettkampfgeeignet ist (müssen unter Sportarten stehen)",
        default_factory=list,
        teil_von="sportarten",
    )
    # Maße
    laenge: float | None = _field("Länge", "der Sportfläche", einheit="m", ge=0)
    breite: float | None = _field("Breite", "der Sportfläche", einheit="m", ge=0)
    hoehe: float | None = _field("Höhe", "lichte Höhe der Halle", einheit="m", ge=0)
    flaeche: float | None = _field(
        "Fläche",
        "nutzbare Sportfläche, wenn nicht Länge × Breite (z. B. Reitplatz)",
        einheit="m²",
        hinweise=[
            h.etwa_produkt(
                ["laenge", "breite"],
                "flaeche_abweichung",
                "Fläche",
                "{feld}: {wert} m², Länge × Breite ergibt aber {soll} m²",
            )
        ],
        ge=0,
    )
    bahnlaenge: float | None = _field("Bahnlänge", einheit="m", ge=0)
    bahnen: int | None = _field(
        "Bahnen", "Zahl der Lauf-, Schwimm-, Kegel- oder Schießbahnen", ge=0
    )
    # Belag und Felder
    bodenbelag: Bodenbelag | None = _field("Bodenbelag")
    felder_je_belag: dict[Bodenbelag, Anzahl] = _field(
        "Felder je Belag",
        "z. B. Tennisplätze: 3 Sand, 1 Kunstrasen",
        default_factory=dict,
    )
    spielfelder: int | None = _field("Spielfelder", "Zahl, wenn nicht nach Sportart bekannt", ge=0)
    felder_je_sportart: dict[Spielfeldart, Anzahl] = _field(
        "Spielfelder je Sportart",
        "markierte Felder, z. B. 3 Badminton, 1 Handball",
        default_factory=dict,
    )
    kleinfelder_je_sportart: dict[Kleinfeldart, Anzahl] = _field(
        "Kleinfelder je Sportart",
        default_factory=dict,
    )
    loecher: int | None = _field("Löcher", "Golf, Bahnengolf", ge=0)
    # Becken
    wasserflaeche: float | None = _field("Wasserfläche", "gesamt", einheit="m²", ge=0)
    wasserflaeche_relevant: float | None = _field(
        "Relevante Wasserfläche", "ohne Kaltwassertret-, Warmsprudelbecken usw.", einheit="m²", ge=0
    )
    wasserflaeche_lehrbecken: float | None = _field(
        "Wasserfläche Lern- und Kursbecken", einheit="m²", ge=0
    )
    becken_bis_25m: int | None = _field("Becken bis 25 m", ge=0)
    becken_25_bis_50m: int | None = _field("Becken 25 bis 50 m", ge=0)
    becken_ueber_50m: int | None = _field("Becken über 50 m", ge=0)
    becken_tiefer_3m: int | None = _field("Becken tiefer als 3 m", ge=0)
    nichtschwimmerbecken: int | None = _field("Nichtschwimmerbecken", ge=0)
    lehrbecken: int | None = _field("Lehrbecken", ge=0)
    kinderbecken: int | None = _field("Kinderbecken", ge=0)
    erholungsbecken: int | None = _field("Erholungsbecken", ge=0)
    sprungturm: JaNein | None = _field("Sprungturm", "mindestens einer")
    sprungtuerme_3m: int | None = _field("Sprungtürme 3 m", ge=0)
    sprungtuerme_5m: int | None = _field("Sprungtürme 5 m", ge=0)
    sprungtuerme_10m: int | None = _field("Sprungtürme 10 m", ge=0)
    baederleben_id: str | None = _field(
        "ID bei baederleben.de",
        max_length=50,
    )
    # Ausstattung
    trennvorhang: JaNein | None = _field("Trennvorhang", "zur Hallenteilung oder für eine Bühne")
    bewaesserung: JaNein | None = _field("Bewässerung")
    hoehenverstellbares_netz: JaNein | None = _field("Höhenverstellbares Netz")
    kletterwand: JaNein | None = _field("Kletterwand")
    boulderwand: JaNein | None = _field("Boulderwand")
    dressurplatz: JaNein | None = _field("Dressurplatz")
    springplatz: JaNein | None = _field("Springplatz")
    schiessstaende_gedeckt: int | None = _field("Schießstände gedeckt", ge=0)
    schiessstaende_teilgedeckt: int | None = _field("Schießstände teilgedeckt", ge=0)
    schiessstaende_offen: int | None = _field("Schießstände offen", ge=0)
    lifte: int | None = _field("Lifte", ge=0)
    spielgeraete: int | None = _field("Spielgeräte", ge=0)
    ausstattung: list[str] = _field(
        "Weitere Ausstattung",
        "z. B. Umkleiden, Anzeigetafel",
        default_factory=list,
    )
    # Licht
    flutlicht: JaNein | None = _field("Flutlicht")
    leuchtmittel: Leuchtmittel | None = _field(
        "Leuchtmittel",
        hinweise=[
            h.leer_wenn(
                "flutlicht", ["nein"], "Licht", "{feld}: angegeben, aber Flutlicht „{bezug}“"
            )
        ],
    )
    lux: Luxwert | None = _field(
        "Beleuchtungsstärke",
        einheit="lx",
        hinweise=[
            h.leer_wenn(
                "flutlicht", ["nein"], "Licht", "{feld}: angegeben, aber Flutlicht „{bezug}“"
            )
        ],
    )
    # Nutzung
    oeffnungsstunden: int | None = _field(
        "Öffnungsstunden",
        "im Jahr, insgesamt",
        le=8784,
        einheit="h",
        hinweise=[
            h.leer_wenn(
                ["betriebsstatus", "../betriebsstatus"],
                list(GESCHLOSSEN),
                "Betriebsstatus",
                "{feld}: angegeben, aber Betriebsstatus „{bezug}“",
            )
        ],
        ge=0,
    )
    oeffnungsstunden_schule: int | None = _field(
        "davon Schulsport",
        "Stunden im Jahr",
        le=8784,
        einheit="h",
        hinweise=[
            h.leer_wenn(
                ["betriebsstatus", "../betriebsstatus"],
                list(GESCHLOSSEN),
                "Betriebsstatus",
                "{feld}: angegeben, aber Betriebsstatus „{bezug}“",
            )
        ],
        ge=0,
    )
    oeffnungsstunden_verein: int | None = _field(
        "davon Vereine",
        "Stunden im Jahr",
        le=8784,
        einheit="h",
        hinweise=[
            h.leer_wenn(
                ["betriebsstatus", "../betriebsstatus"],
                list(GESCHLOSSEN),
                "Betriebsstatus",
                "{feld}: angegeben, aber Betriebsstatus „{bezug}“",
            )
        ],
        ge=0,
    )
    altersempfehlung: str | None = _field(
        "Altersempfehlung",
        "z. B. 6–12 Jahre",
        max_length=50,
    )
    # Barrierefreiheit
    barrierefrei_erreichbar: JaNein | None = _field("Barrierefrei erreichbar")
    geeignet_mobilitaet: JaNein | None = _field(
        "Geeignet bei eingeschränkter Mobilität",
    )
    geeignet_sehen: JaNein | None = _field("Geeignet bei Sehbeeinträchtigung")
    geeignet_kleinwuchs: JaNein | None = _field("Geeignet für Kleinwüchsige")
    geeignet_mental: JaNein | None = _field(
        "Geeignet bei geistiger Beeinträchtigung",
    )
    # Kosten
    baukosten: float | None = _field(
        "Baukosten", "damalige Kosten", braucht="waehrung", einheit_aus="waehrung", ge=0
    )
    waehrung: Waehrung | None = _field("Währung", "der Baukosten")
    sanierungen: list[Sanierung] = _field("Sanierungen", default_factory=list)
    foerderungen: list[Foerderung] = _field("Förderungen", default_factory=list)


class Sportstaette(Basis):
    """Der Standort, z. B. ein Sportpark, ein Schulsportzentrum oder ein Freibad."""

    model_config = ConfigDict(
        json_schema_extra={
            "hinweise": [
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
            ],
        }
    )

    id: str | None = _field(
        "ID",
        "UUID, zugleich Name des Ordners (in der Datei Pflicht)",
    )
    name: str = _field(
        "Name",
        pflicht=True,
        min_length=1,
        max_length=200,
    )
    kategorie: Kategorie = _field("Sportstättenkategorie", pflicht=True)
    adresse: Adresse = _field("Adresse", default_factory=Adresse)
    lage: Lage = _field(
        "Lage",
        "bestimmt Kreis und Gemeinde",
        pflicht=True,
    )
    entfernung_oepnv: int | None = _field(
        "Entfernung zum ÖPNV",
        "zur nächsten Haltestelle",
        ge=0,
        le=100_000,
        einheit="m",
    )
    oeffentlicher_zugang: JaNein | None = _field(
        "Öffentlicher Zugang",
    )
    schulsport: JaNein | None = _field("Schulsport")
    wlan: JaNein | None = _field("WLAN")
    zuschauerplaetze: int | None = _field("Zuschauerplätze", ge=0, le=100_000)
    betriebsstatus: Betriebsstatus | None = _field("Betriebsstatus")
    stillgelegt_seit: Jahr | None = _field(
        "Stillgelegt seit",
        "Jahr des Abrisses bzw. der Schließung",
        ge=1800,
        le=2100,
        hinweise=[
            h.nur_mit(
                "betriebsstatus", "Betriebsstatus", "{feld}: angegeben, aber kein Betriebsstatus"
            ),
            h.leer_wenn(
                "betriebsstatus",
                [b for b in BETRIEBSSTATUS if b not in GESCHLOSSEN],
                "Betriebsstatus",
                "{feld}: angegeben, aber Betriebsstatus „{bezug}“",
            ),
            h.nicht_vor("baujahr", "Stilllegung", "{feld}: {wert} liegt vor dem Baujahr {bezug}"),
        ],
    )
    sportkomplex: str | None = _field(
        "Sportkomplex",
        "ID eines Sportkomplexes (daten/<LAND>/<Kreis>/sportkomplexe/), nur wenn mehrere "
        "Sportstätten an einem Ort zusammengehören",
        pattern=UUID_MUSTER,
    )
    eigentuemer: str | None = _field(
        "Eigentümer",
        "Name einer Organisation (Verzeichnis daten/organisationen/), keine Personen",
        max_length=200,
        hinweise=[
            h.im_verzeichnis(
                "Organisation", "{feld}: „{wert}“ steht nicht im Verzeichnis der Organisationen"
            ),
            h.art_wie_verzeichnis(
                "eigentuemer_typ",
                "Stadt/Gemeinde",
                list(GEMEINDE_EBENEN),
                "Art der Organisation",
                "{artfeld}: „{art}“, im Verzeichnis ist „{name}“ aber „{art_verzeichnis}“",
            ),
        ],
    )
    eigentuemer_typ: Organisationstyp | None = _field(
        "Art des Eigentümers",
        braucht="eigentuemer",
    )
    betreiber: str | None = _field(
        "Betreiber",
        "Name einer Organisation (Verzeichnis daten/organisationen/), keine Personen",
        max_length=200,
        hinweise=[
            h.im_verzeichnis(
                "Organisation", "{feld}: „{wert}“ steht nicht im Verzeichnis der Organisationen"
            ),
            h.art_wie_verzeichnis(
                "betreiber_typ",
                "Stadt/Gemeinde",
                list(GEMEINDE_EBENEN),
                "Art der Organisation",
                "{artfeld}: „{art}“, im Verzeichnis ist „{name}“ aber „{art_verzeichnis}“",
            ),
        ],
    )
    betreiber_typ: Organisationstyp | None = _field(
        "Art des Betreibers",
        braucht="betreiber",
    )
    website: str | None = _field(
        "Webseite",
        "vollständige Adresse mit https://",
        pattern=r"^https?://\S+\.\S+$",
    )
    nutzer: list[str] = _field(
        "Nutzer",
        "Vereine und andere Organisationen, die die Sportstätte nutzen (Verzeichnis "
        "daten/organisationen/)",
        default_factory=list,
        hinweise=[
            h.im_verzeichnis(
                "Organisation", "{feld}: „{wert}“ steht nicht im Verzeichnis der Organisationen"
            )
        ],
    )
    sportarten: list[str] = _field("Sportarten", default_factory=list)
    wettkampfanlage: Wettkampfanlage | None = _field("Wettkampfanlage")
    baujahr: Jahr | None = _field(
        "Baujahr",
        "des Gebäudes bzw. Geländes",
        ge=1800,
        le=2100,
    )
    letzte_sanierung: Jahr | None = _field(
        "Letzte Sanierung",
        "Jahr",
        ge=1800,
        le=2100,
        hinweise=[
            h.nicht_vor("baujahr", "Sanierung", "{feld}: {wert} liegt vor dem Baujahr {bezug}")
        ],
    )
    fassadenmaterial: Fassade | None = _field("Fassadenmaterial")
    funktionsraeume: dict[Funktionsraum, Anzahl] = _field(
        "Funktionsräume",
        "Anzahl je Art, z. B. 4 Umkleiden",
        default_factory=dict,
    )
    energietraeger: list[Energietraeger] = _field("Energieträger", default_factory=list)
    verbraeuche: list[Verbrauch] = _field("Jahresverbräuche", default_factory=list)
    sanierungen: list[Sanierung] = _field("Sanierungen", default_factory=list)
    foerderungen: list[Foerderung] = _field("Förderungen", default_factory=list)
    anlagen: list[Sportanlage] = _field(
        "Sportanlagen",
        "stehen als eigene Dateien im Ordner der Sportstätte, nicht in `<id>_meta.json`",
        default_factory=list,
    )


class Sportkomplex(Basis):
    """Optionale Klammer um mehrere Sportstätten an einem Ort, z. B. ein Sportzentrum mit
    Halle, Stadion und Freibad (daten/<LAND>/<Kreis>/sportkomplexe/<id>.json). Die
    Sportstätten verweisen in `sportkomplex` auf ihn; Eigentümer, Betreiber und Anlagen
    stehen weiter bei den Sportstätten. Nur anlegen, wenn mindestens zwei Sportstätten
    dazugehören."""

    model_config = ConfigDict(
        json_schema_extra={
            "hinweise": [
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
    )

    id: str | None = _field(
        "ID",
        "UUID, zugleich der Dateiname (in der Datei Pflicht)",
    )
    name: str = _field("Name", pflicht=True, min_length=1, max_length=200)
    adresse: Adresse = _field("Adresse", default_factory=Adresse)
    lage: Lage | None = _field(
        "Lage",
        "Mittelpunkt; ohne Lage bestimmen die Sportstätten den Kreis-Ordner",
    )


class Stuetzpunkt(Basis):
    """Anerkennung als Stützpunkt des Leistungssports (Olympia-, Bundes-, Landesstützpunkt,
    Landesleistungszentrum) für Sportarten an einer oder mehreren Sportstätten
    (daten/stuetzpunkte/<id>.json). Eine Sportstätte kann zu mehreren Stützpunkten gehören.
    Statt einzelner Sportstätten kann ein Sportkomplex stehen, wenn alle seine Sportstätten
    dazugehören."""

    id: str | None = _field(
        "ID",
        "UUID, zugleich der Dateiname (in der Datei Pflicht)",
    )
    name: str = _field("Name", pflicht=True, min_length=1, max_length=200)
    art: Stuetzpunktart = _field("Art", pflicht=True)
    sportarten: list[str] = _field("Sportarten", default_factory=list)
    traeger: str | None = _field(
        "Träger",
        "Name einer Organisation (Verzeichnis daten/organisationen/)",
        max_length=200,
        hinweise=[
            h.im_verzeichnis(
                "Träger des Stützpunkts",
                "{feld}: „{wert}“ steht nicht im Verzeichnis der Organisationen",
            )
        ],
    )
    anerkannt_von: str | None = _field(
        "Anerkannt von", "z. B. BMI und DOSB, MdI und LSB", max_length=200
    )
    gueltig_ab: date | None = _field("Gültig ab")
    gueltig_bis: date | None = _field(
        "Gültig bis",
        "Ende der Anerkennung",
        hinweise=[
            h.nicht_vor_heute("Stützpunkt abgelaufen", "{feld}: Anerkennung endete am {wert}")
        ],
    )
    quelle: str | None = _field(
        "Quelle",
        "Veröffentlichung der Anerkennung, vollständige Adresse mit https://",
        pattern=r"^https?://\S+\.\S+$",
    )
    sportstaetten: list[str] = _field(
        "Sportstätten",
        "IDs der Sportstätten",
        default_factory=list,
        hinweise=[
            h.nicht_doppelt_ueber(
                "sportkomplexe",
                "Stützpunkt doppelt",
                "{feld}: {wert} gehört schon über den Sportkomplex „{komplex}“ dazu",
            )
        ],
    )
    sportkomplexe: list[str] = _field(
        "Sportkomplexe",
        "IDs von Sportkomplexen, deren Sportstätten alle dazugehören",
        default_factory=list,
    )


class Organisation(Basis):
    """Verein, Kommune, Verband, Unternehmen … als Eigentümer, Betreiber oder Nutzer von
    Sportstätten (daten/organisationen/<LAND>/<Ordner der Art>/<id>.json). Sportstätten nennen sie in
    `eigentuemer`, `betreiber` und `nutzer` beim Namen; auch die weiteren Schreibweisen
    gelten. Keine Personen, keine Kontaktdaten."""

    id: str | None = _field(
        "ID",
        "UUID, zugleich der Dateiname (in der Datei Pflicht)",
    )
    name: str = _field(
        "Name",
        "wie er bei den Sportstätten steht",
        pflicht=True,
        min_length=1,
        max_length=200,
    )
    typ: Organisationstyp | None = _field(
        "Art",
        "bestimmt auch den Ordner in daten/organisationen/",
        hinweise=[h.angeben("Organisation ohne Art", "{feld}: Art der Organisation fehlt")],
    )
    ars: str | None = _field(
        "Regionalschlüssel",
        "amtlicher Schlüssel einer Gebietskörperschaft: Kreis 5, Verbandsgemeinde 9, "
        "Gemeinde 12 Stellen",
        pattern=r"^\d{5}(\d{4}(\d{3})?)?$",
    )
    website: str | None = _field(
        "Webseite",
        "vollständige Adresse mit https://",
        pattern=r"^https?://\S+\.\S+$",
    )
    lsb_nummer: str | None = _field(
        "Vereinsnummer im LSB", "Vereinsnummer beim Landessportbund, nur bei Vereinen darin"
    )
    uebergeordnet: str | None = _field(
        "Übergeordnet",
        "Name der übergeordneten Organisation, z. B. des Verbands",
        max_length=200,
    )
    weitere_namen: list[str] = _field(
        "Weitere Schreibweisen",
        "andere Namen, unter denen Sportstätten sie nennen",
        default_factory=list,
    )
