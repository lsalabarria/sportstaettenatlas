"""Vorschläge aus einem LimeSurvey-Export in daten/ übernehmen (Befehl `vorschlaege`).

Der Export ist eine CSV mit einer Zeile je Antwort; die Spalte „Vorschlag …“ enthält das JSON,
das das Formular der Webseite schreibt (modell.Vorschlag). Übernommen wird in der Reihenfolge
der Antwort-ID:

- neu:          neue Sportstätte mit ihren Anlagen
- aenderung:    die geänderten Felder (`geaendert`) der Sportstätte; ein Feld, das dort steht,
                aber fehlt, wird geleert; dazu, wenn angegeben, ihre Anlagen wie bei „anlagen“.
                Mit `loeschen` wird die Sportstätte mit ihren Anlagen gelöscht (Grund in
                `loeschgrund`, mit Datum nach daten/entfernt.csv wie bei `entfernen`);
                Stützpunkte verlieren sie, bei einer Doppelung nennen sie die, die bleibt
- anlagen:      die genannten Anlagen, neue dazu, `entfernte_anlagen` gelöscht. Vorhandene über
                die Kurz-ID: mit `anlagen_geaendert` nur die dort genannten Felder, sonst ganz
                ersetzt (Felder, die das Formular nicht kennt, z. B. Förderungen, bleiben)
- organisation: Organisation anlegen, die geänderten Felder ändern oder löschen
- sportkomplex: Sportkomplex anlegen oder seine geänderten Felder ändern; die genannten
                Sportstätten bekommen ihn in `sportkomplex`, bisherige, die fehlen, verlieren
                ihn; `loeschen` löst ihn auf (Datei weg, Verweise entfernt)
- stuetzpunkt:  Stützpunkt anlegen, seine geänderten Felder ändern (auch die Listen der
                Sportstätten und Sportkomplexe) oder löschen
- quelle:       Befund zu einem Eintrag einer Datenquelle (ALKIS, Schulen) – eine Zeile in
                daten/abgleich/<quelle>.csv (datum, befund, Bezugspunkt bzw. Schulnummer,
                sportstaette_id, Antwort-ID); der Abgleich wendet ihn an. An den Sportstätten
                ändert sich nichts.

Jeder Vorschlag kann weitere neue Objekte mitbringen: `neue_organisationen` (angelegt, wenn
der Name noch nicht im Verzeichnis steht, sonst eine Warnung), `neue_sportstaetten` bei
Sportkomplex und Stützpunkt (ihre `ref` in den Listen wird zur neuen ID) und
`neuer_sportkomplex` bei neu und aenderung (mit der Sportstätte und denen in `sportstaetten`).

Eine Änderung überschreibt den Wert in daten/. Setzen zwei Vorschläge im Export dasselbe Feld
verschieden, gibt es eine Warnung, und beide Antworten stehen in `konflikte` (die Vorschlagskarte
zeigt das). Bei Text steht dann „a|b“ (mit | getrennt) im Feld; bei Zahlen, Listen und Objekten
bleibt der erste Wert, damit das Feld zum Modell passt. Übernommene
Antwort-IDs stehen in daten/vorschlaege_uebernommen.txt und werden beim nächsten Mal
übersprungen. Abgelehnte Antwort-IDs stehen entsprechend in daten/vorschlaege_abgelehnt.txt
und werden ebenso übersprungen. Die Spalte „Kommentar“ wird nur angezeigt, nie gespeichert.
"""

from __future__ import annotations

import datetime
import json
import shutil
import uuid
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from ..bestand import (
    OHNE_KREIS,
    STILLGELEGT,
    _laender,
    _lies_ordner,
    _staetten_ordner,
    aufteilen,
    befunde_pfad,
    bereinigen,
    ergaenze_befunde,
    finde_organisation,
    komplex_dateien,
    lies_befunde,
    lies_bestand,
    lies_organisationen,
    lies_sportkomplexe,
    lies_stuetzpunkte,
    loesche_stuetzpunkt,
    org_schluessel,
    org_verzeichnis,
    organisation_id,
    schreibe_bestand,
    schreibe_organisation,
    schreibe_sportkomplex,
    schreibe_stuetzpunkt,
    setze_datenstand,
    sportkomplexe_einordnen,
    stillgelegte_einordnen,
    stillgelegte_ordner,
    stilllegen,
)
from ..hilfen import land as aktuelles_land
from ..modell import LOESCHGRUENDE, QUELLEN, Sportanlage, Vorschlag, pruefe, werte
from ..modell import anlagen as anlagen_typen

