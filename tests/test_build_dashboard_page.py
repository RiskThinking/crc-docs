from __future__ import annotations

import copy
import re
from pathlib import Path

import pytest

from tools import build_dashboard_page as page
from tools import dashboard_specs as specs

HOT = {
    "place": {"name": "Phoenix</script>", "latitude": 33.45, "longitude": -112.07},
    "answer": "In Phoenix, a 1-in-10-year hottest day reaches about 49.8 °C.",
    "b_crc_open": {
        "return_levels_c": {
            "2021-2030": {"2": 46.9, "10": 49.8, "50": 52.8},
            "2076-2085": {"2": 50.1, "10": 53.6, "50": 56.9},
        },
        "baseline_1_in_10_becomes_every_n_years": {"2021-2030": 10.0, "2076-2085": 1.7},
    },
    "a_station": {
        "station_name": "PHOENIX AP",
        "return_levels_c": {"2": 46.3, "10": 47.8, "50": 48.5},
    },
}


@pytest.fixture
def viz(tmp_path: Path) -> Path:
    folder = tmp_path / "viz"
    folder.mkdir()
    for name in ("crc-viz", "crc-viz-charts"):
        (folder / f"{name}.js").write_text(f"window.name_{name.replace('-', '_')}=1;")
        (folder / f"{name}.css").write_text("body{}")
    return folder


def test_how_hot_spec_covers_every_control_state() -> None:
    spec = specs.how_hot(HOT)
    page.check_spec(spec)
    curve = next(p for p in spec["panels"] if p["id"] == "curve")
    assert set(curve["variants"]) == {"2", "10", "50"}
    labels = [s["label"] for s in curve["variants"]["10"]["props"]["series"]]
    assert labels[0].startswith("Measured past")
    assert curve["variants"]["10"]["props"]["markers"] == [
        {"x": 10, "label": "1 in 10"}
    ]


def test_how_hot_without_station_has_no_station_series() -> None:
    summary = copy.deepcopy(HOT)
    del summary["a_station"]
    series = next(p for p in specs.how_hot(summary)["panels"] if p["id"] == "curve")[
        "variants"
    ]["10"]["props"]["series"]
    assert [s["id"] for s in series] == ["2021-2030", "2076-2085"]


def test_build_inlines_charts_only_bundle_and_escapes(
    tmp_path: Path, viz: Path
) -> None:
    out = page.build(specs.how_hot(HOT), tmp_path / "out", viz)
    html = out.read_text()
    assert "name_crc_viz_charts" in html
    assert "name_crc_viz=" not in html  # no map code for a charts-only page
    assert "Phoenix</script>" not in html  # "</" must not end the inline script


def test_check_spec_rejects_missing_variant() -> None:
    spec = specs.how_hot(HOT)
    del spec["panels"][0]["variants"]["50"]
    with pytest.raises(ValueError, match="every control state"):
        page.check_spec(spec)


def test_check_spec_rejects_bad_default() -> None:
    spec = specs.how_hot(HOT)
    spec["controls"][0]["default"] = "7"
    with pytest.raises(ValueError, match="default"):
        page.check_spec(spec)


def test_footer_names_release_and_date_and_degrades() -> None:
    summary = {
        "b_crc_open": {"release": "r1"},
        "created_at": "2026-12-03T17:50:44+00:00",
    }
    text = specs.footer(summary)
    assert text.endswith("use) · Release r1 · generated 3 Dec 2026")
    assert specs.footer({}) == specs.LICENCE_FOOTER.rstrip(".")
    assert specs.footer({"created_at": "not a date"}) == specs.LICENCE_FOOTER.rstrip(
        "."
    )


def _point(**props: float | str) -> dict:
    return {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [-82.5, 28.0]},
        "properties": props,
    }


def test_sites_map_follows_hazard_and_period() -> None:
    summary = {
        "answer": "a",
        "b_crc_open": {
            "windows": {
                "early": ["2021-2030", "2031-2040"],
                "late": ["2066-2075", "2076-2085"],
            },
            "one_in_10": {
                "A": {
                    h: {"early": 1.0, "late": 2.0, "change": 1.0}
                    for h in ("tx_max", "rx1day", "fwi")
                }
            },
        },
    }
    props = {"title": "A"}
    for h in ("tx_max", "rx1day", "fwi"):
        props |= {f"{h}_2025_2035": 1.0, f"{h}_2070_2080": 2.0, f"{h}_change": 1.0}
    spec = specs.sites(
        summary, {"type": "FeatureCollection", "features": [_point(**props)]}
    )
    page.check_spec(spec)
    states = spec["map"]["states"]
    assert states["rx1day|change"]["visKey"] == "rx1day_change"
    assert states["rx1day|early"]["visKey"] == "rx1day_2025_2035"
    assert states["fwi|late"]["visKey"] == "fwi_2070_2080"


def test_company_map_follows_hazard_and_period() -> None:
    summary = {
        "answer": "a",
        "brand": "X",
        "b_crc_open": {
            "windows": {
                "early": ["2021-2030", "2031-2040"],
                "late": ["2066-2075", "2076-2085"],
            },
            "average_expected_damage_pct": {
                h: {"early": 0.5, "late": 0.6} for h in ("total", "cyclone", "rx1day")
            },
        },
    }
    props = {"name": "S", "city": "T"}
    for p in ("total", "storm", "downpour"):
        props |= {f"{p}_damage_2025_2035": 0.5, f"{p}_damage_2070_2080": 0.6}
    spec = specs.company(
        summary, {"type": "FeatureCollection", "features": [_point(**props)]}
    )
    page.check_spec(spec)
    states = spec["map"]["states"]
    assert states["cyclone|early"]["visKey"] == "storm_damage_2025_2035"
    assert states["rx1day|late"]["visKey"] == "downpour_damage_2070_2080"


def test_check_spec_rejects_map_state_gap() -> None:
    spec = specs.how_hot(HOT)
    spec["map"] = {
        "geojson": {},
        "layers": [],
        "depends": ["rp"],
        "states": {"2": {"visKey": "a"}},
    }
    with pytest.raises(ValueError, match="map states"):
        page.check_spec(spec)


def test_top_of_says_how_many_were_cut() -> None:
    assert specs.top_of(15, 52, "sites") == "Top 15 of 52 sites"
    assert specs.top_of(10, 10, "sites") == "All 10 sites"


