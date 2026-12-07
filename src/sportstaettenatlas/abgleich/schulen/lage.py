"""Lage der Schulen aus ihrer Adresse: Nominatim (OpenStreetMap), höchstens eine Anfrage je
Sekunde (Nutzungsregeln des Dienstes), mit User-Agent (Kontakt aus SPORTSTAETTENATLAS_KONTAKT).

Erst die Adresse (Straße, PLZ, Ort), sonst Name der Schule mit PLZ und Ort. Jede Antwort – auch
„nicht gefunden“ – steht im Zwischenspeicher (results/cache/schulen_lage.json, Schlüssel aus der
Adresse); ein neuer Lauf fragt nur Adressen an, die dort fehlen. `--fehlende` fragt zusätzlich die
nicht gefundenen erneut an, `--neu` alle.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable
from pathlib import Path

from ...hilfen import USER_AGENT

NOMINATIM = "https://nominatim.openstreetmap.org/search"
PAUSE_S = 1.1  # etwas mehr als eine Sekunde zwischen zwei Anfragen
# Wartezeiten (s) vor erneuten Versuchen, wenn der Dienst kurz nicht antwortet (503, Zeitüberschreitung)
WARTEN_S = (10, 30, 60)
SPEICHERN_ALLE = 25  # Zwischenspeicher alle so viele Adressen schreiben
AUFGEBEN_NACH = 3  # so viele Adressen hintereinander ohne Antwort: Lauf abbrechen (Dienst gestört)


class Voruebergehend(Exception):
    """Der Dienst antwortet gerade nicht (429, 5xx, Zeitüberschreitung, Verbindung)."""


QUELLENVERMERK = "Lage: © OpenStreetMap-Mitwirkende (ODbL), über Nominatim"


def _strasse(s: str) -> str:
    """„Schillerring 5 - 7“ → „Schillerring 5“ (Nominatim findet Hausnummernbereiche schlecht)."""
    return re.sub(r"(\d+\s*[a-zA-Z]?)\s*[-–/]\s*\d+\s*[a-zA-Z]?\s*$", r"\1", s.strip()).strip()


def schluessel(s: dict) -> str:
    return "|".join((s.get("strasse") or "", s.get("plz") or "", s.get("ort") or "")).lower()


def nominatim(params: dict) -> list[dict]:
    """Eine Anfrage an Nominatim (JSON-Liste der Treffer)."""
    import requests

    try:
        r = requests.get(
            NOMINATIM,
            params={**params, "format": "jsonv2", "limit": 1, "countrycodes": "de"},
            headers={"User-Agent": USER_AGENT},
            timeout=30,
        )
    except (requests.Timeout, requests.ConnectionError) as exc:
        raise Voruebergehend(str(exc)) from None
    if r.status_code == 429 or r.status_code >= 500:
        raise Voruebergehend(f"HTTP {r.status_code}")
    r.raise_for_status()  # z. B. 403: gesperrt – nicht weiter versuchen
    return r.json()


def finde_lagen(
    schulen: list[dict],
    cache: Path,
    abfrage: Callable[[dict], list[dict]] = nominatim,
    pause: float = PAUSE_S,
    neu: bool = False,
    fehlende: bool = False,
    melde: Callable[[str], None] = print,
    fortschritt: bool = False,
) -> dict[str, dict | None]:
    """Adresse → {lat, lon, lage_quelle} oder None (nicht gefunden), für alle Schulen.

    Angefragt werden die Adressen, die im Zwischenspeicher fehlen; mit `fehlende` auch die dort
    als „nicht gefunden“ vermerkten, mit `neu` alle. Der Zwischenspeicher wird alle
    SPEICHERN_ALLE Adressen und am Ende fortgeschrieben (auch bei Abbruch); bisherige Einträge
    bleiben stehen, bis eine neue Antwort sie ersetzt – ein abgebrochener Lauf verliert nichts.
    Antwortet der Dienst kurz nicht, wird nach WARTEN_S erneut gefragt; bleibt eine Adresse ohne
    Antwort, bleibt ihr alter Eintrag (oder sie fehlt, dann fragt der nächste Lauf sie wieder an).
    Nach AUFGEBEN_NACH solchen Adressen hintereinander endet der Lauf vorzeitig.
    Mit `fortschritt` ein Balken (tqdm, auf stderr) mit gefundenen und nicht gefundenen."""
    gespeichert: dict = json.loads(cache.read_text("utf-8")) if cache.exists() else {}
    nach = {schluessel(s): s for s in schulen}
    offen = [
        k for k in nach if neu or k not in gespeichert or (fehlende and gespeichert[k] is None)
    ]
    if offen:
        melde(f"    {len(offen)} Adressen anfragen (etwa {len(offen) * pause / 60:.0f} min) …")
    balken = None
    if fortschritt and offen:
        from tqdm import tqdm

        balken = tqdm(
            total=len(offen), desc="Lage", unit=" Adr.", dynamic_ncols=True, smoothing=0.05
        )
    ausgabe = balken.write if balken is not None else melde
    letzte = 0.0
    gefunden = ohne_antwort = hintereinander = 0

    def frage(params: dict) -> list[dict]:
        nonlocal letzte
        for i in range(len(WARTEN_S) + 1):
            time.sleep(max(0.0, letzte + pause - time.monotonic()))
            letzte = time.monotonic()
            try:
                return abfrage(params)
            except Voruebergehend as exc:
                if i == len(WARTEN_S):
                    raise
                ausgabe(f"    Nominatim antwortet nicht ({exc}) – neuer Versuch in {WARTEN_S[i]} s")
                time.sleep(WARTEN_S[i] * pause / PAUSE_S)  # in Tests mit pause=0 ohne Warten
        raise AssertionError("unerreichbar")

    def speichere() -> None:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(gespeichert, ensure_ascii=False, indent=0), "utf-8")

    try:
        for n, k in enumerate(offen, 1):
            s = nach[k]
            versuche = []
            if strasse := _strasse(s["strasse"]):
                versuche.append(
                    ({"street": strasse, "postalcode": s["plz"], "city": s["ort"]}, "Adresse")
                )
            if s["name"]:
                versuche.append(({"q": f"{s['name']}, {s['plz']} {s['ort']}"}, "Name"))
            treffer = None
            try:
                for params, art in versuche:
                    if antwort := frage(params):
                        t = antwort[0]
                        treffer = {
                            "lat": round(float(t["lat"]), 6),
                            "lon": round(float(t["lon"]), 6),
                            "lage_quelle": art,
                        }
                        break
            except Voruebergehend:
                ohne_antwort += 1
                hintereinander += 1
            else:
                hintereinander = 0
                gespeichert[k] = treffer
                gefunden += treffer is not None
            if balken is not None:
                balken.update()
                balken.set_postfix(
                    gefunden=gefunden,
                    nicht=balken.n - gefunden - ohne_antwort,
                    ohne_antwort=ohne_antwort,
                    refresh=False,
                )
            if n % SPEICHERN_ALLE == 0:
                speichere()
            if hintereinander >= AUFGEBEN_NACH:
                ausgabe(
                    f"    Nominatim antwortet seit {hintereinander} Adressen nicht – Abbruch. "
                    "Das Bisherige ist gespeichert; später einfach erneut starten."
                )
                break
    finally:
        if offen:
            speichere()
        if balken is not None:
            balken.close()
    if ohne_antwort:
        melde(f"    {ohne_antwort} Adressen ohne Antwort – beim nächsten Lauf erneut angefragt.")
    return {k: gespeichert.get(k) for k in nach}