UEBERNOMMEN = "vorschlaege_uebernommen.txt"
ABGELEHNT = "vorschlaege_abgelehnt.txt"
_NAMENSRAUM = uuid.UUID("5d0c7a52-6b8e-4c1f-9a3e-2f4b8c6d1e07")
_FEST = ("id",)  # bleibt beim Ersetzen einer Anlage
# Felder einer Anlage, die das Formular nicht kennt – oder nicht kannte, als es noch ohne
# anlagen_geaendert schickte (Sanierungen, Förderungen): bleiben beim Ersetzen, wenn sie fehlen
_NICHT_IM_FORMULAR = frozenset(
    k
    for k, f in Sportanlage.model_fields.items()
    if isinstance(f.json_schema_extra, dict) and f.json_schema_extra.get("formular") is False
) | {"sanierungen", "foerderungen"}


@dataclass
class Antwort:
    id: str
    vorschlag: dict
    kommentar: str = ""


@dataclass
class Ergebnis:
    uebernommen: Counter = field(default_factory=Counter)  # Art → Anzahl
    uebersprungen: int = 0  # schon früher übernommen oder abgelehnt, oder nicht in --nur
    abgelehnt: list[str] = field(default_factory=list)  # jetzt abgelehnte Antworten (--ablehnen)
    warnungen: list[str] = field(default_factory=list)
    kommentare: list[tuple[str, str]] = field(default_factory=list)
    neue_ids: list[str] = field(default_factory=list)
    # Antwort → IDs der Sportstätten, Anlagen, Organisationen, Sportkomplexe und Stützpunkte,
    # die sie geändert, angelegt oder gelöscht hat (für regelfolgen.py)
    beruehrt: dict[str, set[str]] = field(default_factory=dict)
    titel: dict[str, str] = field(default_factory=dict)  # Antwort → „Art „Name““
    geloescht: list[tuple[str, str, str]] = field(default_factory=list)  # (ID, Name, Grund)
    befunde: list[tuple[str, dict]] = field(default_factory=list)  # (Quelle, Zeile der CSV)
    # Antwort → Antworten, die dasselbe Feld anders setzen (Widerspruch im selben Export)
    konflikte: dict[str, set[str]] = field(default_factory=dict)
    # nach daten/stillgelegt/ verschoben (Löschgrund „abgerissen oder aufgegeben“ oder
    # Betriebsstatus „stillgelegt/geschlossen“) und von dort zurück (wieder in Betrieb)
    stillgelegt: list[str] = field(default_factory=list)
    zurueck: list[str] = field(default_factory=list)
    datenstand: str = ""  # neuer Tag in daten/datenstand.txt (nur beim Schreiben)


def lies_export(pfad: Path) -> list[Antwort]:
    """LimeSurvey-Export (CSV) → Antworten mit Vorschlag, nach Antwort-ID sortiert."""
    zeilen = werte.zeilen(werte.text(Path(pfad).read_bytes()))
    if not zeilen:
        return []
    kopf = list(zeilen[0])

    def spalte(*anfaenge: str) -> str | None:
        return next((k for k in kopf if k and k.strip().lower().startswith(anfaenge)), None)

    s_id, s_vorschlag = spalte("antwort id", "id"), spalte("vorschlag", "data")
    s_kommentar = spalte("kommentar")
    if not s_id or not s_vorschlag:
        raise ValueError(f"{Path(pfad).name}: Spalten „Antwort ID“ und „Vorschlag“ nicht gefunden")
    out = []
    for z in zeilen:
        text = (z.get(s_vorschlag) or "").strip()
        if not text:
            continue
        try:
            v = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Antwort {z.get(s_id)}: Vorschlag ist kein JSON ({exc})") from None
        kommentar = (z.get(s_kommentar) or "").strip() if s_kommentar else ""
        out.append(Antwort(str(z.get(s_id) or "").strip(), v, kommentar))
    return sorted(out, key=lambda a: (len(a.id), a.id))


def _text(w) -> str:
    if w is None:
        return ""
    if isinstance(w, list):
        return "; ".join(map(str, w))
    if isinstance(w, dict):
        return json.dumps(w, ensure_ascii=False, separators=(",", ":"))
    return str(w)


def _titel(v: dict) -> str:
    """Kurz, wofür eine Antwort ist: Art und Name (für die Ausgabe)."""
    art = v.get("art", "?")
    if art == "quelle":
        ziel = f" → {v['sportstaette_id'][:8]}" if v.get("sportstaette_id") else ""
        wo = f" {v['eintrag']}" if v.get("eintrag") else ""
        return f"quelle {v.get('quelle')}{wo}: {v.get('befund')}{ziel}"
    objekt: dict = next(
        (
            v[k]
            for k in ("sportstaette", "organisation", "sportkomplex", "stuetzpunkt")
            if isinstance(v.get(k), dict)
        ),
        {},
    )
    name = objekt.get("name") or ""
    return (
        f"{art}{' „' + str(name) + '“' if name else ''}{' (löschen)' if v.get('loeschen') else ''}"
    )


