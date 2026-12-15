"""Map layer settings and the packed location format for the crc-viz hazard map.

The dashboard page builder (``tools/build_dashboard_page.py``) and the dashboard specs
(``tools/dashboard_specs.py``) use this to describe the map's layers (which field each
hazard colours by, its unit and colours) and to pack a GeoJSON of locations into the
compact form a live link carries.
"""

from __future__ import annotations

import base64
import re
import zlib
from typing import Any

# Expected yearly damage per location, averaged over the early and late windows
# the pipeline uses (EARLY and LATE in pipelines/how_exposed_is_this_company.py).
DAMAGE_KEYS = ("total_damage_2025_2035", "total_damage_2070_2080")
HAZARD_NAMES = {
    "storm": "Hurricane wind damage",
    "downpour": "Heavy rain damage",
    "total": "Total expected damage",
}
WINDOW_YEARS = ("2025_2035", "2070_2080")
# Sites from pipelines/which_sites_are_most_at_risk.py: 1-in-10-year value per hazard
# in each window (<hazard>_<years>) and the change between them (<hazard>_change).
SITE_HAZARDS = {
    "tx_max": ("Hottest day", "°C"),
    "rx1day": ("Wettest day", "mm"),
    "fwi": ("Wildfire weather", "Fire Weather Index"),
}
SITE_WINDOWS = {"2025_2035": "2025-2035", "2070_2080": "2070-2080", "change": "change"}
# CDT sites (.agents/skills/which-sites-are-most-at-risk): <hazard>_change is the SSP5-8.5
# change from the historical baseline; <hazard>_baseline, <hazard>_<pathway>_2070_2090 and
# <hazard>_<pathway>_change are the baseline, the 2070-2090 value and the change per pathway.
# CDT does not return the Fire Weather Index.
CDT_PATHWAYS = {"ssp126": "SSP1-2.6", "ssp245": "SSP2-4.5", "ssp585": "SSP5-8.5"}
CDT_HAZARDS = tuple(h for h in SITE_HAZARDS if h != "fwi")
# CRC Open sites (tx_max_2070_2080) never have these in a field name; CDT sites always do.
CDT_KEY = r"_ssp|_2070_2090$|_historic_|_baseline$"
SITE_TITLE = "Hottest day, change to 2070-2080"
CDT_SITE_TITLE = "Hottest day, SSP5-8.5 change to 2070-2090"
HURRICANE_COLOURS = ["#fff7ec", "#fdd49e", "#fc8d59", "#d7301f", "#7f0000"]


def pack_geojson(geojson: dict[str, Any]) -> dict[str, Any]:
    """Every location as ``{"k": [numeric keys], "r": [[lon, lat, title, value per key], ...]}``."""
    features = geojson.get("features") or []
    keys: list[str] = []
    for feature in features:
        for key, value in feature.get("properties", {}).items():
            numeric = isinstance(value, (int, float)) and not isinstance(value, bool)
            if numeric and key not in keys and not key.endswith("_id"):
                keys.append(key)
    rows = []
    for feature in features:
        props = feature.get("properties", {})
        lon, lat = feature["geometry"]["coordinates"][:2]
        values = [
            round(props[key], 4)
            if isinstance(props.get(key), float)
            else props.get(key)
            for key in keys
        ]
        rows.append(
            [
                round(lon, 3),
                round(lat, 3),
                props.get("title") or props.get("city") or props.get("name") or "",
            ]
            + values
        )
    return {"k": keys, "r": rows}


def deflate_text(text: str) -> str:
    """Raw-deflate then base64url (no padding): the form every live link carries."""
    packer = zlib.compressobj(9, zlib.DEFLATED, -15)
    packed = packer.compress(text.encode()) + packer.flush()
    return base64.urlsafe_b64encode(packed).decode().rstrip("=")


def key_aliases(hurricanes: str | None = None) -> dict[str, str]:
    """Readable tooltip labels, without units (the units live in ``fieldInfo``)."""
    aliases = {
        f"{hazard}_damage_{years}": f"{name} {years.replace('_', '-')}"
        for hazard, name in HAZARD_NAMES.items()
        for years in WINDOW_YEARS
    }
    if hurricanes:
        aliases[hurricanes] = "Hurricanes within 50 km"
    return aliases


