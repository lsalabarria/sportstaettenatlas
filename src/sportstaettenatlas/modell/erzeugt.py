# ruff: noqa: UP042
"""Pydantic-Klassen des Datenmodells – ERZEUGT aus linkml/sportstaetten.yaml mit
`uv run python -m sportstaettenatlas.modellbau`. Nicht von Hand ändern.

Die Werte der Auswahllisten sind ihre Titel, so stehen sie in den Daten. Regeln, die LinkML nicht
ausdrücken kann, legt definition.py aus regeln.py über diese Klassen.
"""

from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Annotated

from pydantic import Field

from .basis import JAHR, Basis

version = "0.2.0"

Jahr = Annotated[int, JAHR, Field(ge=1800, le=2100)]
Anzahl = Annotated[int, Field(ge=0, le=10000)]


class Sportstaettenkategorie(str, Enum):
    sportplatz = "Sportplatz"
    sporthalle = "Sporthalle"
    tennissportstaette = "Tennissportstätte"
    oeffentlicher_sport_und_bewegungsraum = "Öffentlicher Sport- und Bewegungsraum"
    reitsportstaette = "Reitsportstätte"
    schwimmsportstaette = "Schwimmsportstätte"
    schiesssportstaette = "Schießsportstätte"
    fitnessstudio = "Fitnessstudio"
    golfsportstaette = "Golfsportstätte"
    roll_und_skatesportstaette = "Roll- und Skatesportstätte"
    sportgelegenheiten_in_sonstigen_gebaeuden = "Sportgelegenheiten in sonstigen Gebäuden"
    radsportstaette = "Radsportstätte"
    flugsportstaette = "Flugsportstätte"
    wintersportstaette = "Wintersportstätte"
    wassersportstaette = "Wassersportstätte"
    klettersportstaette = "Klettersportstätte"
    motorsportstaette = "Motorsportstätte"
    eissportstaette = "Eissportstätte"
    leistungsstuetzpunkt = "Leistungsstützpunkt"
    segelsportstaette = "Segelsportstätte"