def test_colours_live_only_in_the_colours_module() -> None:
    import re

    from tools import dashboard_colours as colours

    tools = Path(__file__).resolve().parents[1] / "tools"
    for name in ("build_dashboard_page.py", "dashboard_specs.py"):
        assert not re.search(r"#[0-9a-fA-F]{3,8}\b", (tools / name).read_text()), name
    # the damage reds are read from the shared asset, not copied
    assert colours.IMPACT_REDS[0] == "#fed6c3"
    assert len(colours.IMPACT_REDS) == 10
    assert colours.HAZARD_COLOUR["cyclone"] in colours.CYCLONE_TAUPE
    assert "--accent:" in colours.css_vars()


def test_built_page_carries_the_theme_variables(tmp_path: Path, viz: Path) -> None:
    from tools import dashboard_colours as colours

    html = page.build(specs.how_hot(HOT), tmp_path / "out", viz).read_text()
    assert f"--accent:{colours.THEME['accent']};" in html
    assert "/*ROOT*/" not in html


def test_company_donut_slices_are_shares_that_differ() -> None:
    summary = {
        "answer": "a",
        "brand": "X",
        "b_crc_open": {
            "windows": {
                "early": ["2021-2030", "2031-2040"],
                "late": ["2066-2075", "2076-2085"],
            },
            "average_expected_damage_pct": {
                "total": {"early": 0.79, "late": 0.79},
                "cyclone": {"early": 0.74, "late": 0.74},
                "rx1day": {"early": 0.05, "late": 0.05},
            },
        },
    }
    props = {"name": "S", "city": "T"}
    for p in ("total", "storm", "downpour"):
        props |= {f"{p}_damage_2025_2035": 0.5, f"{p}_damage_2070_2080": 0.6}
    spec = specs.company(
        summary, {"type": "FeatureCollection", "features": [_point(**props)]}
    )
    donut = next(p for p in spec["panels"] if p["id"] == "share")["variants"]["late"][
        "props"
    ]
    values = {s["id"]: s["value"] for s in donut["slices"]}
    assert sum(values.values()) == pytest.approx(100)
    assert values["cyclone"] > 90
    assert values["rx1day"] < 10


def test_company_damage_tiles_follow_the_hazard() -> None:
    summary = {
        "answer": "a",
        "brand": "X",
        "b_crc_open": {
            "windows": {
                "early": ["2021-2030", "2031-2040"],
                "late": ["2066-2075", "2076-2085"],
            },
            "average_expected_damage_pct": {
                "total": {"early": 0.76, "late": 0.79},
                "cyclone": {"early": 0.74, "late": 0.74},
                "rx1day": {"early": 0.02, "late": 0.05},
            },
        },
    }
    props = {"name": "S", "city": "T"}
    for p in ("total", "storm", "downpour"):
        props |= {f"{p}_damage_2025_2035": 0.5, f"{p}_damage_2070_2080": 0.6}
    spec = specs.company(
        summary, {"type": "FeatureCollection", "features": [_point(**props)]}
    )
    page.check_spec(spec)
    early, late = spec["tiles"][0], spec["tiles"][1]
    assert early["depends"] == late["depends"] == "hazard"
    assert early["variants"]["rx1day"]["value"] == "0.02%"
    assert late["variants"]["rx1day"]["value"] == "0.05%"
    assert late["variants"]["rx1day"]["note"].startswith("+150%")
    assert late["variants"]["cyclone"]["value"] == "0.74%"


def test_farm_colours_rain_and_dry_measures_differently() -> None:
    from tools import dashboard_colours as colours

    def measure(a: float, b: float) -> dict:
        return {
            "2021-2040": a,
            "2066-2085": b,
            "change_percent": round(100 * (b / a - 1), 1),
        }

    summary = {
        "answer": "a",
        "b_crc_open": {
            "windows": ["2021-2040", "2066-2085"],
            "measures": {
                "annual_rain_1_in_10_dry_mm": measure(300, 260),
                "longest_dry_spell_1_in_10_days": measure(70, 96),
            },
        },
    }
    spec = specs.farm(summary)
    page.check_spec(spec)
    options = {o["value"]: o["colour"] for o in spec["controls"][0]["options"]}
    assert options["annual_rain_1_in_10_dry_mm"] == colours.SWITCH_ON["water"]
    assert options["longest_dry_spell_1_in_10_days"] == colours.SWITCH_ON["dry"]
    assert (
        options["annual_rain_1_in_10_dry_mm"]
        != options["longest_dry_spell_1_in_10_days"]
    )
    card = spec["tiles"][1]["variants"]["longest_dry_spell_1_in_10_days"]
    assert card["colour"] == colours.SWITCH_ON["dry"]


def test_company_spread_panel_switches_between_histogram_and_ridgeline() -> None:
    summary = {
        "answer": "a",
        "brand": "X",
        "b_crc_open": {
            "windows": {
                "early": ["2021-2030", "2031-2040"],
                "late": ["2066-2075", "2076-2085"],
            },
            "average_expected_damage_pct": {
                "total": {"early": 0.5, "late": 0.7},
                "cyclone": {"early": 0.4, "late": 0.4},
                "rx1day": {"early": 0.1, "late": 0.3},
            },
        },
    }
    features = []
    for i in range(4):
        props = {"name": f"S{i}", "city": "T"}
        for p in ("total", "storm", "downpour"):
            props |= {
                f"{p}_damage_2025_2035": 0.1 * (i + 1),
                f"{p}_damage_2070_2080": 0.2 * (i + 1),
            }
        features.append(_point(**props))
    spec = specs.company(summary, {"type": "FeatureCollection", "features": features})
    page.check_spec(spec)
    switch = next(c for c in spec["controls"] if c["id"] == "dist")
    assert switch["panel"] == "spread"  # lives in the panel's header, not the top row
    panel = next(p for p in spec["panels"] if p["id"] == "spread")
    assert set(panel["variants"]) == {
        f"{h}|{d}"
        for h in ("total", "cyclone", "rx1day")
        for d in ("histogram", "ridgeline")
    }
    hist = panel["variants"]["rx1day|histogram"]
    ridge = panel["variants"]["rx1day|ridgeline"]
    assert hist["kind"] == "histogram" and ridge["kind"] == "ridgeline"
    early, late = hist["props"]["series"]
    assert (
        len(early["values"]) == len(late["values"]) == 4
    )  # every location, not a top-N
    assert (early["percentile"], late["percentile"]) == (
        0.1,
        0.3,
    )  # the company average
    assert hist["props"]["percent"] is True


