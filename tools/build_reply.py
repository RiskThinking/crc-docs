"""The chat answer as a file: ``reply.md``, plus its chart as ``chart.png``.

A skill's answer has four sections (interpretation, table, chart, dashboard and files).
Models word and lay them out differently, so the pipeline writes them once, from the
same spec as the dashboard, and the skill tells the model to paste the file unchanged.

``reply_md`` builds the text; ``draw_chart`` draws the chart with matplotlib when it is
installed (it returns False otherwise, and the reply then says the chart is missing).
Rain, farm, sites and company draw their own figure from ``summary.json`` (see
``CUSTOM_CHARTS``); every other spec draws its first bar or curve chart.
"""

from __future__ import annotations

import os
import re
import textwrap
from collections.abc import Callable
from pathlib import Path
from typing import Any

from tools import dashboard_specs as specs
from tools.dashboard_colours import HEAT_FIRE, RED_EARLY, RED_LATE, WATER_BLUE
from tools.prepare_inline_chart import prepare_chart

NEXT_STEP = (
    "**Next step:** this free data covers one high-emissions future. For other futures, "
    "a historical baseline or financial impact, try a "
    "[CDT Express trial](https://velo.riskthinking.ai/cdt-express)."
)
CHART_KINDS = ("curve", "bar")
LINK_BULLET = "- [Open the live dashboard]("


def default_key(spec: dict[str, Any], panel: dict[str, Any]) -> str:
    """The variant key a panel shows with every switch at its default."""
    defaults = {c["id"]: str(c["default"]) for c in spec["controls"]}
    return "|".join(defaults[d] for d in panel.get("depends", []))


def default_variant(spec: dict[str, Any], panel: dict[str, Any]) -> dict[str, Any]:
    return panel["variants"][default_key(spec, panel)]


def markdown_table(spec: dict[str, Any]) -> str:
    """The spec's table panel at the default switches, as a markdown table ('' if none)."""
    panel = next((p for p in spec["panels"] if p.get("table")), None)
    if panel is None:
        return ""
    props = default_variant(spec, panel)["props"]
    columns = props["columns"]
    lines = [
        "| " + " | ".join(columns) + " |",
        "|" + "|".join("---" if i == 0 else "---:" for i in range(len(columns))) + "|",
    ]
    lines += ["| " + " | ".join(str(c) for c in row) + " |" for row in props["rows"]]
    return "\n".join(lines)


def chart_panel(spec: dict[str, Any]) -> dict[str, Any] | None:
    """The first panel the PNG can draw (a bar or curve chart), or None."""
    for panel in spec["panels"]:
        if default_variant(spec, panel)["kind"] in CHART_KINDS:
            return panel
    return None


def _colour(value: Any, index: int, fallback: str = "#888888") -> str:
    if isinstance(value, list):
        return str(value[index % len(value)]) if value else fallback
    return str(value or fallback)