class Anlagentyp(str, Enum):
    spielfeld = "Spielfelder"
    grossspielfeld = "Großspielfeld"
    kleinspielfeld = "Kleinspielfeld"
    nicht_normiertes_spielfeld = "Nicht normiertes Spielfeld"
    volleyballfeld = "Volleyballfeld"
    beachvolleyballfeld = "Beachvolleyballfeld"
    rollsportplatz = "Rollsportplatz"
    tennis = "Tennis"
    tennisplatz = "Tennisplatz"
    tennishalle = "Tennishalle"
    ballwand = "Ballwand"
    padelplatz = "Padelplatz"
    halle = "Hallen und Räume"
    sporthalle_groesse_unbekannt = "Sporthalle (Größe unbekannt)"
    sport_turnhalle = "Sport-/Turnhalle"
    sport_turnhalle_untermassig = "Sport-/Turnhalle untermaßig"
    einfachsporthalle = "Einfachsporthalle"
    zweifachsporthalle = "Zweifachsporthalle"
    dreifachsporthalle = "Dreifachsporthalle"
    grosssporthalle = "Großsporthalle"
    sporthalle_sondermasse = "Sporthalle Sondermaße"
    freilufthalle = "Freilufthalle"
    uebungsraum = "Übungsraum"
    kurs_uebungsraum = "Kurs-/Übungsraum"
    kraftraum = "Kraftraum"
    squashhalle = "Squashhalle"
    leichtathletik = "Leichtathletik"
    rundlaufbahn = "Rundlaufbahn"
    kurzstreckenbahn = "Kurzstreckenbahn"
    weit_und_dreisprunganlage = "Weit- und Dreisprunganlage"
    hochsprunganlage = "Hochsprunganlage"
    stabhochsprunganlage = "Stabhochsprunganlage"
    kugelstossanlage = "Kugelstoßanlage"
    speerwurfanlage = "Speerwurfanlage"
    diskus_und_hammerwurfanlage = "Diskus- und Hammerwurfanlage"
    hindernislauf_mit_wassergraben = "Hindernislauf mit Wassergraben"
    bad = "Bäder"
    freibad = "Freibad"
    hallenbad = "Hallenbad"
    naturbad = "Naturbad"
    kombibad = "Kombibad"
    cabriobad = "Cabriobad"
    schulbad = "Schulbad"
    freizeitbad = "Freizeitbad"
    natuerliche_badestelle = "Natürliche Badestelle"
    hotelbad = "Hotelbad"
    klinikbad = "Klinikbad"
    reiten = "Reiten"
    reitplatz = "Reitplatz"
    reithalle = "Reithalle"
    springparcours = "Springparcours"
    gelaendeparcours = "Geländeparcours"
    fuehr_und_longierplatz = "Führ- und Longierplatz"
    fuehr_und_longierhalle = "Führ- und Longierhalle"
    polofeld = "Polofeld"
    schiessen = "Schießen"
    schiessstand = "Schießstand"
    bogenschiessanlage = "Bogenschießanlage"
    wurfscheibenanlage = "Wurfscheibenanlage"
    freizeit = "Freizeit und Bewegung"
    bouleanlage = "Bouleanlage"
    skateplatz = "Skateplatz"
    skatehalle = "Skatehalle"
    bahnengolf = "Bahnengolf"
    calisthenicsanlage = "Calisthenicsanlage"
    bewegungsparcours = "Bewegungsparcours"
    klettersportanlage_outdoor = "Klettersportanlage Outdoor"
    klettersporthalle = "Klettersporthalle"
    freestyleanlage = "Freestyleanlage"
    rollsporthalle = "Rollsporthalle"
    tischtennistisch = "Tischtennistisch"
    spielplatz = "Spielplatz"
    rad_motor = "Rad- und Motorsport"
    mountainbikestrecke = "Mountainbikestrecke"
    bmx_strecke = "BMX-Strecke"
    radrennbahn = "Radrennbahn"
    rennbahn = "Rennbahn"
    motocross_strecke = "Motocross-Strecke"
    kartbahn = "Kartbahn"
    motorsport_rennstrecke = "Motorsport-Rennstrecke"
    enduro_strecke = "Enduro-Strecke"
    supermoto_strecke = "SuperMoto-Strecke"
    radsporthalle = "Radsporthalle"
    fahrparcours = "Fahrparcours"
    wasser = "Wassersport"
    regattastrecke = "Regattastrecke"
    rudersportanlage = "Rudersportanlage"
    sporthafen = "Sporthafen"
    wildwasseranlage = "Wildwasseranlage"
    rundrennstrecke_motorboot = "Rundrennstrecke (Motorboot)"
    winter = "Eis- und Wintersport"
    eissporthalle = "Eissporthalle"
    eissportanlage_ungedeckt = "Eissportanlage ungedeckt"
    skilanglauf_und_biathlonanlage = "Skilanglauf- und Biathlonanlage"
    alpine_skianlage = "Alpine Skianlage"
    skisprungschanze = "Skisprungschanze"
    eisschnelllaufbahn = "Eisschnelllaufbahn"
    bob_rodelbahn = "Bob-/Rodelbahn"
    luft = "Luftsport"
    sportflugplatz = "Sportflugplatz"
    segelfluggelaende = "Segelfluggelände"
    sonderlandeplatz = "Sonderlandeplatz"
    neben = "Nebenräume und Zubehör"
    geraeteraum = "Geräteraum"
    geraetebereich = "Gerätebereich"
    stall = "Stall"
    bootshaus_halle = "Bootshaus/-halle"
    buehne = "Bühne"
    weitere = "Weitere"
    golfplatz = "Golfplatz"
    kegelbahn = "Kegelbahn"
    bowlingbahn = "Bowlingbahn"
    sportkindergarten = "Sportkindergarten"
    sonstige_sportanlage = "sonstige Sportanlage"


class Betriebsstatus(str, Enum):
    in_betrieb = "in Betrieb"
    voruebergehend_geschlossen = "vorübergehend geschlossen"
    stillgelegt_geschlossen = "stillgelegt/geschlossen"
    im_bau = "im Bau"
    in_planung = "in Planung"


class Organisationstyp(str, Enum):
    bund = "Bund"
    land = "Land"
    landkreis = "Landkreis"
    kreisfreie_stadt = "Kreisfreie Stadt"
    verbandsgemeinde = "Verbandsgemeinde"
    verbandsfreie_gemeinde = "Verbandsfreie Gemeinde"
    verbandsangehoerige_stadt = "Verbandsangehörige Stadt"
    ortsgemeinde = "Ortsgemeinde"
    stadt_gemeinde = "Stadt/Gemeinde"
    kommunales_unternehmen = "Kommunales Unternehmen"
    zweckverband = "Zweckverband"
    sportverein_im_landessportbund = "Sportverein im Landessportbund"
    sonstiger_sportverein = "Sonstiger Sportverein"
    sportverband_im_landessportbund = "Sportverband im Landessportbund"
    sonstiger_sportverband = "Sonstiger Sportverband"
    privatwirtschaftlich_kommerziell = "Privatwirtschaftlich/kommerziell"
    sonstige = "Sonstige"