def test_sites_slope_chart_states_rank_changes() -> None:
    def vals(early: float, late: float) -> dict:
        return {"early": early, "late": late, "change": late - early}

    # tx_max: A leads early but B overtakes it late; C stays last
    one_in_10 = {
        "A": {"tx_max": vals(40, 41)},
        "B": {"tx_max": vals(38, 43)},
        "C": {"tx_max": vals(30, 31)},
    }
    summary = {
        "answer": "a",
        "b_crc_open": {
            "windows": {
                "early": ["2021-2030", "2031-2040"],
                "late": ["2066-2075", "2076-2085"],
            },
            "one_in_10": one_in_10,
        },
    }
    props = {"title": "A"}
    props |= {"tx_max_2025_2035": 1.0, "tx_max_2070_2080": 2.0, "tx_max_change": 1.0}
    spec = specs.sites(
        summary, {"type": "FeatureCollection", "features": [_point(**props)]}
    )
    page.check_spec(spec)
    switch = next(c for c in spec["controls"] if c["id"] == "slopeview")
    assert switch["panel"] == "slope"
    slope = next(p for p in spec["panels"] if p["id"] == "slope")
    rank = slope["variants"]["tx_max|rank"]["props"]
    labels = {s["id"]: s["label"] for s in rank["series"]}
    assert labels["B"] == "▲ B: 2 to 3"  # positions on the axis: 3 is the most exposed
    assert labels["A"] == "▼ A: 3 to 2"
    assert labels["C"] == "= C: 1 to 1"
    ys = {s["id"]: [p["y"] for p in s["points"]] for s in rank["series"]}
    assert ys["B"] == [
        2,
        3,
    ]  # position from the bottom: the most exposed site is highest
    value = slope["variants"]["tx_max|value"]["props"]
    assert [p["y"] for s in value["series"] if s["id"] == "B" for p in s["points"]] == [
        38,
        43,
    ]
    assert [p["x"] for p in rank["series"][0]["points"]] == [2030, 2075]


def test_how_hot_cards_take_darker_colours_for_hotter_periods() -> None:
    early, late = specs.how_hot(HOT)["tiles"][:2]
    assert early["variants"]["10"]["colour"] != late["variants"]["10"]["colour"]


def test_live_link_round_trips_a_charts_dashboard() -> None:
    spec = specs.how_hot(HOT)
    link = page.encode_link(spec)
    assert link.startswith(page.DASHBOARD_URL + "charts/#")
    assert page.decode_link(link) == {"spec": spec}


def test_live_link_packs_the_map_locations_compactly() -> None:
    props = {"title": "A"}
    for h in ("tx_max", "rx1day", "fwi"):
        props |= {f"{h}_2025_2035": 1.0, f"{h}_2070_2080": 2.0, f"{h}_change": 1.0}
    summary = {
        "answer": "a",
        "b_crc_open": {
            "windows": {"early": ["2021-2030"], "late": ["2066-2075"]},
            "one_in_10": {
                "A": {
                    h: {"early": 1.0, "late": 2.0, "change": 1.0}
                    for h in ("tx_max", "rx1day", "fwi")
                }
            },
        },
    }
    spec = specs.sites(
        summary, {"type": "FeatureCollection", "features": [_point(**props)]}
    )
    link = page.encode_link(spec)
    pack = page.decode_link(link)
    assert link.startswith(page.DASHBOARD_URL + "map/#")
    assert "geojson" not in pack["spec"]["map"]
    assert pack["geo"]["r"][0][:3] == [-82.5, 28.0, "A"]
    assert "tx_max_change" in pack["geo"]["k"]


def test_hosted_viewers_read_the_spec_from_the_link(tmp_path: Path, viz: Path) -> None:
    html = page.build_viewer(tmp_path, with_map=False, viz=viz).read_text()
    assert "location.hash" in html and "DecompressionStream" in html
    assert "const SPEC" not in html
    assert html.count("</script>") == html.count("<script")


def test_every_pipeline_fetches_the_files_the_dashboard_needs() -> None:
    root = Path(__file__).resolve().parents[1]
    copies = set()
    for name in (
        "how_hot_will_it_get",
        "how_hard_will_it_rain",
        "will_my_farm_get_drier",
        "which_sites_are_most_at_risk",
        "how_exposed_is_this_company",
    ):
        text = (root / "pipelines" / f"{name}.py").read_text()
        start = text.index("RAW_URL = ")
        copies.add(
            text[start : text.index("\n\n\n", text.index("def deliver_dashboard"))]
        )
    assert len(copies) == 1, "the five deliver_dashboard copies drifted apart"
    for file in re.findall(r'"((?:tools|assets)/[\w./]+)"', copies.pop()):
        assert (root / file).is_file(), file


def test_intro_is_a_headline_and_up_to_three_bullets() -> None:
    parts = specs.intro_of(
        "First one. Second, 0.76% here. Third (SSP5-8.5). Fourth. Fifth."
    )
    assert parts["headline"] == "First one."
    assert parts["bullets"] == ["Second, 0.76% here.", "Third (SSP5-8.5).", "Fourth."]
    assert specs.intro_of("Only one.") == {"headline": "Only one.", "bullets": []}


def test_how_hot_table_follows_the_return_period_switch() -> None:
    spec = specs.how_hot(HOT)
    page.check_spec(spec)
    table = spec["panels"][0]
    assert table["table"] and table["id"] == "table"
    rows = {k: v["props"]["row"] for k, v in table["variants"].items()}
    first = table["variants"][next(iter(rows))]["props"]
    assert first["rows"][rows[next(iter(rows))]][0].startswith("1 in ")
    assert sorted(rows.values()) == list(range(len(rows)))
    assert all(len(r) == len(first["columns"]) for r in first["rows"])


def test_subtitle_names_the_place_and_its_area() -> None:
    assert specs.where("Phoenix", area="Arizona, United States, North America") == (
        "Phoenix · Arizona, United States, North America"
    )
    assert specs.where("Phoenix", area=None) == "Phoenix"
    hot = {**HOT, "place": {"name": "Phoenix", "area": "Arizona, United States"}}
    assert specs.how_hot(hot)["subtitle"] == "Phoenix · Arizona, United States"


def test_sites_intro_has_one_bullet_per_hazard_with_values() -> None:
    values = {
        "A": {"tx_max": {"early": 30.0, "late": 34.5, "change": 4.5}},
        "B": {"tx_max": {"early": 31.0, "late": 33.0, "change": 2.0}},
    }
    hazards = {"tx_max": ("Hottest day", "°C", 1)}

    def ranked(h: str, view: str) -> list[tuple[str, float]]:
        return sorted(((s, v[h][view]) for s, v in values.items()), key=lambda r: -r[1])

    intro = specs.sites_intro("2021-2040", "2066-2085", values, hazards, ranked)
    assert "across 2 sites" in intro["headline"]
    assert intro["bullets"] == ["Hottest day: A, +4.5 °C (30.0 to 34.5 °C)"]


