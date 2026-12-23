"""Schreibweisen der Anlagentypen bereinigen (Einlesen von Exporten und Altdaten).

Die Typen und ihre Gruppen gehören zur fachlichen Definition (linkml/sportstaetten.yaml).
Exporte schreiben dieselbe Anlage oft verschieden ("Großspielfeld (ab 5.000 m²)",
"Nichtnormiertes Spielfeld"); `typ` macht daraus einen einheitlichen Typ. Unbekannte
Bezeichnungen bleiben, wie sie sind; `gruppe` ordnet sie über Stichwörter ein oder unter
„Weitere“.
"""

from __future__ import annotations

import re

from .definition import ANLAGENGRUPPE_VON


def _schluessel(text: str) -> str:
    return re.sub(r"\s+", "", text.lower())


# Schreibweisen des Atlas → Typ (Schlüssel: klein, ohne Leerzeichen, siehe _schluessel)
_VARIANTEN = {
    "großspielfeld(ab5.000m²)": "Großspielfeld",
    "paddleplatz": "Padelplatz",  # bis Dezember 2026 so geschrieben
    "kleinspielfeld(<5.000m²)": "Kleinspielfeld",
    "nichtnormiertesspielfeld": "Nicht normiertes Spielfeld",
    "beachvolleyballfeld": "Beachvolleyballfeld",
    "sporthallegrößeunbekannt": "Sporthalle (Größe unbekannt)",
    # Typen, die es bis Dezember 2026 gab (zusammengelegt oder umbenannt wie in dsa-definition)
    "sport-turnhalle": "Sporthalle (Größe unbekannt)",
    "sport-/turnhalle": "Sporthalle (Größe unbekannt)",
    "übungsraum": "Kurs-/Übungsraum",
    "gerätebereich": "Kraftraum",
    "rennbahn": "Pferde-Rennbahn",
    "fahrparcours": "Pferde-Fahrparcours",
    "sport-/turnhalleuntermaßig(größeiundii)": "Sport-/Turnhalle untermaßig",
    "einfach-sporthalleohnetrennvorhang(größeiii)": "Einfachsporthalle",
    "einfach-sporthalle": "Einfachsporthalle",
    "zweifach-sporthalle(größeiv)": "Zweifachsporthalle",
    "zweifach-sporthalle": "Zweifachsporthalle",
    "dreifach-sporthalle(größev)": "Dreifachsporthalle",
    "dreifach-sporthalle": "Dreifachsporthalle",
    "großsporthalle(größevi)": "Großsporthalle",
    "kurs-/übungsraum": "Kurs-/Übungsraum",
    "weit-,dreisprunganlage": "Weit- und Dreisprunganlage",
    "diskus-,hammerwurfanlage": "Diskus- und Hammerwurfanlage",
    "wassergraben-,hindernislauf": "Hindernislauf mit Wassergraben",
    "wassergrabenhindernislauf": "Hindernislauf mit Wassergraben",
    "führ-undlogierplatz": "Führ- und Longierplatz",
    "führ-undlogierhalle": "Führ- und Longierhalle",
    "bahnengolf(minigolf)": "Bahnengolf",
    "golfsportstätte": "Golfplatz",
    "eissportanlage(ungedeckt)": "Eissportanlage ungedeckt",
    "sporthalle(sondermaßenichtdin-gerecht)": "Sporthalle Sondermaße",
    "squaschhalle": "Squashhalle",
    "freilufthalle(kalthalle)": "Freilufthalle",
    "spielfeld(polo)": "Polofeld",
}
# Typen ohne eigene Variante, aber in anderer Groß-/Kleinschreibung
_VARIANTEN.update({_schluessel(t): t for t in ANLAGENGRUPPE_VON})

# Für Bezeichnungen, die keiner kennt: Gruppe über Stichwörter
_STICHWOERTER = (
    (r"tennis", "tennis"),
    (r"bad\b|becken|schwimm", "bad"),
    (r"reit|pferd|longier", "reiten"),
    (r"schieß|schiess|bogen", "schiessen"),
    (r"halle|raum", "halle"),
    (r"sprung|wurf|stoß|laufbahn|leichtathletik", "leichtathletik"),
    (r"spielfeld|platz|court", "spielfeld"),
    (r"eis|ski|rodel", "winter"),
)


def typ(bezeichnung: str) -> str:
    """Einheitlicher Typ einer Anlage; unbekannte Bezeichnungen bleiben (bereinigt) erhalten."""
    text = re.sub(r"\s+", " ", (bezeichnung or "").strip())
    return _VARIANTEN.get(_schluessel(text), text)


def gruppe(anlagentyp: str) -> str:
    """Gruppe eines Typs (siehe definition.ANLAGENGRUPPEN) – bekannte Typen fest, sonst über Stichwörter."""
    if anlagentyp in ANLAGENGRUPPE_VON:
        return ANLAGENGRUPPE_VON[anlagentyp]
    klein = anlagentyp.lower()
    for muster, g in _STICHWOERTER:
        if re.search(muster, klein):
            return g
    return "weitere"


def zusammenfuegen(bezeichnungen: list[str]) -> list[str]:
    """Teile mit Bindestrich am Ende gehören zum nächsten ("Weit-", "Dreisprunganlage")."""
    out: list[str] = []
    for b in bezeichnungen:
        b = (b or "").strip()
        if not b:
            continue
        if out and out[-1].endswith("-"):
            out[-1] = f"{out[-1]}, {b}"
        else:
            out.append(b)
    return out
