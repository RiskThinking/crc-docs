"""Turn each skill's ``summary.json`` into a dashboard spec for ``build_dashboard_page``.

One function per skill. They only reshape numbers the pipelines already wrote;
nothing is estimated here. A route that has no data (CDT without a key, a
missing station) simply adds nothing to the page.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from tools.dashboard_colours import (
    CYCLONE_TAUPE,
    HAZARD_COLOUR,
    HEAT_FIRE,
    IMPACT_REDS,
    MEASURED_PAST,
    RANK_DOWN,
    RANK_SAME,
    RANK_UP,
    RED_EARLY,
    RED_LATE,
    SWITCH_ON,
    WATER_BLUE,
)

CRC_OPEN_SOURCE = "CRC Open · SSP5-8.5"
CRC_OPEN_NOTE = (
    "CRC Open covers one high-emissions future (SSP5-8.5) and has no historical "
    "baseline. SSP5-8.5 is a high-emissions scenario, not a prediction."
)
AREA_NOTE = (
    "Values describe a city-sized area, not a street, and come from climate models."
)
HORIZON_NOTE = (
    "A period such as 2076-2085 describes typical conditions around that time, "
    "not a forecast for one year."
)
LICENCE_FOOTER = (
    "CRC Open by Riskthinking.AI, CC BY-NC 4.0 (free for non-commercial use)."
)


def shade_by_value(values: list[float], ramp: list[str] | None = None) -> list[str]:
    """One shade per bar, darker for larger values, scaled from zero so shade matches bar length.

    `ramp` runs light to dark and defaults to the map's damage reds without their palest steps.
    """
    ramp = ramp or IMPACT_REDS[3:]
    high = max(values) or 1
    return [ramp[round(max(v, 0) / high * (len(ramp) - 1))] for v in values]


def place_links(place: dict[str, Any]) -> list[dict[str, str]]:
    """ "View on map" links for a single place: Google Maps and OpenStreetMap, no key needed."""
    lat, lon = place.get("latitude"), place.get("longitude")
    if lat is None or lon is None:
        return []
    return [
        {
            "label": "View on Google Maps",
            "url": f"https://www.google.com/maps/search/?api=1&query={lat},{lon}",
        },
        {
            "label": "OpenStreetMap",
            "url": f"https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map=10/{lat}/{lon}",
        },
    ]


def footer(summary: dict[str, Any]) -> str:
    """Licence line plus the data release and the date the page was generated, when known."""
    parts = [LICENCE_FOOTER.rstrip(".")]
    release = (summary.get("b_crc_open") or {}).get("release")
    if release:
        parts.append(f"Release {release}")
    try:
        made = datetime.fromisoformat(summary["created_at"])
        parts.append(f"generated {made.day} {made:%b %Y}")
    except (KeyError, TypeError, ValueError):
        pass
    return " · ".join(parts)


def where(*parts: str, area: str | None) -> str:
    """The subtitle: the given parts, then the geographic area (region, country, continent)."""
    return " · ".join([p for p in parts if p] + ([area] if area else []))


def site_names(names: list[str], shown: int = 3) -> str:
    """The sites the dashboard covers: up to four by name, else three and a count."""
    if len(names) > shown + 1:
        return f"{', '.join(names[:shown])} and {len(names) - shown} more sites"
    return ", ".join(names[:-1]) + (" and " if len(names) > 1 else "") + names[-1]


def intro_of(answer: str) -> dict[str, Any]:
    """The answer as a headline sentence and up to three short bullets, as in the chat reply."""
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z])", answer.strip())
    return {"headline": parts[0], "bullets": parts[1:4]}


def table_panel(
    title: str, caption: str, depends: list[str], variants: dict[str, Any]
) -> dict[str, Any]:
    """A small table above the charts; each variant is {columns, rows, row?, col?}.

    ``row`` and ``col`` index the row and column the switches have selected. ``rowSets`` and
    ``colSets`` (one entry per row or column, ``None`` for none) are the switch values a click
    on that row or column sets, e.g. ``{"hazard": "wind"}``.
    """
    return {
        "id": "table",
        "title": title,
        "caption": caption,
        "area": "wide",
        "table": True,
        "depends": depends,
        "variants": {
            key: {"kind": "table", "props": props} for key, props in variants.items()
        },
    }


def format_value(value: float, decimals: int) -> str:
    return f"{value:.{decimals}f}"


def signed(value: float, decimals: int, unit: str = "") -> str:
    return f"{'+' if value >= 0 else ''}{value:.{decimals}f}{unit}"


def top_of(shown: int, total: int, noun: str) -> str:
    """ "Top 15 of 52 sites", or "All 10 sites" when nothing is cut off."""
    return f"All {total} {noun}" if shown >= total else f"Top {shown} of {total} {noun}"


def spread(ramp: list[str], count: int) -> list[str]:
    """`count` shades from the dark two thirds of a ramp (the palest vanish on white), light to dark."""
    shades = ramp[2:]
    if count == 1:
        return [shades[-1]]
    return [shades[round(i * (len(shades) - 1) / (count - 1))] for i in range(count)]


def _rp_options(levels: dict[str, dict[str, float]]) -> list[dict[str, str]]:
    periods = sorted({int(rp) for window in levels.values() for rp in window})
    return [{"value": str(rp), "label": f"1 in {rp}"} for rp in periods]


def return_levels_spec(
    summary: dict[str, Any],
    *,
    levels_key: str,
    unit: str,
    metric: str,
    chart_title: str,
    decimals: int,
    ramp: list[str],
    switch: str,
    icon: str,
    default_rp: int = 10,
) -> dict[str, Any]:
    """Dashboard for a "value at a 1-in-N-year return period, per period" answer.

    Used by how-hot (hottest day, °C) and how-hard-rain (wettest day, mm).
    """
    crc = summary["b_crc_open"]
    levels: dict[str, dict[str, float]] = crc[levels_key]
    windows = list(levels)
    first, last = windows[0], windows[-1]
    options = _rp_options(levels)
    is_era5 = not summary.get("a_station") and bool(summary.get("a_era5"))
    station = summary.get("a_station") or summary.get("a_era5") or {}
    past_label = "ERA5 historical reanalysis" if is_era5 else "Measured past"
    station_levels = station.get("return_levels_c") or station.get("return_levels_mm")
    fmt = f"{{:.{decimals}f}}"

    def at(window: str, rp: str) -> float:
        return levels[window][rp]

    def curve_series() -> list[dict[str, Any]]:
        series = [
            {
                "id": w,
                "label": w,
                "points": [{"x": int(rp), "y": v} for rp, v in levels[w].items()],
            }
            for w in windows
        ]
        if station_levels:
            series.insert(
                0,
                {
                    "id": "station",
                    "label": f"{past_label} ({station['station_name']})"
                    if station.get("station_name")
                    else past_label,
                    "color": MEASURED_PAST,
                    "dashed": True,
                    "points": [
                        {"x": int(rp), "y": v} for rp, v in station_levels.items()
                    ],
                },
            )
        return series

    tile_variants = {}
    delta_variants = {}
    for opt in options:
        rp = opt["value"]
        # lowest period lightest, highest darkest, as one shade list per return period
        shaded = dict(
            zip(
                windows,
                shade_by_value(
                    [at(w, rp) - min(at(x, rp) for x in windows) for w in windows],
                    ramp[1:],
                ),
                strict=True,
            )
        )
        change = at(last, rp) - at(first, rp)
        tile_variants[rp] = {
            "label": f"{first}, 1 in {rp}",
            "value": f"{fmt.format(at(first, rp))} {unit}",
            "colour": shaded[first],
            "icon": icon,
            "fill": True,
        }
        delta_variants[rp] = {
            "label": f"{last}, 1 in {rp}",
            "colour": shaded[last],
            "icon": icon,
            "fill": True,
            "value": f"{fmt.format(at(last, rp))} {unit}",
            "note": f"{'+' if change >= 0 else ''}{fmt.format(change)} {unit} vs {first}",
        }
    every = crc.get("baseline_1_in_10_becomes_every_n_years") or {}
    tiles: list[dict[str, Any]] = [
        {"label": "", "depends": "rp", "variants": tile_variants},
        {"label": "", "depends": "rp", "variants": delta_variants},
    ]
    if every.get(last):
        tiles.append(
            {
                "label": f"A {first} 1-in-10 {metric} returns every",
                "value": f"{every[last]:g} years",
                "note": f"by {last}",
                "colour": SWITCH_ON[switch],
                "icon": icon,
            }
        )

    curve_variants = {}
    for opt in options:
        rp = opt["value"]
        curve_variants[rp] = {
            "kind": "curve",
            "props": {
                "series": curve_series(),
                "xScale": "log",
                "xTitle": "1 in N years",
                "yTitle": f"{metric.capitalize()} ({unit})",
                "unit": unit,
                "valueDecimals": decimals,
                "tooltipMode": "x",
                "legendPosition": "top",
                "markers": [{"x": int(rp), "label": f"1 in {rp}"}],
                "colorScheme": spread(ramp, len(windows)),
            },
        }
    rps = [o["value"] for o in options]
    table_columns = ["Return period"] + ([past_label] if station_levels else [])
    table_columns += windows
    table_rows = [
        [f"1 in {rp} years"]
        + (
            [
                f"{fmt.format(station_levels[rp])} {unit}"
                if rp in station_levels
                else "–"
            ]
            if station_levels
            else []
        )
        + [f"{fmt.format(at(w, rp))} {unit}" for w in windows]
        for rp in rps
    ]
    table = table_panel(
        f"{metric.capitalize()} at each return period",
        "A 1-in-10-year value has a 10% chance of happening in any given year. "
        "The row follows the switch above.",
        ["rp"],
        {
            rp: {
                "columns": table_columns,
                "rows": table_rows,
                "row": i,
                "rowSets": [{"rp": r} for r in rps],
            }
            for i, rp in enumerate(rps)
        },
    )
    panels: list[dict[str, Any]] = [
        table,
        {
            "id": "curve",
            "title": f"{metric.capitalize()} by return period",
            "caption": "A 1-in-10-year value has a 10% chance of happening in any given year.",
            "depends": ["rp"],
            "variants": curve_variants,
        },
    ]
    if every:
        panels.append(
            {
                "id": "often",
                "title": "How often it returns",
                "caption": f"Years between events as strong as a {first} 1-in-10 {metric}. Lower means more often.",
                "depends": [],
                "variants": {
                    "": {
                        "kind": "bar",
                        "props": {
                            "categories": list(every),
                            "bars": [
                                {
                                    "id": "years",
                                    "label": "Years between events",
                                    "values": list(every.values()),
                                    "color": spread(ramp, len(every)),
                                }
                            ],
                            "unit": "years",
                            "valueTitle": "Years between events",
                            "valueDecimals": 1,
                            "legendPosition": "none",
                        },
                    }
                },
            }
        )

    caveats = [AREA_NOTE, CRC_OPEN_NOTE, HORIZON_NOTE]
    if station_levels:
        source_text = (
            "ERA5 historical reanalysis (0.25° grid cell)"
            if is_era5
            else "nearest weather station's measured past"
        )
        caveats.append(
            f"The dashed line is the {source_text}. It can differ "
            "from the models, especially for rare extremes."
        )
    place = summary.get("place", {})
    return {
        "title": chart_title,
        "subtitle": where(place.get("name", ""), area=place.get("area")),
        "links": place_links(place),
        "source": CRC_OPEN_SOURCE,
        "answer": summary["answer"],
        "intro": intro_of(summary["answer"]),
        "tiles": tiles,
        "controls": [
            {
                "id": "rp",
                "label": "Return period",
                "options": options,
                "default": str(default_rp),
                "colour": SWITCH_ON[switch],
            }
        ],
        "panels": panels,
        "caveats": caveats,
        "footer": footer(summary),
    }


def how_hot(summary: dict[str, Any]) -> dict[str, Any]:
    return return_levels_spec(
        summary,
        levels_key="return_levels_c",
        unit="°C",
        metric="hottest day",
        chart_title="How hot will the hottest day get?",
        decimals=1,
        ramp=HEAT_FIRE,
        switch="heat",
        icon="heat",
    )


def how_hard_rain(summary: dict[str, Any]) -> dict[str, Any]:
    return return_levels_spec(
        summary,
        levels_key="return_levels_mm",
        unit="mm",
        metric="wettest day",
        chart_title="How hard will it rain?",
        decimals=0,
        ramp=WATER_BLUE,
        switch="water",
        icon="rain",
    )


SITE_HAZARDS = {
    "tx_max": ("Hottest day", "°C", 1),
    "rx1day": ("Wettest day", "mm", 0),
    "fwi": ("Wildfire weather", "FWI", 0),
}
TOP_SITES = 15
SITE_ICON = {"tx_max": "heat", "rx1day": "rain", "fwi": "fire"}
SITE_SWITCH = {"tx_max": "heat", "rx1day": "water", "fwi": "fire"}
# crc-viz colours by hazard family: heat and fire share the orange-to-red ramp, rain is blue.
SITE_RAMPS = {"tx_max": HEAT_FIRE, "rx1day": WATER_BLUE, "fwi": HEAT_FIRE}


def _span(years: list[str]) -> str:
    """'2021-2030', ..., '2031-2040' -> '2021-2040'."""
    return f"{years[0].split('-')[0]}-{years[-1].split('-')[-1]}"


def sites_intro(
    early: str,
    late: str,
    one_in_10: dict[str, dict[str, dict[str, float]]],
    hazards: dict[str, tuple[str, str, int]],
    ranked: Any,
) -> dict[str, Any]:
    """A headline and one bullet per hazard naming the site that changes most, with its values."""
    bullets = []
    for h, (name, unit, dec) in hazards.items():
        site, change = ranked(h, "change")[0]
        values = one_in_10[site][h]
        bullets.append(
            f"{name}: {site}, {signed(change, dec)} {unit} "
            f"({values['early']:.{dec}f} to {values['late']:.{dec}f} {unit})"
        )
    return {
        "headline": f"Largest change in 1-in-10-year values from {early} to {late} "
        f"across {len(one_in_10)} sites (CRC Open, SSP5-8.5).",
        "bullets": bullets,
    }


def sites(summary: dict[str, Any], geojson: dict[str, Any]) -> dict[str, Any]:
    """Which sites are most at risk: ranked bars next to the hazard map."""
    from tools import build_map_page

    crc = summary["b_crc_open"]
    from tools import build_reply

    # the city comes first in every label, as in the inline charts (``Fresno — #12 Main St``)
    labels = build_reply.site_labels(summary)
    one_in_10: dict[str, dict[str, dict[str, float]]] = {
        labels.get(name, name): values for name, values in crc["one_in_10"].items()
    }
    early, late = (_span(crc["windows"][k]) for k in ("early", "late"))
    hazards = {
        h: v for h, v in SITE_HAZARDS.items() if any(h in s for s in one_in_10.values())
    }
    views = {"change": "Change", "early": early, "late": late}

    def ranked(hazard: str, view: str) -> list[tuple[str, float]]:
        rows = [
            (name, vals[hazard][view])
            for name, vals in one_in_10.items()
            if hazard in vals
        ]
        return sorted(rows, key=lambda r: r[1], reverse=True)[:TOP_SITES]

    # map property names carry the nominal years, e.g. tx_max_2025_2035
    map_states: dict[str, dict[str, str]] = {}
    for h, (name, _unit, _dec) in hazards.items():
        found = sorted(
            {
                m.group(1)
                for f in geojson["features"]
                for k in f["properties"]
                if (m := re.fullmatch(rf"{h}_(\d{{4}}_\d{{4}})", k))
            }
        )
        nominal = {"early": found[0], "late": found[-1]} if found else {}
        for v, vlabel in views.items():
            key = f"{h}_change" if v == "change" else f"{h}_{nominal.get(v, '')}"
            map_states[f"{h}|{v}"] = {
                "visKey": key,
                "title": f"{name}, change {early} to {late}"
                if v == "change"
                else f"{name}, {vlabel}",
            }

    tiles, ranked_variants, grouped_variants = [], {}, {}
    tile_variants_top, tile_variants_avg = {}, {}
    for h, (name, unit, dec) in hazards.items():
        site_ramp = SITE_RAMPS[h]
        site_ramp_pair = spread(site_ramp, 2)
        changes = [vals[h]["change"] for vals in one_in_10.values() if h in vals]
        top_name, top_val = ranked(h, "change")[0]
        tile_variants_top[h] = {
            "label": f"Biggest change in {name.lower()}",
            "value": f"{signed(top_val, dec)} {unit}",
            "note": top_name,
            "colour": SWITCH_ON[SITE_SWITCH[h]],
            "icon": SITE_ICON[h],
        }
        tile_variants_avg[h] = {
            "label": f"Average change in {name.lower()}",
            "value": f"{signed(sum(changes) / len(changes), dec)} {unit}",
            "note": f"{early} to {late}, {len(changes)} sites",
            "colour": SWITCH_ON[SITE_SWITCH[h]],
            "icon": SITE_ICON[h],
        }
        for v, vlabel in views.items():
            rows = ranked(h, v)
            n_sites = sum(1 for vals in one_in_10.values() if h in vals)
            ranked_variants[f"{h}|{v}"] = {
                "kind": "bar",
                "caption": (
                    f"{top_of(len(rows), n_sites, 'sites')} by change in the 1-in-10-year {name.lower()}, {early} to {late}."
                    if v == "change"
                    else f"{top_of(len(rows), n_sites, 'sites')} by 1-in-10-year {name.lower()}, {vlabel}."
                ),
                "props": {
                    "categories": [r[0] for r in rows],
                    "bars": [
                        {
                            "id": "v",
                            "label": f"{name} {vlabel}",
                            "values": [r[1] for r in rows],
                            "color": shade_by_value(
                                [r[1] for r in rows], site_ramp[2:]
                            ),
                        }
                    ],
                    "orientation": "horizontal",
                    "unit": unit,
                    "valueTitle": f"{name} ({unit})"
                    + (" change" if v == "change" else ""),
                    "valueDecimals": dec,
                    "legendPosition": "none",
                },
            }
        rows = ranked(h, "change")
        grouped_variants[h] = {
            "kind": "bar",
            "props": {
                "categories": [r[0] for r in rows],
                "bars": [
                    {
                        "id": w,
                        "label": label,
                        "values": [one_in_10[r[0]][h][w] for r in rows],
                        "color": color,
                    }
                    for w, label, color in (
                        ("early", early, site_ramp_pair[0]),
                        ("late", late, site_ramp_pair[1]),
                    )
                ],
                "orientation": "horizontal",
                "unit": unit,
                "valueTitle": f"{name} ({unit})",
                "valueDecimals": dec,
                "legendPosition": "top",
            },
        }
    # Slope chart: one line per site from the early to the late value. Labels carry the site's
    # position in each period on the same scale as the axis (top = most exposed = highest
    # number), so the legend and the lines agree and a climb or drop is stated, not only drawn.
    mid_early, mid_late = (
        (int(w[0].split("-")[0]) + int(w[-1].split("-")[-1])) // 2
        for w in (crc["windows"]["early"], crc["windows"]["late"])
    )
    slope_variants = {}
    for h, (name, unit, dec) in hazards.items():
        have = {site: vals[h] for site, vals in one_in_10.items() if h in vals}
        n_have = len(have)
        rank = {
            w: {
                site: i + 1
                for i, site in enumerate(
                    sorted(have, key=lambda x: have[x][w], reverse=True)
                )
            }
            for w in ("early", "late")
        }
        shown = sorted(have, key=lambda x: have[x]["late"], reverse=True)[:TOP_SITES]
        caption = (
            f"{top_of(len(shown), n_have, 'sites')} by {late} value. ▲ climbs the ranking, "
            f"▼ drops, = stays. Numbers are positions among all {n_have} sites ({n_have} is the "
            "most exposed), as on the axis."
        )

        def lines(
            view: str,
            shown: list[str] = shown,
            rank: dict[str, dict[str, int]] = rank,
            have: dict[str, dict[str, float]] = have,
            n_have: int = n_have,
        ) -> list[dict[str, Any]]:
            out = []
            for site in shown:
                before, after = rank["early"][site], rank["late"][site]
                arrow, colour = (
                    ("▲", RANK_UP)
                    if after < before
                    else ("▼", RANK_DOWN)
                    if after > before
                    else ("=", RANK_SAME)
                )
                # the rank view plots position from the bottom, so the most exposed site is on top
                ys = (
                    (n_have + 1 - before, n_have + 1 - after)
                    if view == "rank"
                    else (have[site]["early"], have[site]["late"])
                )
                out.append(
                    {
                        "id": site,
                        "label": f"{arrow} {site}: {n_have + 1 - before} to {n_have + 1 - after}",
                        "color": colour,
                        "points": [
                            {"x": mid_early, "y": ys[0]},
                            {"x": mid_late, "y": ys[1]},
                        ],
                    }
                )
            return out

        common = {
            "xTitle": "Period midpoint (year)",
            "tooltipMode": "x",
            "legendPosition": "right",
        }
        slope_variants[f"{h}|rank"] = {
            "kind": "curve",
            "caption": caption,
            "props": common
            | {
                "series": lines("rank"),
                "yTitle": f"Exposure position ({n_have} = most exposed)",
                "valueDecimals": 0,
                "showTooltip": False,  # a position number alone would mislead; the legend gives ranks
            },
        }
        slope_variants[f"{h}|value"] = {
            "kind": "curve",
            "caption": caption,
            "props": common
            | {
                "series": lines("value"),
                "yTitle": f"{name} ({unit})",
                "unit": unit,
                "valueDecimals": dec,
            },
        }
    tiles = [
        {"label": "", "depends": "hazard", "variants": tile_variants_top},
        {"label": "", "depends": "hazard", "variants": tile_variants_avg},
        {
            "label": "Sites analysed",
            "value": str(len(one_in_10)),
            "note": "1-in-10-year values",
            "colour": SWITCH_ON[
                "period"
            ],  # the Climate Risk Commons green: not a hazard
            "icon": "pin",
        },
    ]
    first = next(iter(hazards))
    return {
        "title": "Which sites are most at risk?",
        "subtitle": where(
            f"{summary['entity']}, {len(one_in_10)} sites"
            if summary.get("entity")
            else site_names(list(one_in_10)),
            f"{early} to {late}",
            area=summary.get("area"),
        ),
        "source": CRC_OPEN_SOURCE,
        "answer": summary["answer"],
        "intro": sites_intro(early, late, one_in_10, hazards, ranked),
        "tiles": tiles,
        "controls": [
            {
                "id": "hazard",
                "label": "Hazard",
                "options": [
                    {"value": h, "label": v[0], "colour": SWITCH_ON[SITE_SWITCH[h]]}
                    for h, v in hazards.items()
                ],
                "default": first,
            },
            {
                "id": "view",
                "label": "Show",
                "colour": SWITCH_ON["period"],
                "options": [{"value": k, "label": v} for k, v in views.items()],
                "default": "change",
            },
            {
                "id": "slopeview",
                "label": "View",
                "panel": "slope",
                "colour": SWITCH_ON["period"],
                "options": [
                    {"value": "rank", "label": "Rank"},
                    {"value": "value", "label": "Value"},
                ],
                "default": "rank",
            },
        ],
        "map": {
            "title": "Site map",
            "caption": "Follows the hazard and period above.",
            "geojson": geojson,
            "layers": build_map_page.layer_config(geojson),
            "depends": ["hazard", "view"],
            "states": map_states,
        },
        "panels": [
            table_panel(
                "Most exposed sites",
                "Top 10 sites for the hazard and period above; all three hazards shown.",
                ["hazard", "view"],
                {
                    f"{h}|{v}": {
                        "columns": ["Site"]
                        + [f"{n} ({u})" for n, u, _d in hazards.values()],
                        "rows": [
                            [site]
                            + [
                                (signed if v == "change" else format_value)(
                                    one_in_10[site][g][v], d
                                )
                                if g in one_in_10[site]
                                else "–"
                                for g, (_n, _u, d) in hazards.items()
                            ]
                            for site, _ in ranked(h, v)[:10]
                        ],
                        "col": list(hazards).index(h) + 1,
                        "colSets": [None] + [{"hazard": g} for g in hazards],
                    }
                    for h in hazards
                    for v in views
                },
            ),
            {
                "id": "ranking",
                "title": "Ranking",
                "caption": "",
                "tall": True,
                "depends": ["hazard", "view"],
                "variants": ranked_variants,
            },
            {
                "id": "early-late",
                "title": "Start and end of the century",
                "caption": f"The same sites, {early} against {late}.",
                "tall": True,
                "depends": ["hazard"],
                "variants": grouped_variants,
            },
            {
                "id": "slope",
                "title": "Who moves up the ranking",
                "caption": "",
                "area": "wide",
                "tall": True,
                "depends": ["hazard", "slopeview"],
                "variants": slope_variants,
            },
        ],
        "caveats": [
            "Each value is the 1-in-10-year event for a city-sized area, not a street.",
            CRC_OPEN_NOTE,
            HORIZON_NOTE,
            "Hazards are ranked separately: a site's rank in one hazard says nothing about another.",
        ],
        "footer": footer(summary),
    }


SHORT_HAZARD = {"total": "Total", "cyclone": "Hurricane wind", "rx1day": "Heavy rain"}
DISTRIBUTION_RAMP = {"cyclone": CYCLONE_TAUPE, "rx1day": WATER_BLUE}
COMPANY_ICON = {"total": "damage", "cyclone": "wind", "rx1day": "rain"}
COMPANY_SWITCH = {"total": "damage", "cyclone": "cyclone", "rx1day": "water"}
COMPANY_HAZARDS = {
    "total": ("Total expected damage", "total"),
    "cyclone": ("Hurricane wind damage", "storm"),
    "rx1day": ("Heavy rain damage", "downpour"),
}


def company(summary: dict[str, Any], geojson: dict[str, Any]) -> dict[str, Any]:
    """How exposed is this company: damage by hazard, top locations and the map."""
    from tools import build_map_page

    crc = summary["b_crc_open"]
    avg: dict[str, dict[str, float]] = crc["average_expected_damage_pct"]
    hazards = {h: v for h, v in COMPANY_HAZARDS.items() if h in avg}
    # property names carry the years, e.g. storm_damage_2025_2035
    years = sorted(
        {
            m.group(1)
            for f in geojson["features"]
            for k in f["properties"]
            if (m := re.search(r"_damage_(\d{4}_\d{4})$", k))
        }
    )
    windows = {"early": years[0], "late": years[-1]}
    # the answer text names the spans of the ten-year periods, so label with those
    labels = {k: _span(crc["windows"][k]) for k in windows}
    brand = summary.get("brand", "Company")
    n_locations = len(geojson["features"])

    # the city comes first, as in the inline charts; the brand stays in the name
    from tools import build_reply

    props_all = [f["properties"] for f in geojson["features"]]
    place_labels = dict(
        zip(
            map(id, props_all),
            build_reply.chart_labels(
                [p.get("name") or p.get("title") or "Location" for p in props_all],
                [p.get("city") or "" for p in props_all],
            ),
        )
    )

    def loc_name(props: dict[str, Any]) -> str:
        return place_labels[id(props)]

    def ranked(hazard: str, view: str) -> list[tuple[str, float]]:
        key = f"{hazard}_damage_{windows[view]}"
        rows = [
            (loc_name(f["properties"]), f["properties"][key])
            for f in geojson["features"]
            if f["properties"].get(key) is not None
        ]
        return sorted(rows, key=lambda r: r[1], reverse=True)[:TOP_SITES]

    ranked_variants = {}
    for h, (name, prefix) in hazards.items():
        for view, years in windows.items():
            rows = ranked(prefix, view)
            key = f"{prefix}_damage_{years}"
            n_ranked = sum(
                1 for f in geojson["features"] if f["properties"].get(key) is not None
            )
            ranked_variants[f"{h}|{view}"] = {
                "kind": "bar",
                "caption": f"{top_of(len(rows), n_ranked, 'locations')} by {name.lower()}, {labels[view]}.",
                "props": {
                    "categories": [r[0] for r in rows],
                    "bars": [
                        {
                            "id": "v",
                            "label": name,
                            "values": [r[1] for r in rows],
                            "color": shade_by_value([r[1] for r in rows]),
                        }
                    ],
                    "orientation": "horizontal",
                    "unit": "%",
                    "valueTitle": "Expected yearly damage (%)",
                    "valueDecimals": 2,
                    "legendPosition": "none",
                },
            }
    per_hazard = [h for h in hazards if h != "total"]
    grouped = {
        "kind": "bar",
        "props": {
            "categories": [SHORT_HAZARD[h] for h in hazards],
            "bars": [
                {
                    "id": w,
                    "label": labels[w],
                    "values": [avg[h][w] for h in hazards],
                    "color": c,
                }
                for w, c in (("early", RED_EARLY), ("late", RED_LATE))
            ],
            "unit": "%",
            "valueTitle": "Expected yearly damage (%)",
            "valueDecimals": 2,
            "legendPosition": "top",
        },
    }

    def share(h: str, view: str) -> float:
        """The hazard's share of the damage in percent, which is what the donut sizes and labels."""
        return 100 * avg[h][view] / (sum(avg[x][view] for x in per_hazard) or 1)

    donut_variants = {
        view: {
            "kind": "donut",
            "caption": f"Share of average expected damage, {labels[view]}.",
            "props": {
                "slices": [
                    {
                        "id": h,
                        "label": hazards[h][0].replace(" damage", ""),
                        "value": share(h, view),
                        "color": HAZARD_COLOUR[h],
                    }
                    for h in per_hazard
                ],
                "title": brand,
                "titleValue": f"{avg['total'][view]:.2f}%",
                "hoverCaption": "Share from",
                "unit": "%",
                "valueDecimals": 0,
                "minSharePercent": 0,
                "legendPosition": "top",
            },
        }
        for view in windows
    }

    def location_values(prefix: str, view: str) -> list[float]:
        key = f"{prefix}_damage_{windows[view]}"
        return [
            f["properties"][key]
            for f in geojson["features"]
            if f["properties"].get(key) is not None
        ]

    # one distribution per period, over every location; the line marks the company average
    spread_variants = {}
    for h, (_name, prefix) in hazards.items():
        pair = (
            (RED_EARLY, RED_LATE) if h == "total" else spread(DISTRIBUTION_RAMP[h], 2)
        )
        series = [
            {
                "id": view,
                "label": labels[view],
                "values": location_values(prefix, view),
                "percentile": round(avg[h][view], 2),
                "color": pair[i],
            }
            for i, view in enumerate(windows)
        ]
        for dist in ("histogram", "ridgeline"):
            props: dict[str, Any] = {
                "series": series,
                "unit": "%",
                "xTitle": "Expected yearly damage (% of building value)",
            }
            if dist == "histogram":
                props |= {
                    "percent": True,
                    "yTitle": "% of locations",
                    "tooltipMode": "category",  # one tooltip per bin lists both periods
                }
            spread_variants[f"{h}|{dist}"] = {"kind": dist, "props": props}
    n_spread = len(location_values("total", "early"))

    early_tiles, late_tiles = {}, {}
    for h in hazards:
        e, l_ = avg[h]["early"], avg[h]["late"]
        early_tiles[h] = {
            "label": f"{SHORT_HAZARD[h]} damage, {labels['early']}",
            "value": f"{e:.2f}%",
            "note": "average yearly, % of building value",
            "colour": SWITCH_ON[COMPANY_SWITCH[h]],
            "icon": COMPANY_ICON[h],
        }
        late_tiles[h] = {
            "label": f"{SHORT_HAZARD[h]} damage, {labels['late']}",
            "value": f"{l_:.2f}%",
            "note": f"{100 * (l_ / e - 1):+.0f}% vs {labels['early']}" if e else "",
            "colour": SWITCH_ON[COMPANY_SWITCH[h]],
            "icon": COMPANY_ICON[h],
        }
    return {
        "title": "How exposed is this company?",
        "subtitle": where(
            f"{brand}, {n_locations} locations", area=summary.get("area")
        ),
        "source": CRC_OPEN_SOURCE,
        "answer": summary["answer"],
        "intro": intro_of(summary["answer"]),
        "tiles": [
            {"label": "", "depends": "hazard", "variants": early_tiles},
            {"label": "", "depends": "hazard", "variants": late_tiles},
            {
                "label": "Locations analysed",
                "value": str(crc.get("locations_with_all_hazards", n_locations)),
                "note": "with all hazards",
                "colour": SWITCH_ON[
                    "period"
                ],  # the Climate Risk Commons green: not a hazard
                "icon": "pin",
            },
        ],
        "controls": [
            {
                "id": "hazard",
                "label": "Hazard",
                "options": [
                    {
                        "value": h,
                        "label": v[0]
                        .replace(" damage", "")
                        .replace("Total expected", "Total"),
                        "colour": SWITCH_ON[COMPANY_SWITCH[h]],
                    }
                    for h, v in hazards.items()
                ],
                "default": "total",
            },
            {
                "id": "view",
                "label": "Period",
                "colour": SWITCH_ON["period"],
                "options": [{"value": k, "label": v} for k, v in labels.items()],
                "default": "late",
            },
            {
                "id": "dist",
                "label": "Chart",
                "panel": "spread",
                "colour": SWITCH_ON["period"],
                "options": [
                    {"value": "histogram", "label": "Histogram"},
                    {"value": "ridgeline", "label": "Ridgeline"},
                ],
                "default": "histogram",
            },
        ],
        "map": {
            "title": "Location map",
            "caption": "Follows the hazard and period above.",
            "geojson": geojson,
            "layers": build_map_page.layer_config(geojson),
            "depends": ["hazard", "view"],
            # the map's hurricane count belongs to the hurricane hazard
            "follows": {
                key: {"hazard": "cyclone"}
                for key in {
                    k
                    for f in geojson["features"]
                    for k in f["properties"]
                    if k.startswith("hurricanes_within_")
                }
            },
            "states": {
                f"{h}|{view}": {
                    "visKey": f"{prefix}_damage_{windows[view]}",
                    "title": f"{name}, {labels[view]}",
                }
                for h, (name, prefix) in hazards.items()
                for view in windows
            },
        },
        "panels": [
            table_panel(
                "Expected yearly damage",
                "Average location, % of building value per year. The row and period follow the switches above.",
                ["hazard", "view"],
                {
                    f"{h}|{v}": {
                        "columns": [
                            "Hazard",
                            labels["early"],
                            labels["late"],
                            "Change",
                        ],
                        "rows": [
                            [
                                SHORT_HAZARD[g],
                                f"{avg[g]['early']:.2f}%",
                                f"{avg[g]['late']:.2f}%",
                                signed(
                                    100 * (avg[g]["late"] / avg[g]["early"] - 1), 0, "%"
                                )
                                if avg[g]["early"]
                                else "–",
                            ]
                            for g in hazards
                        ],
                        "row": list(hazards).index(h),
                        "col": 1 if v == "early" else 2,
                        "rowSets": [{"hazard": g} for g in hazards],
                        "colSets": [None, {"view": "early"}, {"view": "late"}, None],
                    }
                    for h in hazards
                    for v in windows
                },
            ),
            {
                "id": "ranking",
                "title": "Most exposed locations",
                "caption": "",
                "area": "wide",
                "tall": True,
                "depends": ["hazard", "view"],
                "variants": ranked_variants,
            },
            {
                "id": "spread",
                "title": "Spread across all locations",
                "caption": f"All {n_spread} locations, early and late. The line marks the company average.",
                "area": "wide",
                "depends": ["hazard", "dist"],
                "variants": spread_variants,
            },
            {
                "id": "by-hazard",
                "title": "Damage by hazard",
                "caption": "Average across all locations, early against late.",
                "area": "twothirds",
                "depends": [],
                "variants": {"": grouped},
            },
            {
                "id": "share",
                "title": "What drives the damage",
                "caption": "",
                "area": "third",
                "depends": ["view"],
                "variants": donut_variants,
            },
        ],
        "caveats": [
            "Expected damage is a share of building value per year, assuming equal value per location.",
            CRC_OPEN_NOTE,
            HORIZON_NOTE,
        ]
        + ([crc["assumptions"]] if crc.get("assumptions") else []),
        "footer": footer(summary),
    }


