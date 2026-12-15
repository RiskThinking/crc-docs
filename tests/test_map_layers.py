from __future__ import annotations

from tools.map_layers import layer_config, pack_geojson

GEOJSON = {
    "type": "FeatureCollection",
    "features": [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [-82.5, 28.0]},
            "properties": {
                "city": "Tampa</script>",
                "hurricanes_within_50km_since_1990": 2,
            },
        }
    ],
}


def test_layer_config_colours_by_hurricanes() -> None:
    (layer,) = layer_config(GEOJSON)
    assert layer["id"] == "points"
    assert layer["visKey"] == "hurricanes_within_50km_since_1990"


SITES_GEOJSON = {
    "type": "FeatureCollection",
    "features": [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [-112.07, 33.45]},
            "properties": {
                "title": "Warehouse 1 (Phoenix)",
                "tx_max_2025_2035": 46.1,
                "tx_max_2070_2080": 50.2,
                "tx_max_change": 4.1,
                "rx1day_change": 6.0,
            },
        }
    ],
}


def test_layer_config_colours_sites_by_hottest_day_change() -> None:
    (layer,) = layer_config(SITES_GEOJSON)
    assert layer["visKey"] == "tx_max_change"
    assert layer["fieldInfo"]["rx1day_change"]["unit"] == "mm"


def test_layer_config_labels_cdt_pathway_fields_with_units() -> None:
    (layer,) = layer_config(SITES_GEOJSON)
    info = layer["fieldInfo"]
    assert info["tx_max_ssp126_change"] == {
        "label": "Hottest day SSP1-2.6 change",
        "unit": "°C",
    }
    assert info["rx1day_ssp585_change"]["unit"] == "mm"
    assert info["tx_max_baseline"]["label"] == "Hottest day baseline"
    assert info["rx1day_ssp245_2070_2090"] == {
        "label": "Wettest day SSP2-4.5 2070-2090",
        "unit": "mm",
    }
    assert layer["tooltip"]["keyAliases"]["rx1day_ssp245_change"] == (
        "Wettest day SSP2-4.5 change"
    )
    assert not any("fwi_ssp" in key for key in info)


def test_layer_config_gives_unlisted_hazard_fields_their_unit() -> None:
    feature = {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [-119.8, 36.8]},
        "properties": {
            "tx_max_change": 7.1,
            "tx_max_historic_2010": 43.4,
            "fwi_historic_2010": 21.5,
            "rx1day_historic_2010": 50.3,
            "title": "Fresno",
        },
    }
    (layer,) = layer_config({"type": "FeatureCollection", "features": [feature]})
    info = layer["fieldInfo"]
    assert info["tx_max_historic_2010"]["unit"] == "°C"
    assert info["fwi_historic_2010"]["unit"] == "Fire Weather Index"
    assert info["rx1day_historic_2010"]["unit"] == "mm"
    assert "title" not in info


def test_sites_geojson_matches_the_map_fields() -> None:
    from pipelines.which_sites_are_most_at_risk import sites_geojson
    from tools.map_layers import SITE_HAZARDS

    sites = [{"site": "Phoenix", "latitude": 33.45, "longitude": -112.07}]
    table = {
        "Phoenix": {h: {"early": 1.0, "late": 3.0, "change": 2.0} for h in SITE_HAZARDS}
    }
    (feature,) = sites_geojson(sites, table)["features"]
    assert feature["geometry"]["coordinates"] == [-112.07, 33.45]
    props = feature["properties"]
    assert props["title"] == props["site"] == "Phoenix"
    assert {
        f"{h}_{w}" for h in SITE_HAZARDS for w in ("2025_2035", "2070_2080", "change")
    } <= set(props)
    (layer,) = layer_config({"features": [feature]})
    assert layer["visKey"] in props


def test_site_title_combines_site_and_city() -> None:
    from pipelines.which_sites_are_most_at_risk import sites_geojson

    sites = [
        {"site": "Store 12", "city": "Tampa", "latitude": 27.9, "longitude": -82.4},
        {"site": "Tampa DC", "city": "Tampa", "latitude": 28.0, "longitude": -82.5},
        {"site": "Plain", "latitude": 29.0, "longitude": -82.0},
    ]
    geojson = sites_geojson(sites, {})
    titles = [f["properties"]["title"] for f in geojson["features"]]
    assert titles == ["Store 12 (Tampa)", "Tampa DC", "Plain"]
    assert [r[2] for r in pack_geojson(geojson)["r"]] == titles


def test_layer_config_labels_hazard_fields_that_only_later_sites_have() -> None:
    first = {"properties": {"title": "A", "tx_max_change": 1.0}}
    later = {"properties": {"title": "B", "tx_max_change": 2.0, "tx_max_late": 3.0}}
    (layer,) = layer_config({"features": [first, later]})
    assert layer["fieldInfo"]["tx_max_late"]["unit"] == "\u00b0C"


def test_layer_config_styles_sites_when_only_a_later_site_has_the_change() -> None:
    first = {"properties": {"title": "A", "tx_max_baseline": 33.0}}
    later = {"properties": {"title": "B", "tx_max_change": 2.0}}
    (layer,) = layer_config({"features": [first, later]})
    assert layer["visKey"] == "tx_max_change"
    assert layer["fieldInfo"]["tx_max_baseline"]["unit"] == "\u00b0C"


def test_site_legend_names_the_period_of_the_data_source() -> None:
    crc = {"properties": {"title": "A", "tx_max_change": 1.0, "tx_max_2070_2080": 40.0}}
    cdt = {
        "properties": {
            "title": "A",
            "tx_max_change": 1.0,
            "tx_max_ssp585_2070_2090": 40.0,
        }
    }
    (crc_layer,) = layer_config({"features": [crc]})
    (cdt_layer,) = layer_config({"features": [cdt]})
    assert crc_layer["title"] == "Hottest day, change to 2070-2080"
    assert cdt_layer["title"] == "Hottest day, SSP5-8.5 change to 2070-2090"
