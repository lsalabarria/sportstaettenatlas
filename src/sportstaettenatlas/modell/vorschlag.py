"""Prozess der Pflege (ADR-0009): das Format des Vorschlags aus dem Formular (LimeSurvey),
Löschgründe, Datenquellen des Abgleichs und ihre Befunde. Gehört zum Atlas, nicht zur fachlichen
Definition; die Klassen des Bestands kommen aus definition.py, so wie klassen.py sie mit Profil
und Darstellung zusammengesetzt hat (klassen.py lädt dieses Modul erst danach)."""

from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import ConfigDict, model_validator

from .definition import (
    UUID_MUSTER,
    Basis,
    Jahr,
    Organisation,
    Sportanlage,
    Sportkomplex,
    Sportstaette,
    Stuetzpunkt,
    _auswahl,
    _field,
)
from .profil import LAGE_IM_LAND

# Warum eine Sportstätte gelöscht werden soll (Vorschlag); die Reihenfolge zählt (Doppelung: 2.)
LOESCHGRUENDE = ("abgerissen oder aufgegeben", "Doppelung", "nie vorhanden oder falsch eingetragen")
Loeschgrund = _auswahl("Loeschgrund", LOESCHGRUENDE)
# Datenquellen des Datenabgleichs (abgleich/) und Befunde zu ihren Einträgen (Vorschlag „quelle“,
# daten/abgleich/<quelle>.csv), je Quelle eigene; die Reihenfolge zählt.
# ALKIS: „keine Sportstätte“ gilt auch für einen falschen Typ in der Quelle.
# Schulen: Ausnahmen von der Prüfung „Sportstätte im Umkreis“ (PRUEFUNG.schule_m) – die Schule
# hat keine eigene, sie nutzt eine weiter entfernte, oder ihre Lage stimmt nicht.
# Je Quelle: ihre Befunde, welcher davon eine Sportstätte des Atlas nennt (`zuordnung`, mit
# sportstaette_id), welcher eine Lage setzt (`lage`, mit bezugspunkt), welcher die Frage offen
# lässt (`offen`: geprüft, aber nicht eindeutig – der Eintrag bleibt meldbar) und wie die Spalte
# mit der ID ihres Eintrags heißt (`eintrag`; ohne: der Befund hängt am Bezugspunkt). Python (bestand/,
# pflege/, abgleich/) und die Webseite (schema.json: atlas.quellen) lesen das von hier.
BEFUNDE_ALKIS = ("keine Sportstätte", "gibt es nicht mehr", "gehört zu Sportstätte", "unklar")
BEFUNDE_SCHULEN = ("keine eigene Sportstätte", "nutzt Sportstätte", "Lage korrigiert")
QUELLEN: dict[str, dict] = {
    "alkis": {
        "befunde": BEFUNDE_ALKIS,
        "zuordnung": BEFUNDE_ALKIS[2],
        "lage": None,
        "offen": BEFUNDE_ALKIS[3],
        "eintrag": None,
    },
    "schulen": {
        "befunde": BEFUNDE_SCHULEN,
        "zuordnung": BEFUNDE_SCHULEN[1],
        "lage": BEFUNDE_SCHULEN[2],
        "offen": None,
        "eintrag": "schulnummer",
    },
}
DATENQUELLEN = tuple(QUELLEN)
Datenquelle = _auswahl("Datenquelle", DATENQUELLEN)
BEFUNDE = tuple(b for q in QUELLEN.values() for b in q["befunde"])
Befund = _auswahl("Befund", BEFUNDE)
# Auswahllisten des Vorschlags (im Diagramm und in den Feldtabellen nach denen der Definition)
AUSWAHL_VORSCHLAG: tuple[type[Enum], ...] = (Loeschgrund, Datenquelle, Befund)


class Bezugspunkt(Basis):
    """Punkt eines Eintrags einer Datenquelle (WGS84) – ohne Mindestzahl an Nachkommastellen, er kommt aus der Quelle."""

    lon: float = _field("Längengrad", "WGS84", pflicht=True, **LAGE_IM_LAND["lon"])
    lat: float = _field("Breitengrad", "WGS84", pflicht=True, **LAGE_IM_LAND["lat"])


