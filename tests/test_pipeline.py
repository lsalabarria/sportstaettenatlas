"""Ende-zu-Ende-Test mit synthetischen ALKIS-Daten (benötigt geopandas)."""

import pytest

gpd = pytest.importorskip("geopandas")
from shapely.geometry import box

from sportstaettenatlas.abgleich.alkis.pipeline import baue

CRS = "EPSG:25832"
X, Y = 399_000, 5_578_000


def _nutzung():
    return gpd.GeoDataFrame(
        {
            "oid": ["N1", "N2", "N3", "N4"],
            "nutzart": ["Sport-, Freizeit- und Erholungsfläche"] * 3 + ["Wohnbaufläche"],
            "bez": ["Sportanlage", "Sportanlage", "Grünanlage", None],
            "name": ["Sportpark Nord", None, None, None],
        },
        geometry=[
            box(X, Y, X + 200, Y + 150),  # Sportpark mit Halle
            box(X + 500, Y, X + 620, Y + 80),  # Sportplatz ohne Gebäude
            box(X + 1000, Y, X + 1100, Y + 100),  # Park
            box(X + 2000, Y, X + 2100, Y + 100),  # Wohnen
        ],
        crs=CRS,
    )


def _gebaeude():
    return gpd.GeoDataFrame(
        {
            "oid": ["G1", "G2", "G3", "G4", "G5", "G6"],
            "funktion": [
                "Sport-, Turnhalle",
                "Gebäude zum Sportplatz",
                "Wohnhaus",
                "Sport-, Turnhalle",
                "Hallenbad",
                "Tribüne",
            ],
            "gmdschl": ["7111000"] * 6,
            "name": [None, None, None, "Schulturnhalle", None, None],
        },
        geometry=[
            box(X + 10, Y + 10, X + 55, Y + 37),
            box(X + 100, Y + 100, X + 120, Y + 110),
            box(X + 2010, Y + 10, X + 2020, Y + 20),
            box(X + 3000, Y, X + 3030, Y + 20),  # freistehende Schulturnhalle …
            box(X + 3040, Y, X + 3070, Y + 25),  # … mit Lehrschwimmhalle 10 m daneben
            box(X + 5000, Y, X + 5010, Y + 10),  # Tribüne ohne Sportfläche → verworfen
        ],
        crs=CRS,
    )


def test_baue():
    erg = baue(_nutzung(), _gebaeude())
    st, an = erg.sportstaetten, erg.sportanlagen
    # 2 Flächen-Sportstätten + 1 Cluster aus Turnhalle und Hallenbad
    assert len(st) == 3
    park = st[st["alkis_oid"] == "N1"].iloc[0]
    assert park["name"] == "Sportpark Nord" and park["anzahl_anlagen"] == 1
    assert park["gemeindeschluessel"] == "07111000"
    cluster = st[st["quelle"] == "alkis_gebaeude"].iloc[0]
    assert cluster["anzahl_anlagen"] == 2 and cluster["name"] == "Schulturnhalle"
    assert set(cluster["anlagentypen"].split("; ")) == {"sporthalle", "hallenbad"}

    halle = an[an["alkis_oid"] == "G1"].iloc[0]
    assert halle["sportstaette_id"] == park["sportstaette_id"] and halle["typ"] == "sporthalle"
    assert an.loc[an["alkis_oid"] == "G2", "rolle"].iat[0] == "zubehoer"
    assert not {"G3", "G6"} & set(an["alkis_oid"])
    # Sportplatz ohne Gebäude wird als Anlage aus der Fläche übernommen
    flaeche = an[an["quelle"] == "alkis_nutzung"]
    assert list(flaeche["alkis_oid"]) == ["N2"]
    assert an["sportstaette_id"].notna().all() and an["anlage_id"].is_unique
    assert an["lon"].between(7, 8.5).all() and an["lat"].between(49, 51.5).all()


def test_freizeitanlage_nur_mit_bestand():
    """Eine "Freizeitanlage" zählt nur, wenn eine Sportstätte aus daten/ darin liegt."""
    from shapely.geometry import Point

    from sportstaettenatlas.abgleich.alkis.klassifikation import Regelwerk
    from sportstaettenatlas.abgleich.alkis.pipeline import sportflaechen

    nutzung = gpd.GeoDataFrame(
        {
            "oid": ["F1", "F2"],
            "nutzart": ["Sport-, Freizeit- und Erholungsfläche"] * 2,
            "bez": ["Freizeitanlage", "Freizeitanlage"],
        },
        geometry=[box(X, Y, X + 50, Y + 50), box(X + 500, Y, X + 550, Y + 50)],
        crs=CRS,
    )
    bestand = gpd.GeoDataFrame(
        {"atlas_id": ["Boule"]}, geometry=[Point(X + 20, Y + 20)], crs=CRS
    ).to_crs("EPSG:4326")
    regeln = Regelwerk.laden()
    assert list(sportflaechen(nutzung, regeln, bestand)["alkis_oid"]) == ["F1"]
    assert sportflaechen(nutzung, regeln, bestand)["typ"].iat[0] == "freizeitanlage"
    assert sportflaechen(nutzung, regeln).empty  # ohne Bestand keine
    # Ende zu Ende: die Freizeitanlage wird zur Sportstätte
    oids = set(baue(nutzung, _gebaeude(), regeln, bestand).sportstaetten["alkis_oid"])
    assert "F1" in oids and "F2" not in oids


def test_webdaten_mit_datumsspalte():
    import json

    import pandas as pd

    from sportstaettenatlas.abgleich.alkis.webdaten import geojson

    erg = baue(_nutzung(), _gebaeude())
    an = erg.sportanlagen.copy()
    an["alkis_stand"] = pd.to_datetime("2025-03-26")
    fc = geojson(an)
    assert fc["features"][0]["properties"]["alkis_stand"] == "2025-03-26"
    assert all(v is not None for f in fc["features"] for v in f["properties"].values())
    json.dumps(fc)
    # Spalten, die nach Kontaktdaten aussehen, kommen nie auf die Webseite
    an["email"] = "info@example.org"
    an["telefon_buero"] = "0261 123"
    props = geojson(an)["features"][0]["properties"]
    assert "email" not in props and "telefon_buero" not in props