def test_site_names_lists_the_sites_in_the_subtitle():
    from tools.dashboard_specs import site_names

    assert site_names(["Toronto"]) == "Toronto"
    assert site_names(["Toronto", "Dallas"]) == "Toronto and Dallas"
    assert site_names(list("ABCD")) == "A, B, C and D"
    assert site_names(list("ABCDEFGHIJKL")) == "A, B, C and 9 more sites"


def test_sites_subtitle_starts_with_the_entity_when_given():
    import json
    from pathlib import Path

    from tools import dashboard_specs as ds

    out = Path("pipeline_output/sites")
    if not (out / "summary.json").is_file():
        return
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    geo = json.loads((out / "sites.geojson").read_text(encoding="utf-8"))
    assert ds.sites({**summary, "entity": "Acme"}, geo)["subtitle"].startswith("Acme, ")


def test_negative_site_changes_are_not_shown_with_a_plus_sign() -> None:
    props = {"title": "A"}
    for h in ("tx_max", "rx1day", "fwi"):
        props |= {f"{h}_2025_2035": 5.0, f"{h}_2070_2080": 3.0, f"{h}_change": -2.0}
    summary = {
        "answer": "a",
        "b_crc_open": {
            "windows": {"early": ["2021-2030"], "late": ["2066-2075"]},
            "one_in_10": {
                "A": {
                    h: {"early": 5.0, "late": 3.0, "change": -2.0}
                    for h in ("tx_max", "rx1day", "fwi")
                }
            },
        },
    }
    spec = specs.sites(
        summary, {"type": "FeatureCollection", "features": [_point(**props)]}
    )
    values = [
        v["value"]
        for t in spec["tiles"]
        for v in (t.get("variants") or {"": t}).values()
    ]
    assert values and not any("+-" in v for v in values)


def test_table_clicks_must_name_real_switch_values() -> None:
    spec = {
        "title": "T",
        "answer": "a",
        "tiles": [],
        "controls": [
            {
                "id": "rp",
                "label": "R",
                "options": [{"value": "2"}, {"value": "5"}],
                "default": "2",
            }
        ],
        "panels": [
            specs.table_panel(
                "t",
                "",
                [],
                {
                    "": {
                        "columns": ["A"],
                        "rows": [["x"], ["y"]],
                        "rowSets": [{"rp": "2"}, {"rp": "5"}],
                    }
                },
            )
        ],
    }
    page.check_spec(spec)
    bad = copy.deepcopy(spec)
    bad["panels"][0]["variants"][""]["props"]["rowSets"][1] = {"rp": "99"}
    with pytest.raises(ValueError, match="not a switch value"):
        page.check_spec(bad)


def _reply_spec() -> dict:
    return {
        "title": "T",
        "answer": "Headline. Bullet one. Bullet two.",
        "intro": {"headline": "Headline.", "bullets": ["Bullet one.", "Bullet two."]},
        "tiles": [],
        "controls": [{"id": "rp", "options": [{"value": "2"}], "default": "2"}],
        "panels": [
            {
                "id": "table",
                "table": True,
                "depends": ["rp"],
                "variants": {
                    "2": {
                        "kind": "table",
                        "props": {"columns": ["A", "B"], "rows": [["x", "1"]]},
                    }
                },
            },
            {
                "id": "bars",
                "title": "Bars",
                "depends": [],
                "variants": {
                    "": {
                        "kind": "bar",
                        "props": {
                            "categories": ["a", "b"],
                            "bars": [{"label": "v", "values": [1, 2], "color": "#c00"}],
                        },
                    }
                },
            },
        ],
        "caveats": ["Caveat one.", "Caveat two.", "Caveat three."],
    }


def test_reply_has_every_section_in_order(tmp_path) -> None:
    from tools import build_reply

    text = build_reply.reply_md(
        _reply_spec(), ["- [Open the live dashboard](https://x/#a)"], tmp_path / "c.png"
    )
    heads = [line for line in text.splitlines() if line.startswith("## ")]
    assert heads == [
        "## Interpretation",
        "## Table",
        "## Charts",
        "## Dashboard and files",
    ]
    assert "**Headline.**" in text and "- Bullet one." in text
    assert "| A | B |" in text and "| x | 1 |" in text
    assert '[[CHART path="' in text and "[Open the live dashboard]" in text
    assert "Caveat two." in text and "Caveat three." not in text


def test_reply_says_so_when_there_is_no_chart() -> None:
    from tools import build_reply

    text = build_reply.reply_md(_reply_spec(), ["- x"], None)
    assert "[[NO CHART" in text and "## Charts" in text


def test_chart_png_is_drawn_when_matplotlib_is_installed(tmp_path) -> None:
    import pytest

    pytest.importorskip("matplotlib")
    from tools import build_reply

    out = tmp_path / "chart.png"
    assert build_reply.draw_chart(_reply_spec(), out)
    assert out.read_bytes()[:4] == b"\x89PNG"


def _sites_summary() -> dict:
    def entry(change: float) -> dict:
        return {"early": 1.0, "late": 1.0 + change, "change": change}

    sites = {
        "A": {"tx_max": entry(4.5), "rx1day": entry(5), "fwi": entry(1)},
        "B": {"tx_max": entry(4.0), "rx1day": entry(9), "fwi": entry(2)},
        "C": {"tx_max": entry(3.0), "rx1day": entry(8), "fwi": entry(7)},
        "D": {"tx_max": entry(2.0), "rx1day": entry(1), "fwi": entry(3)},
        "E": {"tx_max": entry(1.0), "rx1day": entry(2), "fwi": entry(4)},
    }
    windows = {"early": ["2021-2030", "2031-2040"], "late": ["2066-2075", "2076-2085"]}
    return {"b_crc_open": {"one_in_10": sites, "windows": windows}}


def test_sites_table_lists_the_leaders_of_every_hazard_with_the_best_in_bold() -> None:
    from tools import build_reply

    lines = build_reply.sites_table(_sites_summary()).splitlines()
    rows = {line.split("|")[1].strip(): line for line in lines if line.startswith("| ")}
    # top 3 per hazard: hottest A B C, wettest B C A, wildfire C E D
    assert set(rows) - {"Site"} == {"A", "B", "C", "D", "E"}
    assert "**+4.5**" in rows["A"] and "**+9**" in rows["B"] and "**+7**" in rows["C"]
    assert lines[-1] == "The 3 largest changes per hazard, of 5 sites run."