class Stuetzpunktart(str, Enum):
    olympiastuetzpunkt = "Olympiastützpunkt"
    bundesstuetzpunkt = "Bundesstützpunkt"
    bundesstuetzpunkt_nachwuchs = "Bundesstützpunkt Nachwuchs"
    bundesstuetzpunkt_para_sport = "Bundesstützpunkt Para Sport"
    landesleistungszentrum = "Landesleistungszentrum"
    landesstuetzpunkt = "Landesstützpunkt"


class Fassade(str, Enum):
    klinker = "Klinker"
    vorhangfassade = "Vorhangfassade"
    putz = "Putz"
    sichtbeton = "Sichtbeton"
    glas = "Glas"
    waermedaemmverbundsystem = "Wärmedämmverbundsystem"
    holz = "Holz"
    mauerwerk_mit_anstrich = "Mauerwerk mit Anstrich"
    sonstiges = "Sonstiges"
    nicht_zutreffend = "nicht zutreffend"


class Wettkampfanlage(str, Enum):
    keine_wettkampfanlage = "keine Wettkampfanlage"
    wettkampfanlage_typ_a = "Wettkampfanlage Typ A"
    wettkampfanlage_typ_b = "Wettkampfanlage Typ B"
    wettkampfanlage_typ_c = "Wettkampfanlage Typ C"


class Funktionsraum(str, Enum):
    umkleide_und_sanitaerraeume_sporttreibende = "Umkleide- und Sanitärräume - Sporttreibende"
    umkleide_und_sanitaerraeume_personal = "Umkleide- und Sanitärräume - Personal"
    sanitaerraeume_publikum = "Sanitärräume - Publikum"
    erste_hilfe_raeume = "Erste-Hilfe-Räume"
    buero_und_verwaltungsraeume = "Büro- und Verwaltungsräume"
    material_und_lagerraeume = "Material- und Lagerräume"
    geraeteraeume = "Geräteräume"
    technikraeume = "Technikräume"
    schulungs_seminarraum = "Schulungs- / Seminarraum"
    gastronomie = "Gastronomie"
    sauna = "Sauna"


class Energiebereich(str, Enum):
    heizung = "Heizung"
    warmwasser = "Warmwasser"
    strom = "Strom"


class Energietraegerart(str, Enum):
    erdgas = "Erdgas"
    fluessiggas = "Flüssiggas"
    heizoel = "Heizöl"
    holz_pellets_hackschnitzel = "Holz/Pellets/Hackschnitzel"
    fernwaerme = "Fernwärme"
    umweltwaerme_waermepumpe = "Umweltwärme (Wärmepumpe)"
    solarthermie = "Solarthermie"
    strom_z_b_nachtspeicherofen_konvektoren_etc = "Strom (z.B. Nachtspeicherofen, Konvektoren etc.)"
    strom_z_b_durchlauferhitzer_boiler = "Strom (z.B. Durchlauferhitzer, Boiler)"
    betrieb_ueber_heizanlage = "Betrieb über Heizanlage"
    photovoltaik_anlage = "Photovoltaik-Anlage"
    windkraftanlage = "Windkraftanlage"
    sonstige = "Sonstige"


class Verbrauchsart(str, Enum):
    erdgas = "Erdgas"
    fernwaerme = "Fernwärme"
    fluessiggas = "Flüssiggas"
    heizoel = "Heizöl"
    holz_pellets_hackschnitzel = "Holz/Pellets/Hackschnitzel"
    strom = "Strom"


class Einheit(str, Enum):
    kwh = "kWh"
    liter = "Liter"
    kubikmeter = "m³"
    festmeter = "Festmeter"
    tonnen = "Tonnen"
    schuettraummeter = "Schüttraummeter"


class JaNein(str, Enum):
    ja = "ja"
    nein = "nein"


class Waehrung(str, Enum):
    euro = "€"
    dm = "DM"
    ddr_mark = "DDR-Mark"
    rm = "RM"