def draw_chart(
    spec: dict[str, Any],
    path: Path,
    skill: str | None = None,
    summary: dict[str, Any] | None = None,
) -> bool:
    """Draw the skill's chart to ``path``; False when it cannot (no matplotlib or data)."""
    if skill in CUSTOM_CHARTS and summary is not None:
        return CUSTOM_CHARTS[skill](summary, path)
    panel = chart_panel(spec)
    if panel is None:
        return False
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return False
    variant = default_variant(spec, panel)
    props = variant["props"]
    # 9 x 4.5 inches at 160 dpi is 1440 px wide, like before, but the text is a third larger
    # relative to the plot, so it stays readable when a chat shrinks the image to column width.
    plt.rcParams.update(
        {
            "font.size": 12,
            "axes.labelsize": 13,
            "xtick.labelsize": 11,
            "ytick.labelsize": 11,
        }
    )
    fig, ax = plt.subplots(figsize=(9, 4.5), dpi=160)
    if variant["kind"] == "curve":
        scheme = props.get("colorScheme") or []
        n = 0
        for series in props["series"]:
            if series.get("color"):
                colour = series["color"]
            else:
                colour = _colour(scheme, n)
                n += 1
            xs = [p["x"] for p in series["points"]]
            ys = [p["y"] for p in series["points"]]
            ax.plot(
                xs,
                ys,
                marker="o",
                color=colour,
                linestyle="--" if series.get("dashed") else "-",
                label=series["label"],
            )
        if props.get("xScale") == "log":
            ax.set_xscale("log")
            ticks = sorted({p["x"] for s in props["series"] for p in s["points"]})
            ax.set_xticks(ticks, [str(t) for t in ticks])
            ax.minorticks_off()
        ax.set_xlabel(props.get("xTitle", ""))
        ax.set_ylabel(props.get("yTitle", ""))
        ax.legend(frameon=False, loc="upper left", fontsize=11)
        ax.grid(True, linestyle=":", alpha=0.5)
    else:
        categories = props["categories"]
        bars = props["bars"]
        horizontal = len(categories) > 6
        width = 0.8 / len(bars)
        for i, bar in enumerate(bars):
            positions = [
                j + i * width - 0.4 + width / 2 for j in range(len(categories))
            ]
            colours = [_colour(bar.get("color"), j) for j in range(len(categories))]
            draw = ax.barh if horizontal else ax.bar
            draw(positions, bar["values"], width, color=colours, label=bar["label"])
        ticks = list(range(len(categories)))
        if horizontal:
            ax.set_yticks(ticks, categories)
            ax.invert_yaxis()
            ax.set_xlabel(props.get("valueTitle", ""))
        else:
            ax.set_xticks(ticks, categories)
            ax.set_ylabel(props.get("valueTitle", ""))
        if len(bars) > 1:
            ax.legend(frameon=False, fontsize=11)
        ax.grid(True, axis="x" if horizontal else "y", linestyle=":", alpha=0.5)
    ax.set_title(panel["title"], loc="left", fontsize=15)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return True


def _pyplot():
    """matplotlib's pyplot with the reply's text sizes, or None when it is not installed."""
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return None
    plt.rcParams.update(
        {
            "font.size": 12,
            "axes.labelsize": 13,
            "xtick.labelsize": 11,
            "ytick.labelsize": 11,
        }
    )
    return plt


def _finish(
    plt, fig, ax_list, path: Path, rect: tuple[float, ...] = (0, 0, 1, 1)
) -> bool:
    """Save ``fig``; ``rect`` leaves room at its edges for text that overhangs the axes."""
    for ax in ax_list:
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
    fig.tight_layout(rect=rect)
    fig.savefig(path)
    plt.close(fig)
    return True


def _value_bars(
    summary: dict[str, Any],
    path: Path,
    title: str,
    ylabel: str,
    labels,
    values,
    decimals=0,
) -> bool:
    plt = _pyplot()
    if plt is None:
        return False
    fig, ax = plt.subplots(figsize=(9, 4.5), dpi=160)
    bars = ax.bar(labels, values, color=specs.spread(WATER_BLUE, len(values)))
    ax.bar_label(bars, fmt=f"%.{decimals}f", padding=3, fontsize=11)
    ax.set_ylabel(ylabel)
    ax.set_title(title, loc="left", fontsize=15)
    ax.set_ylim(0, max(values) * 1.15)
    ax.grid(True, axis="y", linestyle=":", alpha=0.5)
    return _finish(plt, fig, [ax], path)


def draw_rain(summary: dict[str, Any], path: Path) -> bool:
    levels = summary["b_crc_open"]["return_levels_mm"]
    windows = list(levels)
    return _value_bars(
        summary,
        path,
        f"1-in-10-year wettest day, {summary['place']['name']}",
        "mm of rain on the wettest day",
        windows,
        [levels[w]["10"] for w in windows],
    )


def draw_farm(summary: dict[str, Any], path: Path) -> bool:
    measure = summary["b_crc_open"]["measures"]["annual_rain_1_in_10_dry_mm"]
    windows = [k for k in measure if k != "change_percent"]
    return _value_bars(
        summary,
        path,
        f"Rain in a 1-in-10 dry year, {summary['place']['name']}",
        "mm of rain in a year",
        windows,
        [measure[w] for w in windows],
    )