def test_custom_charts_are_drawn_from_the_summary(tmp_path) -> None:
    import pytest

    pytest.importorskip("matplotlib")
    from tools import build_reply

    summaries = {
        "how_hard_rain": {
            "place": {"name": "P"},
            "b_crc_open": {"return_levels_mm": {"2021-2040": {"10": 40.0}}},
        },
        "farm": {
            "place": {"name": "P"},
            "b_crc_open": {
                "measures": {
                    "annual_rain_1_in_10_dry_mm": {
                        "2021-2040": 300.0,
                        "2066-2085": 250.0,
                        "change_percent": -17.0,
                    }
                }
            },
        },
        "sites": _sites_summary(),
        "company": {
            "brand": "B",
            "b_crc_open": {
                "windows": {"early": ["2021-2030"], "late": ["2076-2085"]},
                "average_expected_damage_pct": {
                    "total": {"early": 0.5, "late": 0.6},
                    "cyclone": {"early": 0.4, "late": 0.4},
                    "rx1day": {"early": 0.1, "late": 0.2},
                },
            },
        },
    }
    for skill, summary in summaries.items():
        out = tmp_path / f"{skill}.png"
        assert build_reply.draw_chart({}, out, skill, summary), skill
        assert out.read_bytes()[:4] == b"\x89PNG"


def test_sites_chart_keeps_negative_changes(tmp_path) -> None:
    import pytest

    pytest.importorskip("matplotlib")
    from tools import build_reply

    summary = _sites_summary()
    for site in summary["b_crc_open"]["one_in_10"].values():
        site["rx1day"]["change"] = -abs(site["rx1day"]["change"])
    out = tmp_path / "sites.png"
    assert build_reply.draw_chart({}, out, "sites", summary)


def test_company_second_chart_lists_the_most_exposed_locations(tmp_path) -> None:
    import pytest

    pytest.importorskip("matplotlib")
    from tools import build_reply

    def feature(name: str, city: str, damage: float) -> dict:
        props = {"name": name, "city": city, "total_damage_2070_2080": damage}
        return {"type": "Feature", "properties": props, "geometry": None}

    geojson = {
        "features": [feature("Shop", "Miami", 0.5), feature("Shop", "Miami", 0.4)]
        + [feature(f"Store {i}", "Tampa", 0.1 + i / 100) for i in range(12)]
    }
    summary = {"b_crc_open": {"windows": {"late": ["2066-2075", "2076-2085"]}}}
    out = tmp_path / "chart-2.png"
    assert build_reply.draw_second_chart("company", summary, geojson, out)
    assert out.read_bytes()[:4] == b"\x89PNG"
    assert not build_reply.draw_second_chart("unknown", summary, geojson, out)
    text = build_reply.reply_md(
        {"title": "T", "answer": "A", "panels": [], "controls": []},
        ["- x"],
        out,
        "company",
        summary,
        out,
    )
    assert text.count("[[CHART") == 2


def test_how_hot_second_chart_shows_how_often_the_heat_returns(tmp_path) -> None:
    import pytest

    pytest.importorskip("matplotlib")
    from tools import build_reply

    summary = {
        "place": {"name": "P"},
        "b_crc_open": {
            "baseline_1_in_10_c": 49.7,
            "baseline_1_in_10_becomes_every_n_years": {
                "2021-2030": 10.0,
                "2076-2085": 1.7,
            },
        },
    }
    out = tmp_path / "chart-2.png"
    assert build_reply.draw_second_chart("how_hot", summary, None, out)
    assert out.read_bytes()[:4] == b"\x89PNG"
    summary["b_crc_open"].pop("baseline_1_in_10_becomes_every_n_years")
    assert not build_reply.draw_second_chart("how_hot", summary, None, out)


def test_rain_second_chart_shows_how_often_the_rain_returns(tmp_path) -> None:
    import pytest

    pytest.importorskip("matplotlib")
    from tools import build_reply

    summary = {
        "place": {"name": "P"},
        "b_crc_open": {
            "baseline_1_in_10_mm": 48.5,
            "baseline_1_in_10_becomes_every_n_years": {
                "2021-2040": 10.0,
                "2066-2095": 4.1,
            },
        },
    }
    out = tmp_path / "chart-2.png"
    assert build_reply.draw_second_chart("how_hard_rain", summary, None, out)
    assert out.read_bytes()[:4] == b"\x89PNG"


def test_farm_and_sites_second_charts_are_drawn(tmp_path) -> None:
    import pytest

    pytest.importorskip("matplotlib")
    from tools import build_reply

    farm = {
        "place": {"name": "P"},
        "b_crc_open": {
            "windows": {"2021-2040": [2021, 2040], "2066-2085": [2066, 2085]},
            "measures": {
                "annual_rain_typical_mm": {"change_percent": -13.0},
                "longest_dry_spell_1_in_10_days": {"change_percent": 36.0},
            },
        },
    }
    out = tmp_path / "farm.png"
    assert build_reply.draw_second_chart("farm", farm, None, out)
    out = tmp_path / "sites.png"
    assert build_reply.draw_second_chart("sites", _sites_summary(), None, out)
    assert out.read_bytes()[:4] == b"\x89PNG"


def test_every_skill_delivers_a_csv() -> None:
    from tools import deliver_dashboard

    for skill, (_, _, files) in deliver_dashboard.SKILLS.items():
        assert any(name.endswith(".csv") for name in files), skill


def test_farm_measures_csv_has_one_row_per_measure() -> None:
    import csv
    import io

    from tools import deliver_dashboard

    summary = {
        "b_crc_open": {
            "windows": {"2021-2040": [2021], "2066-2085": [2066]},
            "measures": {
                "annual_rain_typical_mm": {
                    "2021-2040": 400.0,
                    "2066-2085": 350.0,
                    "change_percent": -12.5,
                }
            },
        }
    }
    rows = list(csv.reader(io.StringIO(deliver_dashboard.farm_measures_csv(summary))))
    assert rows[0] == ["measure", "unit", "2021-2040", "2066-2085", "change_percent"]
    assert rows[1] == ["Typical year's rain", "mm", "400.0", "350.0", "-12.5"]


