"""Lage der Schulen aus ihrer Adresse: Nominatim (OpenStreetMap), höchstens eine Anfrage je
Sekunde (Nutzungsregeln des Dienstes), mit User-Agent (Kontakt aus SPORTSTAETTENATLAS_KONTAKT).

Erst die Adresse (Straße, PLZ, Ort), sonst Name der Schule mit PLZ und Ort. Jede Antwort – auch
„nicht gefunden“ – steht im Zwischenspeicher (results/cache/schulen_lage.json, Schlüssel aus der
Adresse); ein neuer Lauf fragt nur Adressen an, die dort fehlen. `--neu` fragt alles neu an.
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
    melde: Callable[[str], None] = print,
    fortschritt: bool = False,
) -> dict[str, dict | None]:
    """Adresse → {lat, lon, lage_quelle} oder None (nicht gefunden), für alle Schulen;
    schreibt den Zwischenspeicher nach jeder Anfrage fort (ein Abbruch verliert nichts).
    Antwortet der Dienst kurz nicht, wird nach WARTEN_S erneut gefragt; bleibt eine Adresse ohne
    Antwort, kommt sie nicht in den Zwischenspeicher (der nächste Lauf fragt sie wieder an).
    Nach AUFGEBEN_NACH solchen Adressen hintereinander endet der Lauf vorzeitig.
    Mit `fortschritt` ein Balken (tqdm, auf stderr) mit gefundenen und nicht gefundenen."""
    gespeichert: dict = {} if neu or not cache.exists() else json.loads(cache.read_text("utf-8"))
    offen = list(dict.fromkeys(schluessel(s) for s in schulen if schluessel(s) not in gespeichert))
    nach = {schluessel(s): s for s in schulen}
    if offen:
        melde(f"    {len(offen)} Adressen anfragen (etwa {len(offen) * pause / 60:.0f} min) …")
    letzte = 0.0
    balken = None
    if fortschritt and offen:
        from tqdm import tqdm

        balken = tqdm(
            total=len(offen), desc="Lage", unit=" Adr.", dynamic_ncols=True, smoothing=0.05
        )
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
                text = f"    Nominatim antwortet nicht ({exc}) – neuer Versuch in {WARTEN_S[i]} s"
                (balken.write if balken is not None else melde)(text)
                time.sleep(WARTEN_S[i] * pause / PAUSE_S)  # in Tests mit pause=0 ohne Warten
        return []

    for k in offen:
        s = nach[k]
        versuche = [
            (
                {"street": _strasse(s["strasse"]), "postalcode": s["plz"], "city": s["ort"]},
                "Adresse",
            ),
            ({"q": f"{s['name']}, {s['plz']} {s['ort']}"}, "Name"),
        ]
        treffer = None
        try:
            antworten = []
            for params, art in versuche:
                if params.get("street") == "" or params.get("q", "x").startswith(","):
                    continue
                antwort = frage(params)
                antworten.append((antwort, art))
                if antwort:
                    break
        except Voruebergehend:
            ohne_antwort += 1
            hintereinander += 1
            if balken is not None:
                balken.update()
                balken.set_postfix(
                    gefunden=gefunden,
                    nicht=balken.n - gefunden - ohne_antwort,
                    ohne_antwort=ohne_antwort,
                    refresh=False,
                )
            if hintereinander >= AUFGEBEN_NACH:
                (balken.write if balken is not None else melde)(
                    f"    Nominatim antwortet seit {hintereinander} Adressen nicht – Abbruch. "
                    "Das Bisherige ist gespeichert; später einfach erneut starten."
                )
                break
            continue
        hintereinander = 0
        for antwort, art in antworten:
            if antwort:
                t = antwort[0]
                treffer = {
                    "lat": round(float(t["lat"]), 6),
                    "lon": round(float(t["lon"]), 6),
                    "lage_quelle": art,
                }
                break
        gespeichert[k] = treffer
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(gespeichert, ensure_ascii=False, indent=0), "utf-8")
        gefunden += treffer is not None
        if balken is not None:
            balken.update()
            balken.set_postfix(
                gefunden=gefunden,
                nicht=balken.n - gefunden - ohne_antwort,
                ohne_antwort=ohne_antwort,
                refresh=False,
            )
    if balken is not None:
        balken.close()
    if ohne_antwort:
        melde(f"    {ohne_antwort} Adressen ohne Antwort – beim nächsten Lauf erneut angefragt.")
    return {schluessel(s): gespeichert.get(schluessel(s)) for s in schulen}