SITE_PANELS = (
    ("tx_max", "Hottest day (°C)"),
    ("rx1day", "Wettest day (mm)"),
    ("fwi", "Wildfire weather (FWI points)"),
)
SITE_LOW, SITE_HIGH, SITE_FLAT = "#fa9b75", "#a50f15", "#ef3b2c"
TOP_PER_PANEL = 10


def _wrap(label: str, width: int = 20, lines: int = 2) -> str:
    """A chart axis label on at most two short lines; what does not fit ends in "…"."""
    return textwrap.fill(
        label,
        width=width,
        break_long_words=False,
        max_lines=lines,
        placeholder="…",
    )


def chart_labels(names: list[str], cities: list[str]) -> list[str]:
    """Axis and table labels for every site or location of a run, city first.

    One rule for the sites and company charts, dashboards and tables, so the same place
    reads the same way:
    - the city comes first (``Fresno — Fashion Fair``), taken from the ``city`` column
      or from a ``name — city`` suffix; a name that already holds it (``Brea Mall``)
      is left as it is;
    - the rest of the name, brand included, is kept whole;
    - places left with the same label are numbered ``#2``, ``#3``.
    """
    parts = []
    for name, city in zip(names, cities):
        city = (city or "").strip()
        head, sep, tail = name.rpartition(" — ")
        if not city and sep and head and tail:
            name, city = head, tail
        rest = re.sub(r"\s+", " ", name).strip(" —-,")
        if city.casefold() in rest.casefold():
            city = ""  # the name already says where it is
        parts.append((city, rest))
    labels = [
        f"{c} — {r}" if c and r else c or r or n for (c, r), n in zip(parts, names)
    ]
    seen = {x: labels.count(x) for x in labels}
    count: dict[str, int] = {}
    out = []
    for x in labels:
        count[x] = count.get(x, 0) + 1
        out.append(f"{x} #{count[x]}" if seen[x] > 1 else x)
    return out


def site_labels(summary: dict[str, Any]) -> dict[str, str]:
    """``chart_labels`` for every site of a sites run, keyed by site name."""
    sites = [
        s for s in summary.get("sites", []) if isinstance(s, dict) and s.get("site")
    ]
    names = [s["site"] for s in sites]
    return dict(zip(names, chart_labels(names, [s.get("city") or "" for s in sites])))


def _site_changes(summary: dict[str, Any], hazard: str) -> list[tuple[str, float]]:
    one_in_10 = summary["b_crc_open"]["one_in_10"]
    rows = [(s, v[hazard]["change"]) for s, v in one_in_10.items() if hazard in v]
    return sorted(rows, key=lambda r: r[1], reverse=True)


def draw_sites(summary: dict[str, Any], path: Path) -> bool:
    plt = _pyplot()
    if plt is None:
        return False
    from matplotlib.colors import LinearSegmentedColormap

    panels = [(h, t) for h, t in SITE_PANELS if _site_changes(summary, h)]
    if not panels:
        return False
    cmap = LinearSegmentedColormap.from_list("risk", [SITE_LOW, SITE_HIGH])
    shown = max(min(len(_site_changes(summary, h)), TOP_PER_PANEL) for h, _ in panels)
    labels = site_labels(summary)
    fig, axes = plt.subplots(
        1, len(panels), figsize=(13, max(4, 0.6 * shown + 1.5)), dpi=160
    )
    axes = [axes] if len(panels) == 1 else list(axes)
    for ax, (hazard, title) in zip(axes, panels):
        rows = _site_changes(summary, hazard)[:TOP_PER_PANEL]
        values = [v for _, v in rows]
        low, high = min(values), max(values)
        colours = [
            cmap((v - low) / (high - low)) if high > low else SITE_FLAT for v in values
        ]
        bars = ax.barh(range(len(rows)), values, color=colours)
        ax.set_yticks(
            range(len(rows)), [_wrap(labels.get(s, s)) for s, _ in rows], fontsize=12
        )
        ax.invert_yaxis()
        ax.bar_label(bars, labels=[f"{v:+.1f}" for v in values], padding=3, fontsize=12)
        ax.set_title(title, loc="left", fontsize=14)
        ax.set_xlim(min(low, 0) * 1.5, max(high, 0) * 1.25 or 1)
        ax.axvline(0, color="black", linewidth=0.8)
        ax.grid(True, axis="x", linestyle=":", alpha=0.5)
        ax.tick_params(axis="x", labelsize=12)
    windows = summary["b_crc_open"]["windows"]
    early, late = (specs._span(windows[k]) for k in ("early", "late"))
    total = len(summary["b_crc_open"]["one_in_10"])
    more = (
        f" (the {TOP_PER_PANEL} largest of {total} sites)"
        if total > TOP_PER_PANEL
        else ""
    )
    fig.suptitle(f"Change in 1-in-10-year values, {early} to {late}{more}", fontsize=16)
    return _finish(plt, fig, axes, path, rect=(0, 0, 0.88, 1))