class NeueSportstaette(Basis):
    """Eine neue Sportstätte innerhalb eines Vorschlags für einen Sportkomplex oder Stützpunkt;
    dessen Liste der Sportstätten nennt sie mit `ref`, die ID vergibt erst die Übernahme."""

    ref: str = _field("Verweis", "im Vorschlag, z. B. neu-1", pflicht=True, pattern=r"^neu-\d+$")
    sportstaette: Sportstaette = _field("Angaben der Sportstätte", pflicht=True)
    anlagen: list[Sportanlage] = _field("Sportanlagen", default_factory=list)


class Vorschlag(Basis):
    """Was das Formular „Vorschlag“ als JSON in die LimeSurvey-Frage „data“ schreibt."""

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "version": 1,
                    "art": "anlagen",
                    "sportstaette_id": "9c24bfa6-71c1-4164-b226-061f0a139997",
                    "anlagen": [
                        {"id": "17abb3c4", "typ": "Großspielfeld", "baujahr": 1998},
                        {"typ": "Kleinspielfeld"},
                    ],
                    "entfernte_anlagen": ["1fb06acd"],
                    "anlagen_geaendert": {"17abb3c4": ["baujahr"]},
                }
            ]
        }
    )

    version: Literal[1] = _field("Version des Formats", default=1)
    art: Literal[
        "neu", "aenderung", "anlagen", "organisation", "sportkomplex", "stuetzpunkt", "quelle"
    ] = _field(
        "Art",
        "neu: neue Sportstätte mit Anlagen; aenderung: Angaben einer Sportstätte und, wenn "
        "angegeben, ihre Sportanlagen, oder die Sportstätte löschen; anlagen: nur Sportanlagen einer Sportstätte; organisation: Organisation anlegen, "
        "ändern oder löschen; sportkomplex: Sportkomplex anlegen, ändern oder auflösen; "
        "stuetzpunkt: Stützpunkt anlegen, ändern oder löschen; quelle: Befund zu einem Eintrag "
        "einer Datenquelle (z. B. ALKIS: keine Sportstätte)",
        pflicht=True,
    )
    sportstaette_id: str | None = _field(
        "Sportstätte",
        "ID der geänderten Sportstätte (bei quelle und „gehört zu Sportstätte“: der zugehörigen)",
        pattern=UUID_MUSTER,
    )
    sportstaette: Sportstaette | None = _field(
        "Angaben der Sportstätte", "vollständig, nach der Änderung (bei neu und aenderung)"
    )
    anlagen: list[Sportanlage] | None = _field(
        "Sportanlagen",
        "bei neu alle Anlagen; bei aenderung und anlagen die geänderten (vorhandene mit ihrer "
        "Kurz-ID, dem Anfang der UUID) und neuen (ohne ID)",
    )
    entfernte_anlagen: list[str] = _field(
        "Entfernte Sportanlagen", "Kurz-IDs", default_factory=list
    )
    anlagen_geaendert: dict[str, list[str]] = _field(
        "Geänderte Felder je Sportanlage",
        "Kurz-ID einer vorhandenen Anlage → ihre geänderten Felder; nur diese werden gesetzt "
        "(ein genanntes Feld, das in der Anlage fehlt, wird geleert). Fehlt eine Anlage hier, "
        "wird sie ganz ersetzt",
        default_factory=dict,
    )
    organisation_id: str | None = _field(
        "Organisation", "ID der geänderten oder gelöschten Organisation (fehlt bei einer neuen)"
    )
    organisation: Organisation | None = _field(
        "Angaben der Organisation", "vollständig, nach der Änderung (nicht beim Löschen)"
    )
    sportkomplex_id: str | None = _field(
        "Sportkomplex", "ID des geänderten oder aufgelösten Sportkomplexes (fehlt bei einem neuen)"
    )
    sportkomplex: Sportkomplex | None = _field(
        "Angaben des Sportkomplexes", "vollständig, nach der Änderung (nicht beim Auflösen)"
    )
    sportstaetten: list[str] = _field(
        "Sportstätten des Sportkomplexes",
        "IDs aller Sportstätten nach der Änderung (mindestens zwei)",
        default_factory=list,
    )
    stuetzpunkt_id: str | None = _field(
        "Stützpunkt", "ID des geänderten oder gelöschten Stützpunkts (fehlt bei einem neuen)"
    )
    stuetzpunkt: Stuetzpunkt | None = _field(
        "Angaben des Stützpunkts",
        "vollständig, nach der Änderung, mit Sportstätten und Sportkomplexen",
    )
    loeschen: bool = _field(
        "Löschen",
        "die Sportstätte mit ihren Sportanlagen löschen (bei aenderung, mit loeschgrund), die "
        "Organisation aus dem Verzeichnis entfernen, den Sportkomplex auflösen bzw. den "
        "Stützpunkt löschen",
        default=False,
    )
    loeschgrund: Loeschgrund | None = _field(
        "Grund des Löschens",
        "bei einer Sportstätte: warum es sie nicht (mehr) gibt; bei „abgerissen oder "
        "aufgegeben“ bleibt sie als stillgelegte Sportstätte erhalten, statt gelöscht zu werden",
    )
    doppelung_von: str | None = _field(
        "Doppelung von",
        "beim Grund „Doppelung“: ID der Sportstätte, die bleibt",
        pattern=UUID_MUSTER,
    )
    stillgelegt_seit: Jahr | None = _field(
        "Stillgelegt seit",
        "beim Grund „abgerissen oder aufgegeben“: Jahr des Abrisses bzw. der Schließung, wenn "
        "bekannt",
    )
    neue_organisationen: list[Organisation] = _field(
        "Neue Organisationen",
        "trägt der Vorschlag mit ein, z. B. den Betreiber einer neuen Sportstätte (jede Art); "
        "steht der Name schon im Verzeichnis, gibt es nur eine Warnung",
        default_factory=list,
    )
    neue_sportstaetten: list[NeueSportstaette] = _field(
        "Neue Sportstätten",
        "bei sportkomplex und stuetzpunkt: neue Sportstätten mit ihren Anlagen; `sportstaetten` "
        "bzw. `stuetzpunkt.sportstaetten` nennen sie mit ihrem `ref`",
        default_factory=list,
    )
    neuer_sportkomplex: Sportkomplex | None = _field(
        "Neuer Sportkomplex",
        "bei neu und aenderung: neuer Sportkomplex der Sportstätte; weitere vorhandene "
        "Sportstätten des Komplexes in `sportstaetten`",
    )
    quelle: Datenquelle | None = _field("Datenquelle", "bei quelle: z. B. alkis, schulen")
    eintrag: str | None = _field(
        "Eintrag in der Quelle", "bei quelle schulen: die Schulnummer (bei alkis keiner)"
    )
    befund: Befund | None = _field(
        "Befund",
        "bei quelle: was am Eintrag der Datenquelle nicht stimmt bzw. wozu er gehört "
        "(je Quelle eigene, QUELLEN)",
    )
    bezugspunkt: Bezugspunkt | None = _field(
        "Bezugspunkt",
        "bei quelle alkis: Punkt des Eintrags in der Datenquelle; der Befund gilt für ihren "
        "Eintrag in höchstens PRUEFUNG.quelle_m Abstand; bei schulen: die richtige Lage "
        "(Befund „Lage korrigiert“)",
    )
    geaendert: list[str] = _field("Geänderte Felder", default_factory=list)
    gemeinde: str | None = _field("Gemeinde", "Regionalschlüssel der Gemeinde an der Lage")
    dubletten_geprueft: list[str] = _field(
        "Geprüfte Doppelungen",
        "IDs ähnlicher Sportstätten, die als verschieden bestätigt wurden",
        default_factory=list,
    )

    def _quelle_pruefen(self) -> None:
        if not (self.quelle and self.befund):
            raise ValueError("quelle: quelle und befund nötig")
        q = QUELLEN[self.quelle]
        if self.befund not in q["befunde"]:
            erlaubt = ", ".join(q["befunde"])
            raise ValueError(
                f"quelle {self.quelle}: befund „{self.befund}“ passt nicht ({erlaubt})"
            )
        if (self.befund == q["zuordnung"]) != bool(self.sportstaette_id):
            raise ValueError(f"quelle: sportstaette_id genau beim Befund „{q['zuordnung']}“")
        if not q["eintrag"]:  # der Befund hängt am Bezugspunkt
            if not self.bezugspunkt or self.eintrag:
                raise ValueError(f"quelle {self.quelle}: bezugspunkt nötig, kein eintrag")
            return
        if not self.eintrag:
            raise ValueError(f"quelle {self.quelle}: eintrag ({q['eintrag']}) nötig")
        if (self.befund == q["lage"]) != bool(self.bezugspunkt):
            raise ValueError(f"quelle {self.quelle}: bezugspunkt genau beim Befund „{q['lage']}“")

    @model_validator(mode="after")
    def _passt_zur_art(self):
        refs = [n.ref for n in self.neue_sportstaetten]
        if refs and self.art not in ("sportkomplex", "stuetzpunkt"):
            raise ValueError(f"{self.art}: neue_sportstaetten nur bei sportkomplex und stuetzpunkt")
        if len(set(refs)) != len(refs):
            raise ValueError("neue_sportstaetten: ref doppelt")
        genannt = set(self.sportstaetten) | set(
            self.stuetzpunkt.sportstaetten if self.stuetzpunkt else []
        )
        if fehlt := [r for r in refs if r not in genannt]:
            raise ValueError(f"neue_sportstaetten: {', '.join(fehlt)} gehört nirgends dazu")
        if self.neuer_sportkomplex is not None and self.art not in ("neu", "aenderung"):
            raise ValueError(f"{self.art}: neuer_sportkomplex nur bei neu und aenderung")
        if self.art == "quelle":
            self._quelle_pruefen()
            return self
        if self.quelle or self.befund or self.bezugspunkt or self.eintrag:
            raise ValueError(f"{self.art}: quelle, befund, eintrag und bezugspunkt nur bei quelle")
        if self.art == "neu" and (self.sportstaette is None or self.anlagen is None):
            raise ValueError("neu: sportstaette und anlagen nötig")
        if self.art == "stuetzpunkt":
            if self.loeschen and not self.stuetzpunkt_id:
                raise ValueError("stuetzpunkt: zum Löschen stuetzpunkt_id nötig")
            if not self.loeschen and self.stuetzpunkt is None:
                raise ValueError("stuetzpunkt: stuetzpunkt nötig")
            if not self.loeschen and not (
                self.stuetzpunkt.sportstaetten or self.stuetzpunkt.sportkomplexe
            ):
                raise ValueError(
                    "stuetzpunkt: mindestens eine Sportstätte oder ein Sportkomplex nötig"
                )
            return self
        if self.art == "sportkomplex":
            if self.loeschen and not self.sportkomplex_id:
                raise ValueError("sportkomplex: zum Auflösen sportkomplex_id nötig")
            if not self.loeschen and self.sportkomplex is None:
                raise ValueError("sportkomplex: sportkomplex nötig")
            if not self.loeschen and len(set(self.sportstaetten)) < 2:
                raise ValueError("sportkomplex: mindestens zwei Sportstätten nötig")
            return self
        if self.art == "organisation":
            if self.loeschen and not self.organisation_id:
                raise ValueError("organisation: zum Löschen organisation_id nötig")
            if not self.loeschen and self.organisation is None:
                raise ValueError("organisation: organisation nötig")
            return self
        if self.art != "neu" and not self.sportstaette_id:
            raise ValueError(f"{self.art}: sportstaette_id nötig")
        if self.loeschen:
            if self.art != "aenderung":
                raise ValueError(f"{self.art}: loeschen nur bei aenderung")
            if not self.loeschgrund:
                raise ValueError("aenderung: zum Löschen loeschgrund nötig")
            if self.loeschgrund == LOESCHGRUENDE[1] and not self.doppelung_von:
                raise ValueError("aenderung: bei Doppelung doppelung_von nötig")
            if self.doppelung_von and self.doppelung_von == self.sportstaette_id:
                raise ValueError("aenderung: doppelung_von ist die Sportstätte selbst")
            if self.stillgelegt_seit and self.loeschgrund != LOESCHGRUENDE[0]:
                raise ValueError(f"aenderung: stillgelegt_seit nur beim Grund „{LOESCHGRUENDE[0]}“")
            return self
        if self.loeschgrund or self.doppelung_von or self.stillgelegt_seit:
            raise ValueError("loeschgrund, doppelung_von und stillgelegt_seit nur beim Löschen")
        if self.art == "aenderung" and self.sportstaette is None:
            raise ValueError("aenderung: sportstaette nötig")
        if self.art == "anlagen" and self.anlagen is None:
            raise ValueError("anlagen: anlagen nötig")
        return self