def test_reply_keeps_the_long_link_out_of_the_file(tmp_path) -> None:
    from tools import build_reply

    link = "https://x/#" + "a" * 5000
    listing = [f"- [Open the live dashboard]({link})", "- chart.png: the chart"]
    text = build_reply.reply_md(
        _reply_spec(), listing, None, link_file=tmp_path / "live_link_line.md"
    )
    assert max(len(line) for line in text.splitlines()) < 600
    assert '[[LIVE LINK file="' in text and "- chart.png: the chart" in text
    assert link not in text


def test_thin_values_keeps_the_distribution() -> None:
    from tools import build_dashboard_page as page

    values = [float(i) for i in range(1000)]
    thin = page.thin_values(values, 101)
    assert len(thin) == 101 and thin[0] == 0 and thin[-1] == 999
    assert thin == sorted(thin)
    assert page.thin_values([1.0, 2.0], 101) == [1.0, 2.0]


def _mapped_spec(count: int) -> dict:
    features = [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [-80.0 + i / 100, 26.0]},
            "properties": {"title": f"Shop {i}", "damage": float(i)},
        }
        for i in range(count)
    ]
    return {
        "title": "T",
        "answer": "A",
        "tiles": [],
        "controls": [],
        "panels": [],
        "map": {
            "title": "Map",
            "caption": "Follows the switches.",
            "geojson": {"type": "FeatureCollection", "features": features},
            "layers": [],
            "states": {"": {"visKey": "damage", "title": "Damage"}},
        },
    }


def test_link_cuts_a_big_map_to_the_most_exposed_locations() -> None:
    from tools import build_dashboard_page as page

    spec = _mapped_spec(250)
    geojson, total = page.link_locations(spec)
    assert total == 250 and len(geojson["features"]) == page.LINK_MAP_LIMIT
    kept = {f["properties"]["title"] for f in geojson["features"]}
    assert "Shop 249" in kept and "Shop 0" not in kept
    assert (
        len(spec["map"]["geojson"]["features"]) == 250
    )  # the spec itself is untouched

    decoded = page.decode_link(page.encode_link(spec))
    assert len(decoded["geo"]["r"]) == page.LINK_MAP_LIMIT
    assert (
        "Showing the 100 most exposed of 250 locations"
        in decoded["spec"]["map"]["caption"]
    )


def test_link_keeps_a_small_map_whole() -> None:
    from tools import build_dashboard_page as page

    decoded = page.decode_link(page.encode_link(_mapped_spec(30)))
    assert len(decoded["geo"]["r"]) == 30
    assert "Showing the" not in decoded["spec"]["map"]["caption"]


def test_deliver_writes_a_final_reply_with_the_link(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("CRC_DOCS_NO_SHORTEN", "1")
    import json
    import shutil

    from tools import deliver_dashboard

    src = next((p for p in Path("pipeline_output").glob("how_hot/summary.json")), None)
    if src is None:
        pytest.skip("needs a how_hot run in pipeline_output")
    shutil.copy(src, tmp_path / "summary.json")
    json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))
    link = deliver_dashboard.deliver("how_hot", tmp_path, local=True)
    final = (tmp_path / "reply_final.md").read_text(encoding="utf-8")
    assert link and f"- [Open the live dashboard]({link})" in final
    assert "[[LIVE LINK" not in final


def test_reply_ends_with_the_run_stamp() -> None:
    from tools import build_reply

    text = build_reply.reply_md(_reply_spec(), ["- x"], None, stamp="Run now")
    assert text.rstrip().endswith("_Run now_")
    assert "_Run" not in build_reply.reply_md(_reply_spec(), ["- x"], None)