def draw_company(summary: dict[str, Any], path: Path) -> bool:
    plt = _pyplot()
    if plt is None:
        return False
    crc = summary["b_crc_open"]
    damage = crc["average_expected_damage_pct"]
    groups = [
        (k, n)
        for k, n in (("cyclone", "Wind"), ("rx1day", "Rain"), ("total", "Total"))
        if k in damage
    ]
    early, late = (specs._span(crc["windows"][k]) for k in ("early", "late"))
    fig, ax = plt.subplots(figsize=(9, 4.5), dpi=160)
    width = 0.38
    for i, (key, label, colour) in enumerate(
        (("early", early, RED_EARLY), ("late", late, RED_LATE))
    ):
        values = [damage[k][key] for k, _ in groups]
        positions = [j + (i - 0.5) * width for j in range(len(groups))]
        bars = ax.bar(positions, values, width, color=colour, label=label)
        ax.bar_label(bars, fmt="%.2f%%", padding=3, fontsize=11)
    ax.set_xticks(range(len(groups)), [n for _, n in groups])
    ax.set_ylabel("% of building value a year")
    ax.set_title(f"Expected yearly damage, {summary['brand']}", loc="left", fontsize=15)
    ax.set_ylim(
        0,
        max(
            v
            for g in damage.values()
            for v in g.values()
            if isinstance(v, (int, float))
        )
        * 1.35,
    )
    ax.legend(frameon=False, fontsize=11, loc="upper center", ncol=2)
    ax.grid(True, axis="y", linestyle=":", alpha=0.5)
    return _finish(plt, fig, [ax], path)


CUSTOM_CHARTS: dict[str, Callable[[dict[str, Any], Path], bool]] = {
    "how_hard_rain": draw_rain,
    "farm": draw_farm,
    "sites": draw_sites,
    "company": draw_company,
}


def draw_company_locations(
    summary: dict[str, Any], geojson: dict[str, Any], path: Path
) -> bool:
    """The ten locations with the highest total expected damage in the late period."""
    plt = _pyplot()
    if plt is None or geojson is None:
        return False
    from matplotlib.colors import LinearSegmentedColormap

    late = specs._span(summary["b_crc_open"]["windows"]["late"])
    keys = sorted(
        {
            k
            for f in geojson["features"]
            for k in f["properties"]
            if re.fullmatch(r"total_damage_\d+_\d+", k)
        }
    )
    if not keys:
        return False
    key = keys[-1]  # the latest period
    places = [
        f["properties"]
        for f in geojson["features"]
        if isinstance(f["properties"].get(key), (int, float))
    ]
    names = [p.get("name") or p.get("title") or "Location" for p in places]
    labels = chart_labels(names, [p.get("city") or "" for p in places])
    rows = sorted(
        zip(labels, (p[key] for p in places)), key=lambda r: r[1], reverse=True
    )
    total = len(rows)
    rows = rows[:TOP_PER_PANEL]
    if not rows:
        return False
    labels = [label for label, _ in rows]
    values = [v for _, v in rows]
    low, high = min(values), max(values)
    cmap = LinearSegmentedColormap.from_list("risk", [SITE_LOW, SITE_HIGH])
    colours = [
        cmap((v - low) / (high - low)) if high > low else SITE_FLAT for v in values
    ]
    fig, ax = plt.subplots(figsize=(9, max(4, 0.4 * len(rows) + 1.5)), dpi=160)
    bars = ax.barh(range(len(rows)), values, color=colours)
    ax.set_yticks(range(len(rows)), [_wrap(x, 26) for x in labels], fontsize=11)
    ax.invert_yaxis()
    ax.bar_label(bars, fmt="%.2f%%", padding=3, fontsize=11)
    ax.set_xlim(0, max(values) * 1.18)
    ax.set_xlabel("expected damage, % of building value a year")
    more = f" ({len(rows)} of {total} locations)" if total > len(rows) else ""
    fig.suptitle(
        f"Most exposed locations, {late}{more}", x=0.02, ha="left", fontsize=15
    )
    ax.grid(True, axis="x", linestyle=":", alpha=0.5)
    return _finish(plt, fig, [ax], path)