class Bodenbelag(str, Enum):
    sportparkett = "Sportparkett"
    rasen = "Rasen"
    kunstrasen = "Kunstrasen"
    hartplatz_tenne = "Hartplatz/Tenne"
    beton = "Beton"
    sand = "Sand"
    kunststoff = "Kunststoff"
    teppich = "Teppich"
    granulat = "Granulat"
    linoleum = "Linoleum"
    sonstiges = "Sonstiges"


class Spielfeldart(str, Enum):
    fussball = "Fußball"
    handball = "Handball"
    basketball = "Basketball"
    volleyball = "Volleyball"
    beachvolleyball = "Beachvolleyball"
    badminton = "Badminton"
    futsal = "Futsal"
    funino = "Funino"
    hallenhockey = "Hallenhockey"
    feldhockey = "Feldhockey"
    faustball = "Faustball"
    american_football = "American Football"
    rugby = "Rugby"
    baseball = "Baseball"
    softball = "Softball"
    cricket = "Cricket"
    streetball = "Streetball"
    sonstige = "Sonstige"


class Kleinfeldart(str, Enum):
    fussball = "Fußball"
    hockey = "Hockey"
    basketball = "Basketball"
    streetball = "Streetball"
    sonstige = "Sonstige"


class Leuchtmittel(str, Enum):
    led = "LED"
    leuchtroehren = "Leuchtröhren"
    sonstige = "Sonstige"


class Luxwert(int, Enum):
    w100 = 100
    w150 = 150
    w200 = 200
    w300 = 300
    w500 = 500
    w750 = 750
    w1000 = 1000


class Sportstaette(Basis):
    """Der Standort, z. B. ein Sportpark, ein Schulsportzentrum oder ein Freibad."""

    id: str | None = Field(default=None, title="ID", description="UUID, eindeutig und dauerhaft")
    name: str = Field(title="Name")
    kategorie: Sportstaettenkategorie = Field(title="Sportstättenkategorie")
    adresse: Adresse = Field(default_factory=lambda: Adresse(), title="Adresse")
    lage: Lage = Field(title="Lage", description="bestimmt Kreis und Gemeinde")
    entfernung_oepnv: int | None = Field(
        default=None,
        title="Entfernung zum ÖPNV",
        description="zur nächsten Haltestelle",
        ge=0,
        le=100000,
        json_schema_extra={"einheit": "m"},
    )
    oeffentlicher_zugang: JaNein | None = Field(default=None, title="Öffentlicher Zugang")
    schulsport: JaNein | None = Field(default=None, title="Schulsport")
    wlan: JaNein | None = Field(default=None, title="WLAN")
    zuschauerplaetze: int | None = Field(default=None, title="Zuschauerplätze", ge=0, le=100000)
    betriebsstatus: Betriebsstatus | None = Field(default=None, title="Betriebsstatus")
    stillgelegt_seit: Jahr | None = Field(
        default=None, title="Stillgelegt seit", description="Jahr des Abrisses bzw. der Schließung"
    )
    sportkomplex: str | None = Field(
        default=None,
        title="Sportkomplex",
        description="ID eines Sportkomplexes, nur wenn mehrere Sportstätten an einem Ort zusammengehören",
        pattern="^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
    )
    eigentuemer: str | None = Field(
        default=None,
        title="Eigentümer",
        description="Name einer Organisation aus dem Verzeichnis der Organisationen, keine Personen",
    )
    eigentuemer_typ: Organisationstyp | None = Field(
        default=None, title="Art des Eigentümers", json_schema_extra={"braucht": "eigentuemer"}
    )
    betreiber: str | None = Field(
        default=None,
        title="Betreiber",
        description="Name einer Organisation aus dem Verzeichnis der Organisationen, keine Personen",
    )
    betreiber_typ: Organisationstyp | None = Field(
        default=None, title="Art des Betreibers", json_schema_extra={"braucht": "betreiber"}
    )
    website: str | None = Field(
        default=None,
        title="Webseite",
        description="vollständige Adresse mit https://",
        pattern="^https?://\\S+\\.\\S+$",
    )
    nutzer: list[str] = Field(
        default_factory=list,
        title="Nutzer",
        description="Vereine und andere Organisationen, die die Sportstätte nutzen (Namen aus dem Verzeichnis der Organisationen)",
    )
    sportarten: list[str] = Field(default_factory=list, title="Sportarten")
    wettkampfanlage: Wettkampfanlage | None = Field(default=None, title="Wettkampfanlage")
    baujahr: Jahr | None = Field(
        default=None, title="Baujahr", description="des Gebäudes bzw. Geländes"
    )
    letzte_sanierung: Jahr | None = Field(
        default=None, title="Letzte Sanierung", description="Jahr"
    )
    fassadenmaterial: Fassade | None = Field(default=None, title="Fassadenmaterial")
    funktionsraeume: dict[Funktionsraum, Anzahl] = Field(
        default_factory=dict, title="Funktionsräume", description="Anzahl je Art, z. B. 4 Umkleiden"
    )
    energietraeger: list[Energietraeger] = Field(default_factory=list, title="Energieträger")
    verbraeuche: list[Verbrauch] = Field(default_factory=list, title="Jahresverbräuche")
    sanierungen: list[Sanierung] = Field(default_factory=list, title="Sanierungen")
    foerderungen: list[Foerderung] = Field(default_factory=list, title="Förderungen")
    anlagen: list[Sportanlage] = Field(
        default_factory=list,
        title="Sportanlagen",
        description="Einheiten der Sportstätte, z. B. Spielfelder, Hallen, Becken",
    )