FARM_MEASURES = {
    "annual_rain_typical_mm": ("Typical year's rain", "mm"),
    "annual_rain_1_in_10_dry_mm": ("Rain in a 1-in-10 dry year", "mm"),
    "dry_days_1_in_10": ("Dry days in a 1-in-10 dry year", "days"),
    "longest_dry_spell_1_in_10_days": ("Longest dry spell, 1 in 10 years", "days"),
}


# Rain measures are water blue, dry measures the orange heat ramp, so the two kinds read apart.
FARM_FAMILY = {
    "annual_rain_typical_mm": "water",
    "annual_rain_1_in_10_dry_mm": "water",
    "dry_days_1_in_10": "dry",
    "longest_dry_spell_1_in_10_days": "dry",
}
FARM_ICON = {"water": "rain", "dry": "dry"}
FARM_RAMP = {"water": WATER_BLUE, "dry": HEAT_FIRE}


def farm(summary: dict[str, Any]) -> dict[str, Any]:
    """Will my farm get drier: four dry-weather measures, early against late."""
    crc = summary["b_crc_open"]
    early, late = crc["windows"]
    measures = {k: v for k, v in FARM_MEASURES.items() if k in crc["measures"]}
    data = crc["measures"]

    def sign(x: float) -> str:
        return "+" if x >= 0 else ""

    early_tiles, late_tiles, bar_variants = {}, {}, {}
    for key, (name, unit) in measures.items():
        m = data[key]
        family = FARM_FAMILY[key]
        early_tiles[key] = {
            "label": f"{name}, {early}",
            "value": f"{m[early]:.0f} {unit}",
            "colour": SWITCH_ON[family],
            "icon": FARM_ICON[family],
        }
        late_tiles[key] = {
            "label": f"{name}, {late}",
            "value": f"{m[late]:.0f} {unit}",
            "note": f"{sign(m['change_percent'])}{m['change_percent']:.0f}% vs {early}",
            "colour": SWITCH_ON[family],
            "icon": FARM_ICON[family],
        }
        bar_variants[key] = {
            "kind": "bar",
            "props": {
                "categories": [early, late],
                "bars": [
                    {
                        "id": "v",
                        "label": name,
                        "values": [m[early], m[late]],
                        "color": spread(FARM_RAMP[family], 2),
                    }
                ],
                "unit": unit,
                "valueTitle": f"{name} ({unit})",
                "valueDecimals": 0,
                "legendPosition": "none",
            },
        }
    change = {
        "kind": "bar",
        "props": {
            "categories": [v[0] for v in measures.values()],
            "bars": [
                {
                    "id": "change",
                    "label": "Change",
                    "values": [data[k]["change_percent"] for k in measures],
                    "color": [SWITCH_ON[FARM_FAMILY[k]] for k in measures],
                }
            ],
            "orientation": "horizontal",
            "unit": "%",
            "valueTitle": f"Change from {early} to {late} (%)",
            "valueDecimals": 0,
            "legendPosition": "none",
        },
    }
    tiles: list[dict[str, Any]] = [
        {"label": "", "depends": "measure", "variants": early_tiles},
        {"label": "", "depends": "measure", "variants": late_tiles},
    ]
    returns = crc.get("early_1_in_10_dry_spell_returns_every_n_years_late")
    if returns:
        tiles.append(
            {
                "label": f"A {early} 1-in-10 dry spell returns every",
                "value": f"{returns:g} years",
                "note": f"by {late}",
                "colour": SWITCH_ON["dry"],
                "icon": "dry",
            }
        )
    place = summary.get("place", {})
    return {
        "title": "Will my farm get drier?",
        "subtitle": where(place.get("name", ""), area=place.get("area")),
        "links": place_links(place),
        "source": CRC_OPEN_SOURCE,
        "answer": summary["answer"],
        "intro": intro_of(summary["answer"]),
        "tiles": tiles,
        "controls": [
            {
                "id": "measure",
                "label": "Measure",
                "options": [
                    {
                        "value": k,
                        "label": v[0],
                        "colour": SWITCH_ON[FARM_FAMILY[k]],
                    }
                    for k, v in measures.items()
                ],
                "default": "annual_rain_1_in_10_dry_mm"
                if "annual_rain_1_in_10_dry_mm" in measures
                else next(iter(measures)),
            }
        ],
        "panels": [
            table_panel(
                "Dry-weather measures",
                "Early against late; the row follows the switch above.",
                ["measure"],
                {
                    key: {
                        "columns": ["Measure", early, late, "Change"],
                        "rows": [
                            [
                                f"{name} ({unit})",
                                f"{data[k][early]:.0f}",
                                f"{data[k][late]:.0f}",
                                signed(data[k]["change_percent"], 0, "%"),
                            ]
                            for k, (name, unit) in measures.items()
                        ],
                        "row": list(measures).index(key),
                        "rowSets": [{"measure": k} for k in measures],
                    }
                    for key in measures
                },
            ),
            {
                "id": "measure",
                "title": "Early against late",
                "caption": "",
                "depends": ["measure"],
                "variants": bar_variants,
            },
            {
                "id": "change",
                "title": "How much each measure changes",
                "caption": f"Percent change from {early} to {late}. Dry spells and dry days up means drier.",
                "depends": [],
                "variants": {"": change},
            },
        ],
        "caveats": [AREA_NOTE, CRC_OPEN_NOTE, HORIZON_NOTE],
        "footer": footer(summary),
    }