# per skill: the hazard noun, the summary key of today's 1-in-10 value, its unit and colours
HOW_OFTEN = {
    "how_hot": ("hottest day", "baseline_1_in_10_c", " °C", HEAT_FIRE),
    "how_hard_rain": ("wettest day", "baseline_1_in_10_mm", " mm", WATER_BLUE),
}


def _how_often(skill: str):
    noun, level_key, unit, ramp = HOW_OFTEN[skill]

    def draw(
        summary: dict[str, Any], geojson: dict[str, Any] | None, path: Path
    ) -> bool:
        """How often today's 1-in-10-year event comes back, period by period."""
        crc = summary["b_crc_open"]
        every = crc.get("baseline_1_in_10_becomes_every_n_years")
        plt = _pyplot()
        if plt is None or not every:
            return False
        windows = list(every)
        values = [every[w] for w in windows]
        fig, ax = plt.subplots(figsize=(9, 4.5), dpi=160)
        bars = ax.bar(windows, values, color=specs.spread(ramp, len(values)))
        ax.bar_label(
            bars, labels=[f"every {v:g} yr" for v in values], padding=3, fontsize=11
        )
        ax.set_ylim(0, max(values) * 1.18)
        ax.set_ylabel("years between events")
        level = crc.get(level_key)
        now = f" ({level:.0f}{unit})" if level is not None else ""
        fig.suptitle(
            f"How often today's 1-in-10-year {noun}{now} returns, "
            f"{summary['place']['name']}",
            x=0.02,
            ha="left",
            fontsize=15,
        )
        ax.grid(True, axis="y", linestyle=":", alpha=0.5)
        return _finish(plt, fig, [ax], path)

    return draw


def draw_farm_change(
    summary: dict[str, Any], geojson: dict[str, Any] | None, path: Path
) -> bool:
    """How much each dry-weather measure changes, in percent, rain blue and dryness orange."""
    plt = _pyplot()
    data = summary["b_crc_open"]["measures"]
    measures = [k for k in specs.FARM_MEASURES if k in data]
    if plt is None or not measures:
        return False
    names = [specs.FARM_MEASURES[k][0] for k in measures]
    values = [data[k]["change_percent"] for k in measures]
    colours = [specs.SWITCH_ON[specs.FARM_FAMILY[k]] for k in measures]
    early, late = summary["b_crc_open"]["windows"]  # a dict keyed by period
    fig, ax = plt.subplots(figsize=(9, 4.5), dpi=160)
    bars = ax.barh(names, values, color=colours)
    ax.invert_yaxis()
    ax.bar_label(bars, labels=[f"{v:+.0f}%" for v in values], padding=3, fontsize=11)
    low, high = min(values + [0]), max(values + [0])
    ax.set_xlim(low * 1.9, high * 1.3 or 1)
    ax.axvline(0, color="black", linewidth=0.8)
    ax.set_xlabel(f"change from {early} to {late}, %")
    fig.suptitle(
        f"How much each measure changes, {summary['place']['name']}",
        x=0.02,
        ha="left",
        fontsize=15,
    )
    ax.grid(True, axis="x", linestyle=":", alpha=0.5)
    return _finish(plt, fig, [ax], path)