class _Uebernahme:
    """Hält die berührten Sportstätten und Organisationen und merkt sich je Feld, welche
    Vorschläge es gesetzt haben – für die Kennzeichnung „a|b“."""

    def __init__(self, daten: Path, e: Ergebnis):
        self.daten = daten
        self.e = e
        self.vorhanden = {
            k: v for land in _laender(daten) for k, v in _staetten_ordner(land).items()
        }
        self.stillgelegte = stillgelegte_ordner(daten)  # ID → Ordner in daten/stillgelegt/
        # gelöscht mit Grund „abgerissen oder aufgegeben“ → Jahr (stillgelegt_seit) oder None
        self.stilllegen: dict[str, int | None] = {}
        self.staetten: dict[str, dict] = {}  # id → Sportstätte mit "anlagen"
        self.neu: set[str] = set()
        self.entfernt: dict[str, set[str]] = {}  # Sportstätte → IDs entfernter Anlagen
        self.orgs: dict[str, dict | None] = {}  # id → Organisation; None: löschen
        self.komplexe: dict[str, dict | None] = {}  # id → Sportkomplex; None: auflösen
        self.stuetzpunkte: dict[str, dict | None] = {}  # id → Stützpunkt; None: löschen
        self.geloescht: dict[str, tuple[str, str, int]] = {}  # Sportstätte → (Name, Grund, Anlagen)
        self._mitglieder: dict[str, set[str]] | None = None  # Komplex → Sportstätten in daten/
        self._verzeichnis: dict[str, dict] | None = None  # Name → Organisation (mit neuen)
        self.gesetzt: dict[tuple[str, str], list[tuple[str, object]]] = {}
        self.befunde: list[tuple[str, dict]] = []  # (Quelle, Zeile)

    def setze(self, ziel: str, obj: dict, pfad: str, w, antwort: str, name: str) -> None:
        werte_ = self.gesetzt.setdefault((ziel, pfad), [])
        if any(_text(x) == _text(w) for _, x in werte_):
            return
        werte_.append((antwort, w))
        if len(werte_) == 1:
            werte.setze(obj, pfad, w)
            return
        antworten = [a for a, _ in werte_]
        for a in antworten:
            self.e.konflikte.setdefault(a, set()).update(x for x in antworten if x != a)
        quellen = ", ".join(antworten)
        if all(x is None or isinstance(x, str) for _, x in werte_):  # Text: beide Werte
            werte.setze(obj, pfad, "|".join(_text(x) for _, x in werte_))
            wie = "„" + "|".join(_text(x) for _, x in werte_) + "“ eingetragen"
        else:  # Zahl, Liste, Objekt: „a|b“ passte nicht zum Modell – der erste Wert bleibt
            erster, x0 = werte_[0]
            werte.setze(obj, pfad, x0)
            wie = (
                f"„{_text(x0)}“ (Antwort {erster}) bleibt, "
                + ", ".join(f"„{_text(x)}“ (Antwort {a})" for a, x in werte_[1:])
                + " nicht eingetragen"
            )
        self.e.warnungen.append(f"Antworten {quellen}: {name}, {pfad} widersprüchlich – {wie}")

    def abdruck(self) -> dict[str, str]:
        """Stand aller berührten Objekte (ID → JSON), um zu sehen, was eine Antwort ändert."""
        out = {}
        for d in (self.staetten, self.orgs, self.komplexe, self.stuetzpunkte):
            for k, o in d.items():
                out[k] = json.dumps(o, sort_keys=True, ensure_ascii=False, default=str)
                for x in (o or {}).get("anlagen") or []:  # Anlagen einzeln (eigene Dateien)
                    out[str(x.get("id"))] = json.dumps(
                        x, sort_keys=True, ensure_ascii=False, default=str
                    )
        out |= {sid: "gelöscht" for sid in self.geloescht}
        return out

    def geaendert_seit(self, vorher: dict[str, str]) -> set[str]:
        jetzt = self.abdruck()
        return {k for k in jetzt.keys() | vorher.keys() if jetzt.get(k) != vorher.get(k)}

    def fehlt(self, sid: str) -> str:
        if sid in self.stillgelegte:
            return f"Sportstätte {sid} ist stillgelegt ({STILLGELEGT}/)"
        return f"Sportstätte {sid} fehlt"

    def staette(self, sid: str) -> dict | None:
        if sid in self.geloescht:
            return None
        if sid not in self.staetten and sid in self.vorhanden:
            self.staetten[sid] = _lies_ordner(self.vorhanden[sid])
        return self.staetten.get(sid)

    # --- je Art ---

    def neu_anlegen(self, a: Antwort, v: dict) -> None:
        self._neue_staette(a, f"limesurvey/{a.id}", v["sportstaette"], v.get("anlagen") or [])
        if v.get("neuer_sportkomplex"):
            self._neuer_komplex(a, v, str(uuid.uuid5(_NAMENSRAUM, f"limesurvey/{a.id}")))

    def _neue_staette(self, a: Antwort, schluessel: str, angaben: dict, anlagen: list) -> str:
        """Neue Sportstätte (ID aus Antwort und `schluessel`); gibt es sie schon (z. B. mit
        --alle), werden ihre Felder gesetzt. Liefert die ID."""
        sid = str(uuid.uuid5(_NAMENSRAUM, schluessel))
        st = self.staette(sid)
        if st is None:
            anlagen = [
                {**x, "id": str(uuid.uuid5(_NAMENSRAUM, f"{schluessel}/{i}"))}
                for i, x in enumerate(anlagen)
            ]
            self.staetten[sid] = {**angaben, "id": sid, "anlagen": anlagen}
            self.neu.add(sid)
            self.e.neue_ids.append(sid)
        else:
            self._felder(a, st, angaben, None)
        return sid

    def neue_sportstaetten(self, a: Antwort, v: dict) -> None:
        """Neue Sportstätten eines Sportkomplexes oder Stützpunkts anlegen und ihre `ref` in
        den Listen durch die ID ersetzen."""
        ids = {
            n["ref"]: self._neue_staette(
                a, f"limesurvey/{a.id}/{n['ref']}", n["sportstaette"], n.get("anlagen") or []
            )
            for n in v.get("neue_sportstaetten") or []
        }
        if not ids:
            return
        v["sportstaetten"] = [ids.get(x, x) for x in v.get("sportstaetten") or []]
        if v.get("stuetzpunkt"):
            sp = v["stuetzpunkt"]
            sp["sportstaetten"] = [ids.get(x, x) for x in sp.get("sportstaetten") or []]

    def neue_organisationen(self, a: Antwort, v: dict) -> None:
        """Mit eingetragene Organisationen anlegen; steht der Name (auch eine weitere
        Schreibweise) schon im Verzeichnis, nur warnen."""
        if self._verzeichnis is None:
            self._verzeichnis = org_verzeichnis(lies_organisationen(self.daten))
        for o in v.get("neue_organisationen") or []:
            namen = [o["name"], *(o.get("weitere_namen") or [])]
            if alt := next(
                (
                    self._verzeichnis[k]
                    for n in namen
                    if (k := org_schluessel(n)) in self._verzeichnis
                ),
                None,
            ):
                self.e.warnungen.append(
                    f"Antwort {a.id}: Organisation „{o['name']}“ steht schon im Verzeichnis "
                    f"(„{alt['name']}“) – nicht neu angelegt"
                )
                continue
            oid = organisation_id(o["name"])
            neu = self.orgs[oid] = {**o, "id": oid}
            self._verzeichnis.update(org_verzeichnis([neu]))

    def _neuer_komplex(self, a: Antwort, v: dict, sid: str) -> None:
        """Neuer Sportkomplex einer neuen oder geänderten Sportstätte, mit den weiteren
        Sportstätten aus `sportstaetten`."""
        weitere = [x for x in v.get("sportstaetten") or [] if x != sid]
        self.sportkomplex(
            a, {"sportkomplex": v["neuer_sportkomplex"], "sportstaetten": [sid, *weitere]}
        )

    def aendern(self, a: Antwort, v: dict) -> None:
        if v.get("loeschen"):
            self.loesche_staette(a, v)
            return
        st = self.staette(v["sportstaette_id"])
        if st is None:
            self.e.warnungen.append(f"Antwort {a.id}: {self.fehlt(v['sportstaette_id'])}")
            return
        self._felder(a, st, v["sportstaette"], v.get("geaendert") or None)
        if v.get("anlagen") or v.get("entfernte_anlagen"):  # Anlagen im selben Vorschlag
            self.anlagen(a, v)
        if v.get("neuer_sportkomplex"):
            self._neuer_komplex(a, v, st["id"])

    def loesche_staette(self, a: Antwort, v: dict) -> None:
        """Sportstätte mit ihren Anlagen löschen; Stützpunkte verlieren sie (bei einer Doppelung
        nennen sie stattdessen die Sportstätte, die bleibt). Mit dem Grund „abgerissen oder
        aufgegeben“ kommt sie stattdessen nach daten/stillgelegt/; Stützpunkte und ihr
        Sportkomplex behalten den Verweis, den die Prüfungen dann melden."""
        sid, bleibt = v["sportstaette_id"], v.get("doppelung_von")
        st = self.staette(sid)
        if st is None:
            self.e.warnungen.append(f"Antwort {a.id}: {self.fehlt(sid)}")
            return
        name = st.get("name") or ""
        ids = {sid, *(str(x.get("id")) for x in st.get("anlagen") or [])}
        if any(z in ids for z, _ in self.gesetzt):
            self.e.warnungen.append(
                f"Antwort {a.id}: Sportstätte „{name}“ ({sid[:8]}) soll weg, ein anderer "
                "Vorschlag ändert sie – bleibt, bitte von Hand prüfen"
            )
            return
        grund = v["loeschgrund"]
        if bleibt:
            andere = self.staette(bleibt)
            if andere is None:
                self.e.warnungen.append(
                    f"Antwort {a.id}: Sportstätte {bleibt}, die bleiben soll, fehlt – "
                    f"„{name}“ nicht gelöscht"
                )
                return
            grund += f": „{andere.get('name') or ''}“ ({bleibt}) bleibt"
        if v.get("stillgelegt_seit"):
            grund += f", seit {v['stillgelegt_seit']}"
        self.staetten.pop(sid, None)
        self.neu.discard(sid)
        self.geloescht[sid] = (name, f"Vorschlag {a.id}: {grund}", len(st.get("anlagen") or []))
        self.e.geloescht.append((sid, name, grund))
        if v["loeschgrund"] == LOESCHGRUENDE[0]:  # abgerissen oder aufgegeben
            self.stilllegen[sid] = v.get("stillgelegt_seit")
            return
        alle = {x["id"]: x for x in lies_stuetzpunkte(self.daten)} | self.stuetzpunkte
        for spid, sp in alle.items():
            if sp is None or sid not in (sp.get("sportstaetten") or []):
                continue
            self.stuetzpunkte[spid] = sp
            liste = [x for x in sp["sportstaetten"] if x != sid]
            if bleibt and bleibt not in liste:
                liste.insert(sp["sportstaetten"].index(sid), bleibt)
            self.setze(spid, sp, "sportstaetten", liste, a.id, f"Stützpunkt {sp.get('name')}")
            self.e.warnungen.append(
                f"Antwort {a.id}: Stützpunkt „{sp.get('name')}“ nennt „{name}“ nicht mehr"
                + (" (stattdessen die Sportstätte, die bleibt)" if bleibt else "")
            )

    def _felder(self, a: Antwort, st: dict, neu: dict, geaendert: list[str] | None) -> None:
        if geaendert is None:  # ohne Liste: alle angegebenen Felder, die Adresse je Teil
            geaendert = []
            for k, w in neu.items():
                if k == "adresse" and isinstance(w, dict):
                    geaendert += [f"adresse.{k2}" for k2 in w]
                elif k not in ("id", "anlagen"):
                    geaendert.append(k)
        name = f"Sportstätte {st.get('name') or st['id']}"
        for pfad in geaendert:
            self.setze(st["id"], st, pfad, werte.hole(neu, pfad), a.id, name)

    def anlagen(self, a: Antwort, v: dict) -> None:
        sid = v["sportstaette_id"]
        st = self.staette(sid)
        if st is None:
            self.e.warnungen.append(f"Antwort {a.id}: {self.fehlt(sid)}")
            return

        def finde(kurz: str) -> dict | None:
            treffer = [x for x in st["anlagen"] if str(x.get("id", "")).startswith(kurz)]
            return treffer[0] if len(treffer) == 1 else None

        for i, neu in enumerate(v.get("anlagen") or []):
            kurz = str(neu.get("id") or "")
            if not kurz:
                aid = str(uuid.uuid5(_NAMENSRAUM, f"limesurvey/{a.id}/{i}"))
                if not any(x.get("id") == aid for x in st["anlagen"]):
                    st["anlagen"].append({**neu, "id": aid})
                continue
            alt = finde(kurz)
            if alt is None:
                self.e.warnungen.append(f"Antwort {a.id}: Anlage {kurz} in {sid} nicht gefunden")
                continue
            name = f"Anlage {alt.get('typ')} {kurz} ({st.get('name') or sid})"
            felder = (v.get("anlagen_geaendert") or {}).get(kurz)
            if felder is not None:  # nur die geänderten Felder
                for k in felder:
                    if k in _FEST or k not in Sportanlage.model_fields:
                        self.e.warnungen.append(f"Antwort {a.id}: {name}, Feld {k} unbekannt")
                        continue
                    self.setze(alt["id"], alt, k, neu.get(k), a.id, name)
                continue
            fest = {*_FEST, *(_NICHT_IM_FORMULAR - set(neu))}
            for k in sorted(({*alt, *neu} - fest), key=list({**alt, **neu}).index):
                self.setze(alt["id"], alt, k, neu.get(k), a.id, name)
        for kurz in v.get("entfernte_anlagen") or []:
            alt = finde(kurz)
            if alt is None:
                continue
            if any(z == alt["id"] for z, _ in self.gesetzt):
                self.e.warnungen.append(
                    f"Antwort {a.id}: Anlage {kurz} ({st.get('name') or sid}) soll weg, ein "
                    "anderer Vorschlag ändert sie – bleibt, bitte von Hand prüfen"
                )
                continue
            st["anlagen"].remove(alt)
            self.entfernt.setdefault(sid, set()).add(alt["id"])

    def organisation(self, a: Antwort, v: dict) -> None:
        oid = v.get("organisation_id") or organisation_id(v["organisation"]["name"])
        if oid not in self.orgs:
            pfad = finde_organisation(self.daten, oid)
            self.orgs[oid] = json.loads(pfad.read_text("utf-8")) if pfad else None
        if v.get("loeschen"):
            if any(z == oid for z, _ in self.gesetzt):
                self.e.warnungen.append(
                    f"Antwort {a.id}: Organisation {oid} soll weg, ein anderer Vorschlag ändert "
                    "sie – bleibt, bitte von Hand prüfen"
                )
            else:
                self.orgs[oid] = None
            return
        neu = v["organisation"]
        o = self.orgs[oid]
        if o is None:
            self.orgs[oid] = {**neu, "id": oid}
            for k in neu:
                self.gesetzt.setdefault((oid, k), []).append((a.id, neu[k]))
            return
        name = f"Organisation {o.get('name') or oid}"
        for k in v.get("geaendert") or [k for k in neu if k != "id"]:
            self.setze(oid, o, k, neu.get(k), a.id, name)

    def mitglieder(self, kid: str) -> set[str]:
        """Sportstätten mit diesem Sportkomplex: in daten/ und in diesem Lauf geändert."""
        if self._mitglieder is None:
            self._mitglieder = {}
            for d in lies_bestand(self.daten):
                if d.get("sportkomplex"):
                    self._mitglieder.setdefault(d["sportkomplex"], set()).add(d["id"])
        out = {
            sid
            for sid in self._mitglieder.get(kid, set())
            if sid not in self.geloescht
            and (sid not in self.staetten or self.staetten[sid].get("sportkomplex") == kid)
        }
        return out | {sid for sid, st in self.staetten.items() if st.get("sportkomplex") == kid}

    def sportkomplex(self, a: Antwort, v: dict) -> None:
        kid = v.get("sportkomplex_id") or str(uuid.uuid5(_NAMENSRAUM, f"limesurvey/{a.id}/komplex"))
        if kid not in self.komplexe:
            alt = {k["id"]: k for k in lies_sportkomplexe(self.daten)}.get(kid)
            self.komplexe[kid] = alt
        k = self.komplexe[kid]
        name = f"Sportkomplex {(k or v.get('sportkomplex') or {}).get('name') or kid}"
        bisher = self.mitglieder(kid)
        if v.get("loeschen"):
            if k is None:
                self.e.warnungen.append(f"Antwort {a.id}: Sportkomplex {kid} gibt es nicht")
                return
            self.komplexe[kid] = None
            for sid in sorted(bisher):
                if st := self.staette(sid):
                    self.setze(
                        sid, st, "sportkomplex", None, a.id, f"Sportstätte {st.get('name') or sid}"
                    )
            return
        neu = v["sportkomplex"]
        if k is None:
            k = self.komplexe[kid] = {**neu, "id": kid}
            for feld in neu:
                self.gesetzt.setdefault((kid, feld), []).append((a.id, neu[feld]))
        else:
            for feld in v.get("geaendert") or [x for x in neu if x != "id"]:
                self.setze(kid, k, feld, werte.hole(neu, feld), a.id, name)
        soll = set(v.get("sportstaetten") or [])
        for sid in sorted(soll | bisher):
            st = self.staette(sid)
            if st is None:
                self.e.warnungen.append(f"Antwort {a.id}: {self.fehlt(sid)} ({name})")
                continue
            w = kid if sid in soll else None
            self.setze(sid, st, "sportkomplex", w, a.id, f"Sportstätte {st.get('name') or sid}")

    def stuetzpunkt(self, a: Antwort, v: dict) -> None:
        sid = v.get("stuetzpunkt_id") or str(
            uuid.uuid5(_NAMENSRAUM, f"limesurvey/{a.id}/stuetzpunkt")
        )
        if sid not in self.stuetzpunkte:
            self.stuetzpunkte[sid] = {x["id"]: x for x in lies_stuetzpunkte(self.daten)}.get(sid)
        alt = self.stuetzpunkte[sid]
        if v.get("loeschen"):
            if alt is None:
                self.e.warnungen.append(f"Antwort {a.id}: Stützpunkt {sid} gibt es nicht")
            else:
                self.stuetzpunkte[sid] = None
            return
        neu = v["stuetzpunkt"]
        if alt is None:
            self.stuetzpunkte[sid] = {**neu, "id": sid}
            for feld in neu:
                self.gesetzt.setdefault((sid, feld), []).append((a.id, neu[feld]))
            return
        name = f"Stützpunkt {alt.get('name') or sid}"
        for feld in v.get("geaendert") or [x for x in neu if x != "id"]:
            self.setze(sid, alt, feld, werte.hole(neu, feld), a.id, name)

    def befund(self, a: Antwort, v: dict) -> None:
        """Befund zu einem Eintrag einer Datenquelle vormerken (geschrieben in schreibe)."""
        sid = v.get("sportstaette_id") or ""
        if sid and self.staette(sid) is None:
            self.e.warnungen.append(f"Antwort {a.id}: {self.fehlt(sid)} – Befund nicht übernommen")
            return
        heute = datetime.datetime.now().astimezone().date().isoformat()
        p = v.get("bezugspunkt") or {}
        zeile = {
            "datum": heute,
            "befund": v["befund"],
            "lat": p.get("lat"),
            "lon": p.get("lon"),
            "sportstaette_id": sid,
            "vorschlag": a.id,
        }
        if spalte := QUELLEN[v["quelle"]]["eintrag"]:  # z. B. schulnummer
            zeile[spalte] = v.get("eintrag") or ""
        self.befunde.append((v["quelle"], zeile))
        self.e.befunde.append((v["quelle"], zeile))

    # --- schreiben ---

    def schreibe(self, kreis_von: Callable) -> None:
        from .entfernen import protokolliere

        heute = datetime.datetime.now().astimezone().date().isoformat()
        protokoll = []
        for sid, (name, grund, n) in self.geloescht.items():
            if sid not in self.vorhanden:  # in diesem Export erst angelegt
                continue
            mit = f" (mit {n} Sportanlage{'n' if n != 1 else ''})" if n else ""
            if sid in self.stilllegen:
                stilllegen(self.daten, self.vorhanden[sid], self.stilllegen[sid])
                self.e.stillgelegt.append(sid)
                mit += f" – nach {STILLGELEGT}/"
            else:
                shutil.rmtree(self.vorhanden[sid])
            protokoll.append([heute, "Sportstätte", sid, name, grund + mit])
        if protokoll:
            protokolliere(self.daten, protokoll)
        for quelle in dict.fromkeys(q for q, _ in self.befunde):
            schon = (
                {z["vorschlag"] for z in lies_befunde(self.daten, quelle)}
                if befunde_pfad(self.daten, quelle).exists()
                else set()
            )
            ergaenze_befunde(
                self.daten,
                quelle,
                [z for q, z in self.befunde if q == quelle and z["vorschlag"] not in schon],
            )
        for sid, st in self.staetten.items():
            if sid in self.neu:
                schreibe_bestand([st], self.daten, aktuelles_land().kuerzel, kreis_von, modus="neu")
                continue
            ordner = self.vorhanden[sid]
            for aid in self.entfernt.get(sid, ()):
                (ordner / f"{aid}.json").unlink(missing_ok=True)
            for name, text in aufteilen(st).items():
                pfad = ordner / name
                if not pfad.exists() or pfad.read_text(encoding="utf-8") != text:
                    pfad.write_text(text, encoding="utf-8")
        for oid, o in self.orgs.items():
            if o is not None:
                schreibe_organisation(self.daten, o)
            elif org_datei := finde_organisation(self.daten, oid):
                org_datei.unlink()
        for sid, sp in self.stuetzpunkte.items():
            if sp is not None:
                schreibe_stuetzpunkt(self.daten, sp)
            else:
                loesche_stuetzpunkt(self.daten, sid)
        # Betriebsstatus geändert: stillgelegte nach daten/stillgelegt/, wieder geöffnete zurück
        hin, zurueck = stillgelegte_einordnen(self.daten)
        self.e.stillgelegt += hin
        self.e.zurueck += zurueck
        if not self.komplexe:
            return
        dateien = {p.stem: p for p in komplex_dateien(self.daten)}
        for kid, k in self.komplexe.items():
            if k is not None:  # erst in den bisherigen Kreis, einordnen sucht den richtigen
                alt = dateien.get(kid)
                kreis = alt.parent.parent.name if alt else OHNE_KREIS
                land = alt.parent.parent.parent.name if alt else None
                schreibe_sportkomplex(self.daten, k, kreis, land)
            elif kid in dateien:
                dateien[kid].unlink()
                if not any(dateien[kid].parent.iterdir()):
                    dateien[kid].parent.rmdir()
        sportkomplexe_einordnen(self.daten, kreis_von)