class Sportanlage(Basis):
    """Eine Einheit einer Sportstätte, z. B. ein Großspielfeld, eine Halle oder ein Becken."""

    id: str | None = Field(default=None, title="ID", description="UUID, eindeutig und dauerhaft")
    typ: str = Field(
        title="Typ", description="einheitlicher Typ einer Sportanlage, z. B. „Großspielfeld“"
    )
    bezeichnung: str | None = Field(
        default=None,
        title="Name",
        description="eigener Name der Anlage, z. B. „Halle 1“, „Kunstrasen B“",
    )
    betriebsstatus: Betriebsstatus | None = Field(default=None, title="Betriebsstatus")
    baujahr: Jahr | None = Field(default=None, title="Baujahr")
    letzte_sanierung: Jahr | None = Field(
        default=None, title="Letzte Sanierung", description="Jahr"
    )
    sportarten: list[str] = Field(default_factory=list, title="Sportarten")
    wettkampf: list[str] = Field(
        default_factory=list,
        title="Wettkampfeignung",
        description="Sportarten, für die die Anlage wettkampfgeeignet ist (müssen unter Sportarten stehen)",
    )
    laenge: float | None = Field(
        default=None,
        title="Länge",
        description="der Sportfläche",
        ge=0,
        json_schema_extra={"einheit": "m"},
    )
    breite: float | None = Field(
        default=None,
        title="Breite",
        description="der Sportfläche",
        ge=0,
        json_schema_extra={"einheit": "m"},
    )
    hoehe: float | None = Field(
        default=None,
        title="Höhe",
        description="lichte Höhe der Halle",
        ge=0,
        json_schema_extra={"einheit": "m"},
    )
    flaeche: float | None = Field(
        default=None,
        title="Fläche",
        description="nutzbare Sportfläche, wenn nicht Länge × Breite (z. B. Reitplatz)",
        ge=0,
        json_schema_extra={"einheit": "m²"},
    )
    bahnlaenge: float | None = Field(
        default=None, title="Bahnlänge", ge=0, json_schema_extra={"einheit": "m"}
    )
    bahnen: int | None = Field(
        default=None,
        title="Bahnen",
        description="Zahl der Lauf-, Schwimm-, Kegel- oder Schießbahnen",
        ge=0,
    )
    bodenbelag: Bodenbelag | None = Field(default=None, title="Bodenbelag")
    felder_je_belag: dict[Bodenbelag, Anzahl] = Field(
        default_factory=dict,
        title="Felder je Belag",
        description="z. B. Tennisplätze: 3 Sand, 1 Kunstrasen",
    )
    spielfelder: int | None = Field(
        default=None,
        title="Spielfelder",
        description="Zahl, wenn nicht nach Sportart bekannt",
        ge=0,
    )
    felder_je_sportart: dict[Spielfeldart, Anzahl] = Field(
        default_factory=dict,
        title="Spielfelder je Sportart",
        description="markierte Felder, z. B. 3 Badminton, 1 Handball",
    )
    kleinfelder_je_sportart: dict[Kleinfeldart, Anzahl] = Field(
        default_factory=dict, title="Kleinfelder je Sportart"
    )
    loecher: int | None = Field(default=None, title="Löcher", description="Golf, Bahnengolf", ge=0)
    wasserflaeche: float | None = Field(
        default=None,
        title="Wasserfläche",
        description="gesamt",
        ge=0,
        json_schema_extra={"einheit": "m²"},
    )
    wasserflaeche_relevant: float | None = Field(
        default=None,
        title="Relevante Wasserfläche",
        description="ohne Kaltwassertret-, Warmsprudelbecken usw.",
        ge=0,
        json_schema_extra={"einheit": "m²"},
    )
    wasserflaeche_lehrbecken: float | None = Field(
        default=None,
        title="Wasserfläche Lern- und Kursbecken",
        ge=0,
        json_schema_extra={"einheit": "m²"},
    )
    becken_bis_25m: int | None = Field(default=None, title="Becken bis 25 m", ge=0)
    becken_25_bis_50m: int | None = Field(default=None, title="Becken 25 bis 50 m", ge=0)
    becken_ueber_50m: int | None = Field(default=None, title="Becken über 50 m", ge=0)
    becken_tiefer_3m: int | None = Field(default=None, title="Becken tiefer als 3 m", ge=0)
    nichtschwimmerbecken: int | None = Field(default=None, title="Nichtschwimmerbecken", ge=0)
    lehrbecken: int | None = Field(default=None, title="Lehrbecken", ge=0)
    kinderbecken: int | None = Field(default=None, title="Kinderbecken", ge=0)
    erholungsbecken: int | None = Field(default=None, title="Erholungsbecken", ge=0)
    sprungturm: JaNein | None = Field(
        default=None, title="Sprungturm", description="mindestens einer"
    )
    sprungtuerme_3m: int | None = Field(default=None, title="Sprungtürme 3 m", ge=0)
    sprungtuerme_5m: int | None = Field(default=None, title="Sprungtürme 5 m", ge=0)
    sprungtuerme_10m: int | None = Field(default=None, title="Sprungtürme 10 m", ge=0)
    baederleben_id: str | None = Field(default=None, title="ID bei baederleben.de")
    trennvorhang: JaNein | None = Field(
        default=None, title="Trennvorhang", description="zur Hallenteilung oder für eine Bühne"
    )
    bewaesserung: JaNein | None = Field(default=None, title="Bewässerung")
    hoehenverstellbares_netz: JaNein | None = Field(default=None, title="Höhenverstellbares Netz")
    kletterwand: JaNein | None = Field(default=None, title="Kletterwand")
    boulderwand: JaNein | None = Field(default=None, title="Boulderwand")
    dressurplatz: JaNein | None = Field(default=None, title="Dressurplatz")
    springplatz: JaNein | None = Field(default=None, title="Springplatz")
    schiessstaende_gedeckt: int | None = Field(default=None, title="Schießstände gedeckt", ge=0)
    schiessstaende_teilgedeckt: int | None = Field(
        default=None, title="Schießstände teilgedeckt", ge=0
    )
    schiessstaende_offen: int | None = Field(default=None, title="Schießstände offen", ge=0)
    lifte: int | None = Field(default=None, title="Lifte", ge=0)
    spielgeraete: int | None = Field(default=None, title="Spielgeräte", ge=0)
    ausstattung: list[str] = Field(
        default_factory=list,
        title="Weitere Ausstattung",
        description="z. B. Umkleiden, Anzeigetafel",
    )
    flutlicht: JaNein | None = Field(default=None, title="Flutlicht")
    leuchtmittel: Leuchtmittel | None = Field(default=None, title="Leuchtmittel")
    lux: Luxwert | None = Field(
        default=None, title="Beleuchtungsstärke", json_schema_extra={"einheit": "lx"}
    )
    oeffnungsstunden: int | None = Field(
        default=None,
        title="Öffnungsstunden",
        description="im Jahr, insgesamt",
        ge=0,
        le=8784,
        json_schema_extra={"einheit": "h"},
    )
    oeffnungsstunden_schule: int | None = Field(
        default=None,
        title="davon Schulsport",
        description="Stunden im Jahr",
        ge=0,
        le=8784,
        json_schema_extra={"einheit": "h"},
    )
    oeffnungsstunden_verein: int | None = Field(
        default=None,
        title="davon Vereine",
        description="Stunden im Jahr",
        ge=0,
        le=8784,
        json_schema_extra={"einheit": "h"},
    )
    altersempfehlung: str | None = Field(
        default=None, title="Altersempfehlung", description="z. B. 6–12 Jahre"
    )
    barrierefrei_erreichbar: JaNein | None = Field(default=None, title="Barrierefrei erreichbar")
    geeignet_mobilitaet: JaNein | None = Field(
        default=None, title="Geeignet bei eingeschränkter Mobilität"
    )
    geeignet_sehen: JaNein | None = Field(default=None, title="Geeignet bei Sehbeeinträchtigung")
    geeignet_kleinwuchs: JaNein | None = Field(default=None, title="Geeignet für Kleinwüchsige")
    geeignet_mental: JaNein | None = Field(
        default=None, title="Geeignet bei geistiger Beeinträchtigung"
    )
    baukosten: float | None = Field(
        default=None,
        title="Baukosten",
        description="damalige Kosten",
        ge=0,
        json_schema_extra={"braucht": "waehrung"},
    )
    waehrung: Waehrung | None = Field(default=None, title="Währung", description="der Baukosten")
    sanierungen: list[Sanierung] = Field(default_factory=list, title="Sanierungen")
    foerderungen: list[Foerderung] = Field(default_factory=list, title="Förderungen")