def site_field_info() -> dict[str, dict[str, str]]:
    """Label and unit per site field: CRC Open windows plus CDT pathway changes."""
    info = {
        f"{hazard}_{window}": {"label": f"{name} {label}", "unit": unit}
        for hazard, (name, unit) in SITE_HAZARDS.items()
        for window, label in SITE_WINDOWS.items()
    }
    for hazard in CDT_HAZARDS:
        name, unit = SITE_HAZARDS[hazard]
        info[f"{hazard}_baseline"] = {"label": f"{name} baseline", "unit": unit}
        for pathway, label in CDT_PATHWAYS.items():
            info[f"{hazard}_{pathway}_2070_2090"] = {
                "label": f"{name} {label} 2070-2090",
                "unit": unit,
            }
            info[f"{hazard}_{pathway}_change"] = {
                "label": f"{name} {label} change",
                "unit": unit,
            }
    return info


def extra_site_field_info(props: dict[str, Any]) -> dict[str, dict[str, str]]:
    """Units for site fields the fixed list misses (e.g. ``tx_max_historic_2010``).

    crc-viz falls back to its own unit for a field with no ``fieldInfo`` entry, and
    that unit for ``tx_max`` is K. Any numeric field named after a site hazard gets
    that hazard's unit here, so the map never shows K for values written in °C.
    """
    known = site_field_info()
    extra = {}
    for key, value in props.items():
        if key in known or not isinstance(value, (int, float)):
            continue
        for hazard, (name, unit) in SITE_HAZARDS.items():
            if key == hazard or key.startswith(f"{hazard}_"):
                rest = key[len(hazard) + 1 :].replace("_", " ")
                extra[key] = {"label": f"{name} {rest}".strip(), "unit": unit}
                break
    return extra


def site_aliases() -> dict[str, str]:
    return {key: info["label"] for key, info in site_field_info().items()}


def site_layer(props: dict[str, Any] | None = None) -> dict[str, Any]:
    """Colour sites by how much the hottest day warms; every other field is selectable."""
    extra = extra_site_field_info(props or {})
    cdt = any(re.search(CDT_KEY, key) for key in props or {})
    return {
        "id": "points",
        "visKey": "tx_max_change",
        "title": CDT_SITE_TITLE if cdt else SITE_TITLE,
        "unit": "°C",
        "fieldInfo": {**site_field_info(), **extra},
        "radius": 8,
        "tooltip": {
            "titleKey": "title",
            "valueKeys": [f"{h}_change" for h in SITE_HAZARDS],
            "keyAliases": {
                **site_aliases(),
                **{k: v["label"] for k, v in extra.items()},
            },
        },
    }


def field_info(hurricanes: str | None = None) -> dict[str, dict[str, str]]:
    """Label and unit per field for crc-viz's ``fieldInfo``: damage is % of value."""
    info = {
        key: {"label": label, "unit": "% of value per year"}
        for key, label in key_aliases().items()
    }
    if hurricanes:
        info[hurricanes] = {"label": "Hurricanes within 50 km", "unit": ""}
    return info


def layer_config(geojson: dict[str, Any]) -> list[dict[str, Any]]:
    """Colour points by hurricane count, site climate change, else late-century damage."""
    props: dict[str, Any] = {}  # every field on any feature; the first value wins
    for feature in geojson.get("features") or []:
        for key, value in feature.get("properties", {}).items():
            props.setdefault(key, value)
    hurricanes = next((k for k in props if k.startswith("hurricanes_within_")), None)
    if "tx_max_change" in props and not hurricanes:
        return [site_layer(props)]
    if hurricanes:
        return [
            {
                "id": "points",
                "visKey": hurricanes,
                "title": "Hurricanes within 50 km",
                "unit": "",
                "fieldInfo": field_info(hurricanes),
                "colorScheme": HURRICANE_COLOURS,
                "radius": 6,
                "tooltip": {
                    "titleKey": "city",
                    "valueKeys": [hurricanes, *DAMAGE_KEYS],
                    "keyAliases": key_aliases(hurricanes),
                },
            }
        ]
    if DAMAGE_KEYS[1] in props:
        return [
            {
                "id": "points",
                "visKey": DAMAGE_KEYS[1],
                "title": "Expected yearly damage, 2070-2080",
                "unit": "% of value",
                "fieldInfo": field_info(),
                "radius": 6,
                "tooltip": {
                    "titleKey": "city",
                    "valueKeys": list(DAMAGE_KEYS),
                    "keyAliases": key_aliases(),
                },
            }
        ]
    return []