def _typen_bereinigen(v: dict) -> None:
    """Alte Schreibweisen der Anlagentypen (modell/anlagen.py) in den Anlagen eines Vorschlags
    durch den heutigen Typ ersetzen, z. B. aus Formularen vor einer Umbenennung."""
    listen = [v.get("anlagen") or []] + [
        n.get("anlagen") or [] for n in v.get("neue_sportstaetten") or []
    ]
    for anlage in (x for liste in listen for x in liste):
        if isinstance(anlage, dict) and anlage.get("typ"):
            anlage["typ"] = anlagen_typen.typ(anlage["typ"])


def uebernimm(
    antworten: list[Antwort],
    daten: Path,
    kreis_von: Callable,
    probe: bool = False,
    alle: bool = False,
    nur: set[str] | None = None,
    ablehnen: set[str] | None = None,
) -> Ergebnis:
    """Vorschläge in daten/ übernehmen (siehe oben). Mit probe wird nichts geschrieben;
    mit alle auch Antworten, die schon übernommen oder abgelehnt sind. `nur` (falls gesetzt)
    übernimmt nur diese Antworten; `ablehnen` legt diese nach vorschlaege_abgelehnt.txt (werden
    nicht übernommen und beim nächsten Mal übersprungen)."""
    daten = Path(daten)
    e = Ergebnis()
    liste = daten / UEBERNOMMEN
    liste_ab = daten / ABGELEHNT
    frueher = set(liste.read_text("utf-8").split()) if liste.exists() else set()
    abgelehnt_frueher = set(liste_ab.read_text("utf-8").split()) if liste_ab.exists() else set()
    ablehnen = set(ablehnen or ())
    u = _Uebernahme(daten, e)
    neu_uebernommen = []
    for a in antworten:
        if a.id in ablehnen:  # jetzt abgelehnt: nicht übernehmen, unten merken
            e.abgelehnt.append(a.id)
            continue
        if (a.id in frueher or a.id in abgelehnt_frueher) and not alle:
            e.uebersprungen += 1
            continue
        if nur is not None and a.id not in nur:  # nur die ausgewählten übernehmen
            e.uebersprungen += 1
            continue
        v = bereinigen(a.vorschlag, Counter())  # ohne leere Angaben und E-Mail-Adressen
        if isinstance(a.vorschlag.get("anlagen"), list):
            v.setdefault("anlagen", [])  # „keine Anlagen“ ist eine Angabe
        if fehler := pruefe(Vorschlag, v):
            e.warnungen.append(f"Antwort {a.id}: passt nicht zum Modell – " + "; ".join(fehler))
            continue
        _typen_bereinigen(v)
        art = v["art"]
        vorher = u.abdruck()
        u.neue_organisationen(a, v)
        u.neue_sportstaetten(a, v)
        {
            "neu": u.neu_anlegen,
            "aenderung": u.aendern,
            "anlagen": u.anlagen,
            "sportkomplex": u.sportkomplex,
            "stuetzpunkt": u.stuetzpunkt,
            "quelle": u.befund,
        }.get(art, u.organisation)(a, v)
        e.uebernommen[art] += 1
        e.beruehrt[a.id] = u.geaendert_seit(vorher)
        e.titel[a.id] = _titel(v)
        if a.kommentar:
            e.kommentare.append((a.id, a.kommentar))
        neu_uebernommen.append(a.id)
    if not probe:
        u.schreibe(kreis_von)
        if neu_uebernommen:
            ids = sorted(frueher | set(neu_uebernommen), key=lambda x: (len(x), x))
            liste.write_text("\n".join(ids) + "\n", encoding="utf-8")
        if e.abgelehnt:
            ids = sorted(abgelehnt_frueher | set(e.abgelehnt), key=lambda x: (len(x), x))
            liste_ab.write_text("\n".join(ids) + "\n", encoding="utf-8")
        if neu_uebernommen or e.abgelehnt:  # „Letztes Datenupdate“ auf der Webseite
            e.datenstand = setze_datenstand(daten)
    return e