class Adresse(Basis):
    strasse: str | None = Field(default=None, title="Straße")
    hausnummer: str | None = Field(
        default=None,
        title="Hausnummer",
        description="z. B. 12, 12a oder 2-4",
        pattern="^\\d+\\s?[a-zA-Z]?(\\s?[-/]\\s?\\d+\\s?[a-zA-Z]?)?$",
    )
    adresszusatz: str | None = Field(
        default=None, title="Adresszusatz", description="z. B. Eingang Schulhof"
    )
    plz: str | None = Field(
        default=None, title="PLZ", description="fünf Ziffern", pattern="^\\d{5}$"
    )
    ort: str | None = Field(default=None, title="Ort")


class Lage(Basis):
    """Immer WGS84 (EPSG:4326), Grad mit Dezimalstellen."""

    lon: float = Field(title="Längengrad", description="WGS84", ge=-180, le=180)
    lat: float = Field(title="Breitengrad", description="WGS84", ge=-90, le=90)


class Bezugspunkt(Basis):
    """Punkt eines Eintrags einer Datenquelle (WGS84) – ohne Mindestzahl an Nachkommastellen, er kommt aus der Quelle."""

    lon: float = Field(title="Längengrad", description="WGS84", ge=-180, le=180)
    lat: float = Field(title="Breitengrad", description="WGS84", ge=-90, le=90)