def draw_sites_early_late(
    summary: dict[str, Any], geojson: dict[str, Any] | None, path: Path
) -> bool:
    """The same sites as the first chart, with their early and late values side by side."""
    plt = _pyplot()
    if plt is None:
        return False
    one_in_10 = summary["b_crc_open"]["one_in_10"]
    panels = [(h, t) for h, t in SITE_PANELS if _site_changes(summary, h)]
    if not panels:
        return False
    shown = max(min(len(_site_changes(summary, h)), TOP_PER_PANEL) for h, _ in panels)
    labels = site_labels(summary)
    fig, axes = plt.subplots(
        1, len(panels), figsize=(13, max(4, 0.8 * shown + 1.5)), dpi=160
    )
    axes = [axes] if len(panels) == 1 else list(axes)
    windows = summary["b_crc_open"]["windows"]
    early, late = (specs._span(windows[k]) for k in ("early", "late"))
    height = 0.38
    for ax, (hazard, title) in zip(axes, panels):
        sites = [s for s, _ in _site_changes(summary, hazard)[:TOP_PER_PANEL]]
        positions = list(range(len(sites)))
        for offset, key, label, colour in (
            (-height / 2, "early", early, RED_EARLY),
            (height / 2, "late", late, RED_LATE),
        ):
            values = [one_in_10[s][hazard][key] for s in sites]
            bars = ax.barh(
                [x + offset for x in positions],
                values,
                height,
                color=colour,
                label=label,
            )
            ax.bar_label(bars, fmt="%.0f", padding=2, fontsize=11)
        ax.set_yticks(positions, [_wrap(labels.get(s, s)) for s in sites], fontsize=12)
        ax.invert_yaxis()
        ax.set_title(title, loc="left", fontsize=14)
        ax.margins(x=0.12)
        ax.tick_params(axis="x", labelsize=12)
        ax.grid(True, axis="x", linestyle=":", alpha=0.5)
    fig.legend(
        *axes[0].get_legend_handles_labels(),
        frameon=False,
        fontsize=13,
        loc="lower center",
        ncol=2,
    )
    fig.suptitle(f"Start and end of the century: {early} against {late}", fontsize=16)
    return _finish(plt, fig, axes, path, rect=(0, 0.05, 0.88, 1))


SECOND_CHARTS: dict[
    str, Callable[[dict[str, Any], dict[str, Any] | None, Path], bool]
] = {
    "how_hot": _how_often("how_hot"),
    "how_hard_rain": _how_often("how_hard_rain"),
    "farm": draw_farm_change,
    "sites": draw_sites_early_late,
    "company": draw_company_locations,
}
SECOND_ALTS = {
    "how_hot": "How often today's 1-in-10-year hottest day returns in each period",
    "how_hard_rain": "How often today's 1-in-10-year wettest day returns in each period",
    "farm": "How much each dry-weather measure changes, in percent",
    "sites": "Early and late values of the hottest day, wettest day and wildfire weather",
    "company": "The ten locations with the highest expected yearly damage",
}


def draw_second_chart(
    skill: str, summary: dict[str, Any], geojson: dict[str, Any] | None, path: Path
) -> bool:
    """Draw the skill's second chart to ``path``; False when it has none or cannot."""
    drawer = SECOND_CHARTS.get(skill)
    return drawer(summary, geojson, path) if drawer else False


def sites_table(summary: dict[str, Any]) -> str:
    """The sites with the largest change in each hazard, combined, hottest day first."""
    one_in_10 = summary["b_crc_open"]["one_in_10"]
    hazards = [
        (h, *specs.SITE_HAZARDS[h]) for h, _ in SITE_PANELS if _site_changes(summary, h)
    ]
    if not hazards:
        return ""
    leaders: dict[str, None] = {}
    for h, *_ in hazards:
        for site, _ in _site_changes(summary, h)[:3]:
            leaders[site] = None
    first = hazards[0][0]
    names = sorted(
        leaders,
        key=lambda s: one_in_10[s].get(first, {}).get("change", -1e9),
        reverse=True,
    )
    best = {
        h: max(one_in_10[s][h]["change"] for s in one_in_10 if h in one_in_10[s])
        for h, *_ in hazards
    }
    lines = [
        "| Site | "
        + " | ".join(f"{label} ({unit})" for _, label, unit, _ in hazards)
        + " |",
        "|---|" + "---:|" * len(hazards),
    ]
    labels = site_labels(summary)
    for site in names:
        cells = []
        for h, _, _, decimals in hazards:
            entry = one_in_10[site].get(h)
            if entry is None:
                cells.append("n/a")
                continue
            text = specs.signed(entry["change"], decimals)
            cells.append(f"**{text}**" if entry["change"] == best[h] else text)
        lines.append(f"| {labels.get(site, site)} | " + " | ".join(cells) + " |")
    lines += ["", f"The 3 largest changes per hazard, of {len(one_in_10)} sites run."]
    return "\n".join(lines)


