"""Gemeinsame Testfälle (regeln_faelle.json) auf der Python-Seite, auch der Hinweis-Regeln; test_web.py prüft dieselben
Fälle im Formular. So können Python und JavaScript nicht unbemerkt auseinanderlaufen."""

import json
from pathlib import Path

import pytest

from sportstaettenatlas import modell
from sportstaettenatlas.bestand.pruefung import (
    Gebiete,
    abstand_m,
    aehnlich,
    norm_name,
    org_kern,
    ort_und_land,
)

FAELLE = json.loads((Path(__file__).parent / "regeln_faelle.json").read_text(encoding="utf-8"))
FELDER = json.loads((Path(__file__).parent / "felder_faelle.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize(("name", "erwartet"), FAELLE["norm_name"])
def test_norm_name(name, erwartet):
    assert norm_name(name) == erwartet


@pytest.mark.parametrize(("name", "erwartet"), FAELLE["org_kern"])
def test_org_kern(name, erwartet):
    assert org_kern(name) == erwartet


@pytest.mark.parametrize(("a", "b", "erwartet"), FAELLE["aehnlich"])
def test_aehnlich(a, b, erwartet):
    assert aehnlich(a, b) == pytest.approx(erwartet, abs=1e-9)


@pytest.mark.parametrize("fall", FAELLE["abstand_m"])
def test_abstand_m(fall):
    *lagen, erwartet = fall
    assert abstand_m(*lagen) == pytest.approx(erwartet, abs=1e-3)


@pytest.mark.parametrize("fall", FAELLE["zwischen_feldern"])
def test_zwischen_feldern(fall):
    funde = modell.zwischen_feldern(getattr(modell, fall["modell"]), fall["objekt"])
    assert [[r, f] for r, f, _ in funde] == fall["funde"]


def kontext_aus(k: dict) -> dict:
    """Kontext eines Testfalls (JSON) → Kontext für finde_hinweise; im Formular ebenso (test_web)."""
    out = {x: k[x] for x in ("profil", "oben", "heute", "mitglieder") if x in k}
    if "verzeichnis" in k:
        nach = {" ".join(o["name"].split()).lower(): o for o in k["verzeichnis"]}
        out["finde"] = lambda n: nach.get(" ".join(n.split()).lower())
    if "komplex_von" in k:
        out["komplex_von"] = k["komplex_von"].get
        out["komplex_name"] = lambda kid: k.get("komplex_namen", {}).get(kid, kid)
    return out


@pytest.mark.parametrize("fall", FAELLE["hinweise"], ids=lambda f: f["modell"])
def test_hinweise(fall):
    modell_ = getattr(modell, fall["modell"])
    funde = modell.finde_hinweise(modell_, fall["objekt"], kontext_aus(fall["kontext"]))
    assert sorted([list(x) for x in funde]) == fall["funde"]


def test_meldungen_im_modell():
    # dieselben Vorlagen in der Fehlermeldung von Pydantic und im Schema für das Formular
    with pytest.raises(ValueError, match="waehrung: nötig, wenn Baukosten angegeben ist"):
        modell.Sportanlage(typ="Großspielfeld", baukosten=1000)
    atlas = modell.schema()["atlas"]
    assert atlas["meldungen"] == modell.MELDUNGEN and atlas["pruefung"] == modell.PRUEFUNG


@pytest.mark.parametrize("fall", FELDER["felder"], ids=lambda f: f"{f['modell']}: {f['name']}")
def test_felder(fall):
    """Regeln je Feld (felder_faelle.json): beanstandete Felder wie im Formular (test_web.py)."""
    meldungen = modell.pruefe(getattr(modell, fall["modell"]), fall["objekt"])
    assert sorted({m.split(":")[0] for m in meldungen}) == fall["fehler"]


def _gemeinden():
    feats = [
        {
            "type": "Feature",
            "properties": {"ars": g["ars"], "name": g["name"]},
            "geometry": g["geometry"],
        }
        for g in FAELLE["ort"]["gemeinden"]
    ]
    return Gebiete({"gemeinde": {"type": "FeatureCollection", "features": feats}})


@pytest.mark.parametrize("fall", FAELLE["ort"]["faelle"], ids=lambda f: f"{f[0]} @ {f[1]},{f[2]}")
def test_ort(fall):
    """Prüfung „Ort“ (Ort der Adresse ↔ Gemeinde an der Koordinate) wie ortMeldung im Formular."""
    ort, lon, lat, erwartet = fall
    st = {"lage": {"lat": lat, "lon": lon}, "adresse": {"ort": ort}}
    m = [x for x in ort_und_land(st, _gemeinden()) if x.startswith("adresse.ort")]
    assert m == ([erwartet] if erwartet else [])