class Energietraeger(Basis):
    """Ein Energieträger einer Sportstätte, z. B. Erdgas für die Heizung."""

    bereich: Energiebereich | None = Field(
        default=None, title="Bereich", description="Heizung, Warmwasser oder Strom"
    )
    art: Energietraegerart = Field(title="Art")
    einbaujahr: Jahr | None = Field(default=None, title="Einbaujahr")
    beschreibung: str | None = Field(default=None, title="Beschreibung")


class Verbrauch(Basis):
    """Ein Jahresverbrauch einer Sportstätte (Menge und Einheit)."""

    art: Verbrauchsart = Field(title="Art")
    menge: float = Field(title="Menge", ge=0)
    einheit: Einheit | None = Field(default=None, title="Einheit")
    jahr: Jahr | None = Field(default=None, title="Jahr", ge=1990)


class Sanierung(Basis):
    """Eine Sanierung (Sportstätte oder Sportanlage)."""

    objekt: str | None = Field(
        default=None,
        title="Objekt der Sanierung",
        description="was saniert wurde, z. B. „Dach der Halle“",
    )
    kosten: float | None = Field(
        default=None,
        title="Sanierungskosten",
        description="in Euro",
        ge=0,
        json_schema_extra={"einheit": "€"},
    )
    jahr: Jahr | None = Field(default=None, title="Sanierungsjahr")
    kommentar: str | None = Field(default=None, title="Kommentar", description="was wurde saniert")


class Foerderung(Basis):
    """Eine Förderung (Sportstätte oder Sportanlage)."""

    objekt: str | None = Field(
        default=None,
        title="Objekt der Förderung",
        description="was gefördert wurde, z. B. „Kunstrasenplatz“",
    )
    hoehe: float | None = Field(
        default=None,
        title="Förderhöhe",
        description="in Euro",
        ge=0,
        json_schema_extra={"einheit": "€"},
    )
    jahr: Jahr | None = Field(default=None, title="Förderjahr")
    programm: str | None = Field(default=None, title="Förderprogramm")