CUSTOM_ALTS = {
    "how_hard_rain": "1-in-10-year wettest day in mm for each period",
    "farm": "Rain in mm in a 1-in-10 dry year, early and late century",
    "sites": "Change in the hottest day, wettest day and wildfire weather for each site",
    "company": "Expected yearly damage from wind, rain and in total, early and late century",
}


def chart_alt(spec: dict[str, Any], skill: str | None = None) -> str:
    if skill in CUSTOM_ALTS:
        return f"{CUSTOM_ALTS[skill]}: {spec['title']}"
    panel = chart_panel(spec)
    return f"{panel['title']}: {spec['title']}" if panel else spec["title"]


WORKSPACE = Path("/workspace")


def inline_workspace(output: Path) -> Path | None:
    """The folder to write embedded charts to, or None where charts cannot be embedded.

    ChatGPT's sandbox has ``/workspace``; the ChatGPT app's Work Mode runs on the
    person's computer and sets ``CRC_DOCS_INLINE_CHARTS=1``, then the run folder is used.
    """
    if WORKSPACE.is_dir():
        return WORKSPACE
    if os.environ.get("CRC_DOCS_INLINE_CHARTS"):
        return output
    return None


def chart_line(path: Path, alt: str, workspace: Path | None) -> str:
    """The embed line for a chart, or the ``[[CHART]]`` placeholder for the model to fill.

    With a ``workspace`` the chart is embedded here, so the model cannot skip the step.
    """
    if workspace is not None:
        try:
            return prepare_chart(path, workspace, alt)
        except (OSError, ValueError):
            pass
    return f'[[CHART path="{path}" alt="{alt}"]]'


def reply_md(
    spec: dict[str, Any],
    listing: list[str],
    chart: Path | None = None,
    skill: str | None = None,
    summary: dict[str, Any] | None = None,
    chart2: Path | None = None,
    link_file: Path | None = None,
    stamp: str | None = None,
    workspace: Path | None = None,
) -> str:
    """The reply: interpretation, table, chart, dashboard and files, then two closing lines.

    ``listing`` is the ready-made Dashboard and files bullet list from the delivery step.
    A live link can be thousands of characters, and chats cut or skip a very long line in
    a file they print, so with ``link_file`` the link bullet is a short ``[[LIVE LINK ...]]``
    line that points at a one-line file holding it.
    """
    intro = spec.get("intro") or {"headline": spec["answer"], "bullets": []}
    parts = ["## Interpretation", "", f"**{intro['headline']}**", ""]
    parts += [f"- {b}" for b in intro["bullets"]] + [""] if intro["bullets"] else []
    table = (
        sites_table(summary) if skill == "sites" and summary else markdown_table(spec)
    )
    if table:
        parts += ["## Table", "", table, ""]
    parts += ["## Charts", ""]
    if chart is not None:
        parts += [chart_line(chart, chart_alt(spec, skill), workspace), ""]
        if chart2 is not None:
            alt = SECOND_ALTS[skill or ""]
            parts += [chart_line(chart2, f"{alt}: {spec['title']}", workspace), ""]
    else:
        parts += [
            (
                "[[NO CHART: matplotlib is not installed here; draw the chart "
                "yourself from the table, or say it is unavailable]]"
            ),
            "",
        ]
    bullets = list(listing)
    if link_file is not None and bullets and bullets[0].startswith(LINK_BULLET):
        bullets[0] = f'[[LIVE LINK file="{link_file}"]]'
    parts += ["## Dashboard and files", "", *bullets, ""]
    sure = " ".join(spec.get("caveats", [])[:2])
    if sure:
        parts += [f"**How sure are we:** {sure}", ""]
    parts += [NEXT_STEP, ""]
    if stamp:
        parts += [f"_{stamp}_", ""]
    return "\n".join(parts)