def test_a_standalone_run_takes_its_dashboard_tools_from_the_chosen_revision(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A pipeline run from a branch or commit must not mix in helpers from main."""
    import importlib
    import importlib.util
    import io
    import shutil
    import sys
    import urllib.request

    root = Path(__file__).resolve().parents[1]
    pinned = "https://raw.githubusercontent.com/RiskThinking/crc-docs/abc1234/"
    monkeypatch.setenv("CRC_DOCS_REF", "abc1234")
    seen: list[str] = []

    def fetch(url, timeout=None):
        seen.append(url)
        return io.BytesIO((root / url.removeprefix(pinned)).read_bytes())

    monkeypatch.setattr(urllib.request, "urlopen", fetch)
    monkeypatch.setattr(sys, "path", list(sys.path))
    saved = {
        n: m for n, m in sys.modules.items() if n == "tools" or n.startswith("tools.")
    }
    (tmp_path / "pipelines").mkdir()
    copy = tmp_path / "pipelines" / "which_sites_are_most_at_risk.py"
    shutil.copy(root / "pipelines" / copy.name, copy)  # no tools/ beside it
    spec = importlib.util.spec_from_file_location("standalone_sites", copy)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for name in saved:
        del sys.modules[name]
    try:
        module.deliver_dashboard(
            "sites", tmp_path / "out", False
        )  # fails later: no results
        wanted = [pinned + name for name in module.DASHBOARD_TOOL_FILES]
        assert seen == wanted, seen
        fetched = sys.modules["tools.deliver_dashboard"]
        assert fetched.BUNDLE_URL == pinned + "assets/crc-viz"
        assert str(tmp_path) in fetched.__file__
    finally:
        for name in [n for n in sys.modules if n == "tools" or n.startswith("tools.")]:
            del sys.modules[name]
        sys.modules.update(saved)


def test_chart_labels_put_the_city_first_and_keep_the_brand() -> None:
    from tools import build_reply

    names = ["Apple Roseville", "Apple Fashion Fair", "Apple Irvine Spectrum Center"]
    cities = ["Roseville", "Fresno", "Irvine"]
    labels = build_reply.chart_labels(names, cities)
    assert labels == [
        "Apple Roseville",
        "Fresno — Apple Fashion Fair",
        "Apple Irvine Spectrum Center",
    ]
    # no city column: the names are kept whole
    assert build_reply.chart_labels(names, ["", "", ""]) == names


def test_chart_labels_read_a_city_suffix_and_number_repeats() -> None:
    from tools import build_reply

    labels = build_reply.chart_labels(
        ["Walmart Garden Center — Yreka", "Target — Yreka", "Costco — Yreka"],
        ["", "", ""],
    )
    assert labels[0] == "Yreka — Walmart Garden Center"
    labels = build_reply.chart_labels(
        ["Shop", "Shop", "Cafe"], ["Chico", "Chico", "Chico"]
    )
    assert labels == ["Chico — Shop #1", "Chico — Shop #2", "Chico — Cafe"]
    stores = build_reply.chart_labels(
        ["#1616 2900 Main St", "#1630 1906 Fort Jones Rd"], ["Susanville", "Yreka"]
    )
    assert stores == [
        "Susanville — #1616 2900 Main St",
        "Yreka — #1630 1906 Fort Jones Rd",
    ]


def test_run_stamp_names_the_commit_as_well_as_the_branch(monkeypatch) -> None:
    from tools import deliver_dashboard

    assert deliver_dashboard.revision_hash("abc1234def") == "abc1234"
    monkeypatch.setenv("CRC_DOCS_REF", "some-branch")
    monkeypatch.setattr(deliver_dashboard, "revision_hash", lambda ref: "abc1234")
    assert deliver_dashboard.run_stamp().endswith("crc-docs some-branch @ abc1234")
    monkeypatch.setattr(deliver_dashboard, "revision_hash", lambda ref: "")
    assert deliver_dashboard.run_stamp().endswith("crc-docs some-branch")


def test_a_full_link_over_the_limit_is_left_out(tmp_path, monkeypatch, capsys) -> None:
    import shutil

    from tools import deliver_dashboard

    monkeypatch.setenv("CRC_DOCS_NO_SHORTEN", "1")
    src = next((p for p in Path("pipeline_output").glob("how_hot/summary.json")), None)
    if src is None:
        pytest.skip("needs a how_hot run in pipeline_output")
    shutil.copy(src, tmp_path / "summary.json")
    link = deliver_dashboard.deliver("how_hot", tmp_path, local=True)
    final = (tmp_path / "reply_final.md").read_text(encoding="utf-8")
    assert f"- [Open the live dashboard]({link})" in final
    assert "Full link:" in capsys.readouterr().out
    # a long link always stays in the answer, with a note that it may be cut when copied
    assert "may be cut or contain errors" in final
    assert "use the dashboard file below" in final


# ------------------------------------------------------------------ link templates
def _template_run(name: str = "how_hot_station") -> dict:
    import copy

    from tools import build_dashboard_page as page

    templates = page.link_templates()
    if name not in templates:
        pytest.skip("tools/link_templates.json has no such template")
    return copy.deepcopy(templates[name]["s"])


def _other_place(spec: dict) -> dict:
    spec["subtitle"] = "Kyoto, Japan"
    spec["answer"] = spec["answer"].replace("Phoenix", "Kyoto, Japan")
    return spec


def test_a_template_link_is_shorter_and_decodes_to_the_same_spec() -> None:
    from tools import build_dashboard_page as page

    spec = _other_place(_template_run())
    plain = page.encode_link(spec)
    link = page.encode_link(spec, template="how_hot")
    assert len(link) < len(plain) / 2
    assert page.decode_link(link)["spec"] == page.thin_series(spec)
    # a skill without templates keeps the old format
    assert page.encode_link(spec, template="nothing") == plain
    assert page.decode_link(plain)["spec"] == page.thin_series(spec)


def test_a_link_for_another_template_version_is_refused() -> None:
    from tools import build_dashboard_page as page

    link = page.encode_link(_template_run(), template="how_hot")
    page_url, data = link.split("#", 1)
    name, ident, rest = data.split(".", 2)
    with pytest.raises(ValueError, match="another version"):
        page.decode_link(f"{page_url}#{name}.{'0' * 8}.{rest}")
    with pytest.raises(ValueError, match="another version"):
        page.decode_link(f"{page_url}#gone.{ident}.{rest}")


def test_the_hosted_page_reads_a_template_link_the_way_python_does(tmp_path) -> None:
    import json
    import shutil
    import subprocess

    from tools import build_dashboard_page as page

    node = shutil.which("node")
    if node is None:
        pytest.skip("needs node")
    spec = _other_place(_template_run())
    link = page.encode_link(spec, template="how_hot")
    boot = page.VIEWER_BOOT.replace(
        "TEMPLATES_SOURCE", json.dumps(page.viewer_templates())
    ).replace("BOOT_SOURCE", '""')
    script = (
        "const hash = process.argv[1];"
        "globalThis.location = { hash };"
        "globalThis.window = {};"
        "const el = () => ({ style: {}, prepend() {}, appendChild() {} });"
        "globalThis.document = { getElementById: el, createElement: el,"
        " querySelector: el, body: el(), title: '' };"
        f"{boot}\n"
        "setTimeout(() => console.log(JSON.stringify(window.SPEC ?? null)), 500);"
    )
    done = subprocess.run(
        [node, "-e", script, "#" + link.split("#", 1)[1]],
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(done.stdout) == page.thin_series(spec)


def test_each_hosted_page_carries_the_templates_of_its_own_dashboards(tmp_path) -> None:
    from tools import build_dashboard_page as page

    templates = page.link_templates()
    if not templates or not (page.ASSETS / "crc-viz-charts.js").is_file():
        pytest.skip("needs templates and the crc-viz bundle")
    # the id as the page writes it, so eight hex characters inside base64 cannot match
    mapped = {n: f'"i":"{t["i"]}"' for n, t in templates.items() if t["s"].get("map")}
    plain = {
        n: f'"i":"{t["i"]}"' for n, t in templates.items() if not t["s"].get("map")
    }
    assert mapped and plain
    charts = page.build_viewer(tmp_path / "charts", with_map=False).read_text("utf-8")
    assert all(i in charts for i in plain.values())
    assert not any(i in charts for i in mapped.values())
    if (page.ASSETS / "crc-viz.js").is_file():
        with_map = page.build_viewer(tmp_path / "map", with_map=True).read_text("utf-8")
        assert all(i in with_map for i in mapped.values())
        assert not any(i in with_map for i in plain.values())


@pytest.mark.parametrize(
    ("skill", "folder", "geo"),
    [("sites", "sites", "sites.geojson"), ("company", "company", "locations.geojson")],
)
def test_a_map_link_continues_its_template_and_keeps_every_location(
    skill: str, folder: str, geo: str
) -> None:
    import json

    from tools import build_dashboard_page as page
    from tools import dashboard_specs as specs

    root = Path("pipeline_output") / folder
    if not (root / "summary.json").is_file() or skill not in page.link_templates():
        pytest.skip(f"needs a {skill} run in pipeline_output")
    summary = json.loads((root / "summary.json").read_text(encoding="utf-8"))
    geojson = json.loads((root / geo).read_text(encoding="utf-8"))
    spec = getattr(specs, skill)(summary, geojson)
    plain, link = page.encode_link(spec), page.encode_link(spec, template=skill)
    assert len(link) < len(plain) / 2
    assert page.decode_link(link) == page.decode_link(plain)
    assert page.decode_link(link)["geo"]["r"], "the locations travel in the link"


def test_every_pipeline_fetches_the_link_templates() -> None:
    root = Path(__file__).resolve().parents[1]
    assert (root / "tools" / "link_templates.json").is_file()
    for name in (
        "how_hot_will_it_get",
        "how_hard_will_it_rain",
        "will_my_farm_get_drier",
        "which_sites_are_most_at_risk",
        "how_exposed_is_this_company",
    ):
        assert (
            '"tools/link_templates.json"'
            in (root / "pipelines" / f"{name}.py").read_text()
        )


def test_the_hosted_page_reads_a_map_template_link_and_rebuilds_its_locations() -> None:
    import json
    import shutil
    import subprocess

    from tools import build_dashboard_page as page
    from tools import dashboard_specs as specs

    node = shutil.which("node")
    root = Path("pipeline_output/sites")
    if node is None or not (root / "summary.json").is_file():
        pytest.skip("needs node and a sites run in pipeline_output")
    summary = json.loads((root / "summary.json").read_text(encoding="utf-8"))
    geojson = json.loads((root / "sites.geojson").read_text(encoding="utf-8"))
    spec = specs.sites(summary, geojson)
    link = page.encode_link(spec, template="sites")
    assert link.split("#", 1)[1].startswith("sites.")
    boot = page.VIEWER_BOOT.replace(
        "TEMPLATES_SOURCE", json.dumps(page.viewer_templates(True))
    ).replace("BOOT_SOURCE", '""')
    script = (
        "globalThis.location = { hash: process.argv[1] }; globalThis.window = {};"
        "const el = () => ({ style: {}, prepend() {}, appendChild() {} });"
        "globalThis.document = { getElementById: el, createElement: el,"
        " querySelector: el, body: el(), title: '' };"
        f"{boot}\n"
        "setTimeout(() => console.log(JSON.stringify(window.SPEC.map.geojson)), 500);"
    )
    done = subprocess.run(
        [node, "-e", script, "#" + link.split("#", 1)[1]],
        capture_output=True,
        text=True,
        check=True,
    )
    shown = json.loads(done.stdout)["features"]
    assert len(shown) == len(geojson["features"])
    assert {f["properties"]["title"] for f in shown} == {
        f["properties"]["title"] for f in geojson["features"]
    }


def test_every_pipeline_requires_the_short_link_answer():
    import importlib

    import pytest

    for name in (
        "how_hot_will_it_get",
        "how_hard_will_it_rain",
        "which_sites_are_most_at_risk",
        "will_my_farm_get_drier",
        "how_exposed_is_this_company",
    ):
        module = importlib.import_module(f"pipelines.{name}")
        with pytest.raises(SystemExit) as stop:
            module.main(["--output", "unused"])
        assert stop.value.code == 2, name


def test_the_short_link_posts_plain_data_not_the_template_form(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The link service stores plain packed data (it checks it unpacks to a dashboard)."""
    import shutil

    from tools import build_dashboard_page as page
    from tools import deliver_dashboard

    src = next((p for p in Path("pipeline_output").glob("how_hot/summary.json")), None)
    if src is None:
        pytest.skip("needs a how_hot run in pipeline_output")
    shutil.copy(src, tmp_path / "summary.json")
    seen: list[str] = []
    monkeypatch.setattr(
        deliver_dashboard, "short_link", lambda link: seen.append(link) or None
    )
    full = deliver_dashboard.deliver("how_hot", tmp_path, local=True, short=True)
    assert len(seen) == 1 and full
    data = seen[0].partition("#")[2]
    assert data.count(".") == 0, "a template link has dots: name.id.data"
    assert page.decode_link(seen[0])["spec"]


def test_every_pipeline_clears_the_last_answer_before_it_runs(tmp_path: Path) -> None:
    import importlib

    for name in (
        "how_hot_will_it_get",
        "how_hard_will_it_rain",
        "which_sites_are_most_at_risk",
        "will_my_farm_get_drier",
        "how_exposed_is_this_company",
    ):
        module = importlib.import_module(f"pipelines.{name}")
        (tmp_path / "dashboard").mkdir(exist_ok=True)
        for old in ("reply_final.md", "chart.png", "summary.json"):
            (tmp_path / old).write_text("old")
        module.clear_previous_answer(tmp_path)
        assert not (tmp_path / "reply_final.md").exists(), name
        assert not (tmp_path / "chart.png").exists(), name
        assert not (tmp_path / "dashboard").exists(), name
        assert (tmp_path / "summary.json").exists(), "the run rewrites this itself"


def _tiny_png(path):
    import struct
    import zlib

    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    raw = zlib.compress(b"\x00\xff\x00\x00")
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", raw)
        + chunk(b"IEND", b"")
    )
    return path