class Sportkomplex(Basis):
    """Optionale Klammer um mehrere Sportstätten an einem Ort, z. B. ein Sportzentrum mit Halle, Stadion und Freibad. Die Sportstätten verweisen in `sportkomplex` auf ihn; Eigentümer, Betreiber und Anlagen stehen weiter bei den Sportstätten. Nur anlegen, wenn mindestens zwei Sportstätten dazugehören."""

    id: str | None = Field(default=None, title="ID", description="UUID, eindeutig und dauerhaft")
    name: str = Field(title="Name")
    adresse: Adresse = Field(default_factory=lambda: Adresse(), title="Adresse")
    lage: Lage | None = Field(default=None, title="Lage", description="Mittelpunkt")


class Stuetzpunkt(Basis):
    """Anerkennung als Stützpunkt des Leistungssports (Olympia-, Bundes-, Landesstützpunkt, Landesleistungszentrum) für Sportarten an einer oder mehreren Sportstätten. Eine Sportstätte kann zu mehreren Stützpunkten gehören. Statt einzelner Sportstätten kann ein Sportkomplex stehen, wenn alle seine Sportstätten dazugehören."""

    id: str | None = Field(default=None, title="ID", description="UUID, eindeutig und dauerhaft")
    name: str = Field(title="Name")
    art: Stuetzpunktart = Field(title="Art")
    sportarten: list[str] = Field(default_factory=list, title="Sportarten")
    traeger: str | None = Field(
        default=None,
        title="Träger",
        description="Name einer Organisation aus dem Verzeichnis der Organisationen",
    )
    anerkannt_von: str | None = Field(
        default=None, title="Anerkannt von", description="z. B. BMI und DOSB, MdI und LSB"
    )
    gueltig_ab: date | None = Field(default=None, title="Gültig ab")
    gueltig_bis: date | None = Field(
        default=None, title="Gültig bis", description="Ende der Anerkennung"
    )
    quelle: str | None = Field(
        default=None,
        title="Quelle",
        description="Veröffentlichung der Anerkennung, vollständige Adresse mit https://",
        pattern="^https?://\\S+\\.\\S+$",
    )
    sportstaetten: list[str] = Field(
        default_factory=list, title="Sportstätten", description="IDs der Sportstätten"
    )
    sportkomplexe: list[str] = Field(
        default_factory=list,
        title="Sportkomplexe",
        description="IDs von Sportkomplexen, deren Sportstätten alle dazugehören",
    )


class Organisation(Basis):
    """Verein, Kommune, Verband, Unternehmen … als Eigentümer, Betreiber oder Nutzer von Sportstätten, zusammen das Verzeichnis der Organisationen. Sportstätten nennen sie in `eigentuemer`, `betreiber` und `nutzer` beim Namen; auch die weiteren Schreibweisen gelten. Keine Personen, keine Kontaktdaten."""

    id: str | None = Field(default=None, title="ID", description="UUID, eindeutig und dauerhaft")
    name: str = Field(title="Name", description="wie er bei den Sportstätten steht")
    typ: Organisationstyp | None = Field(default=None, title="Art")
    ars: str | None = Field(
        default=None,
        title="Regionalschlüssel",
        description="amtlicher Schlüssel einer Gebietskörperschaft: Kreis 5, Verbandsgemeinde 9, Gemeinde 12 Stellen",
        pattern="^\\d{5}(\\d{4}(\\d{3})?)?$",
    )
    website: str | None = Field(
        default=None,
        title="Webseite",
        description="vollständige Adresse mit https://",
        pattern="^https?://\\S+\\.\\S+$",
    )
    lsb_nummer: str | None = Field(
        default=None,
        title="Vereinsnummer im LSB",
        description="Vereinsnummer beim Landessportbund, nur bei Vereinen darin",
    )
    uebergeordnet: str | None = Field(
        default=None,
        title="Übergeordnet",
        description="Name der übergeordneten Organisation, z. B. des Verbands",
    )
    weitere_namen: list[str] = Field(
        default_factory=list,
        title="Weitere Schreibweisen",
        description="andere Namen, unter denen Sportstätten sie nennen",
    )
