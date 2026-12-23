"""Fachliche Definition des Datenmodells, fertig zum Benutzen (ADR-0009, ADR-0010).

  linkml/sportstaetten.yaml   die Quelle: Klassen, Merkmale, Auswahllisten, Begriffe
  erzeugt.py                  daraus erzeugte Pydantic-Klassen (modellbau.py)
  regeln.py                   Regeln, die LinkML nicht ausdrücken kann

Hier kommen die Regeln über die erzeugten Klassen. Nichts davon legt nur der Atlas fest; das steht in
  profil.py       Profil des Atlas für Rheinland-Pfalz (Lage im Land, Arten von Organisationen,
                  LSB-Nummer, Grenzwerte der Prüfungen, Beispiele)
  darstellung.py  Abschnitte und Eingaben im Formular, Übersicht, Ablage
  vorschlag.py    Vorschlag aus dem Formular, Löschgründe, Datenquellen des Abgleichs
klassen.py setzt alles zusammen; der übrige Code liest nur dort (über `modell`).
"""

from __future__ import annotations

from enum import Enum
from typing import Any, cast

from pydantic import BaseModel, Field

from . import linkml, regeln
from .basis import (  # noqa: F401
    JAHR,
    MELDUNGEN,
    Basis,
    _field,
    beispiel,
    feld_angaben,
    zwischen_feldern,
)
from .erzeugt import (  # noqa: F401
    Adresse,
    Anlagentyp,
    Anzahl,
    Betriebsstatus,
    Bezugspunkt,
    Bodenbelag,
    Einheit,
    Energiebereich,
    Energietraeger,
    Energietraegerart,
    Fassade,
    Foerderung,
    Funktionsraum,
    Jahr,
    JaNein,
    Kleinfeldart,
    Lage,
    Leuchtmittel,
    Luxwert,
    Organisation,
    Organisationstyp,
    Sanierung,
    Spielfeldart,
    Sportanlage,
    Sportkomplex,
    Sportstaette,
    Sportstaettenkategorie,
    Stuetzpunkt,
    Stuetzpunktart,
    Verbrauch,
    Verbrauchsart,
    Waehrung,
    Wettkampfanlage,
)
from .regeln import (  # noqa: F401
    GESCHLOSSEN,
    KATEGORIE_MERKMALE,
    MERKMALE,
    MERKMALE_ALLE,
    fuer_von,
    kat_fuer_von,
)

_TYPEN = linkml.schema()["types"]
JAHR_VON: int = _TYPEN["Jahr"]["minimum_value"]
JAHR_BIS: int = _TYPEN["Jahr"]["maximum_value"]
UUID_MUSTER: str = linkml.schema()["classes"]["Sportstaette"]["attributes"]["sportkomplex"][
    "pattern"
]

# --- Auswahllisten ----------------------------------------------------------------------

AUSWAHL: tuple[type[Enum], ...] = (
    Sportstaettenkategorie,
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


def _auswahl(name: str, werte, typ=str) -> type[Enum]:
    """Auswahlliste als Enum aus Texten (für Listen des Atlas: Profil, Vorschlag)."""
    return cast(type[Enum], Enum(name, [(f"w{i}", w) for i, w in enumerate(werte)], type=typ))


def _titel(liste: type[Enum]) -> tuple[str, ...]:
    """Die Werte einer Auswahlliste als Text, in ihrer Reihenfolge."""
    return tuple(w.value for w in liste)


def _nach(liste: str, angabe: str) -> dict[str, str]:
    """Titel → Annotation `angabe` einer Auswahlliste des Schemas."""
    werte = linkml.schema()["enums"][liste]["permissible_values"].values()
    return {w["title"]: linkml.annotation(w, angabe) for w in werte}


KATEGORIEN = _titel(Sportstaettenkategorie)
BETRIEBSSTATUS = _titel(Betriebsstatus)
WAEHRUNGEN = _titel(Waehrung)
FUNKTIONSRAEUME = _titel(Funktionsraum)
ENERGIEBEREICHE = _titel(Energiebereich)
ENERGIETRAEGER = _titel(Energietraegerart)
VERBRAUCHSARTEN = _titel(Verbrauchsart)
EINHEITEN = _titel(Einheit)
BODENBELAEGE = _titel(Bodenbelag)
KLEINFELDER = _titel(Kleinfeldart)
# Arten von Stützpunkten, je Ebene (Übersicht und Filter der Webseite zählen nach Ebene)
STUETZPUNKTARTEN = _nach("Stuetzpunktart", "ebene")
# Arten von Organisationen und ihre Art auf der Karte (Kommune, Verein, sonstige). Das Profil
# kann Titel für das Land festlegen (profil.ORGANISATIONSTYPEN_TITEL, z. B. „Sportverein im LSB
# RLP“); im Atlas gelten dann diese.
ORGANISATIONSTYPEN = _nach("Organisationstyp", "traegerart")


def _anlagengruppen() -> dict[str, tuple[str, tuple[str, ...]]]:
    """Oberbegriffe der Anlagentypen (is_a): Schlüssel → (Titel, Typen). Die Reihenfolge des
    Schemas zählt (Filter der Karte, Übersicht)."""
    alle = linkml.begriffe("Anlagentyp")
    return {
        g["schluessel"]: (
            g["titel"],
            tuple(t["titel"] for t in alle if t["oberbegriff"] == g["schluessel"]),
        )
        for g in alle
        if not g["oberbegriff"]
    }


# Ein Typ, der hier fehlt, ist erlaubt (Sportanlage.typ ist Text).
ANLAGENGRUPPEN = _anlagengruppen()
ANLAGENGRUPPE_VON = {t: g for g, (_, typen) in ANLAGENGRUPPEN.items() for t in typen}

# --- Regeln über die erzeugten Klassen legen --------------------------------------------


def regeln_setzen(feld, angaben: dict[str, Any]) -> None:
    """Regeln (ge, le, pattern, min_length, max_length) eines Feldes ersetzen: gleichartige
    Einträge in feld.metadata weichen denen aus `angaben`."""
    neu = Field(**angaben).metadata
    feld.metadata = [m for m in feld.metadata if not any(type(m) is type(n) for n in neu)] + neu


def _regeln_anlegen(modell: type[BaseModel]) -> None:
    for name, angaben in regeln.FELDER.get(modell.__name__, {}).items():
        feld = modell.model_fields[name]  # ein unbekanntes Feld ist ein Fehler in regeln.py
        laenge = {k: v for k, v in angaben.items() if k in ("min_length", "max_length")}
        if laenge:
            regeln_setzen(feld, laenge)
        if rest := {k: v for k, v in angaben.items() if k not in laenge}:
            feld.json_schema_extra = {**feld_angaben(feld), **rest}
    if klasse := regeln.KLASSEN.get(modell.__name__):
        extra: dict[str, Any] = {"hinweise": klasse}
        modell.model_config = {**modell.model_config, "json_schema_extra": extra}


KLASSEN = (
    Adresse,
    Lage,
    Bezugspunkt,
    Energietraeger,
    Verbrauch,
    Sanierung,
    Foerderung,
    Sportanlage,
    Sportstaette,
    Sportkomplex,
    Stuetzpunkt,
    Organisation,
)
for _modell in KLASSEN:  # innere Klassen vor äußeren
    _regeln_anlegen(_modell)
    _modell.model_rebuild(force=True)