def test_reply_embeds_the_chart_itself_where_a_workspace_exists(
    tmp_path, monkeypatch
) -> None:
    from tools import build_reply

    workspace = tmp_path / "workspace"
    workspace.mkdir()
    monkeypatch.setattr(build_reply, "WORKSPACE", workspace)
    png = _tiny_png(tmp_path / "c.png")
    text = build_reply.reply_md(_reply_spec(), ["- x"], png, workspace=workspace)
    assert "[[CHART" not in text and "visualize" in text
    assert len(list(workspace.glob("crc-chart-*.html"))) == 1


def test_reply_keeps_the_placeholder_when_embedding_fails(
    tmp_path, monkeypatch
) -> None:
    from tools import build_reply

    monkeypatch.setattr(build_reply, "WORKSPACE", tmp_path / "missing")
    png = _tiny_png(tmp_path / "c.png")
    text = build_reply.reply_md(
        _reply_spec(), ["- x"], png, workspace=tmp_path / "missing"
    )
    assert '[[CHART path="' in text


def test_inline_workspace_uses_the_run_folder_when_the_app_asks(
    tmp_path, monkeypatch
) -> None:
    from tools import build_reply

    monkeypatch.setattr(build_reply, "WORKSPACE", tmp_path / "none")
    monkeypatch.delenv("CRC_DOCS_INLINE_CHARTS", raising=False)
    assert build_reply.inline_workspace(tmp_path) is None
    monkeypatch.setenv("CRC_DOCS_INLINE_CHARTS", "1")
    assert build_reply.inline_workspace(tmp_path) == tmp_path
