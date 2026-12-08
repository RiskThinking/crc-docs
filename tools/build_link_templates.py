"""Write ``tools/link_templates.json``: one reference dashboard spec per skill.

    uv run python tools/build_link_templates.py

A live link carries only what differs from its skill's template (see
``tools/build_dashboard_page.py``), so a link is a fraction of the spec's size. Run this
after changing a skill's dashboard wording or layout, then rebuild the hosted pages with
``uv run python tools/build_viewers.py``. A stale template still gives working links, only
longer ones; a link made for another version of the template tells the page to reload.

The templates come from example runs (``pipeline_output/<run>/summary.json`` and, for a
map, its GeoJSON): each pipeline's default run, plus ``how_hot_kyoto`` from
``pipelines/how_hot_will_it_get.py --name "Kyoto, Japan" --latitude 35.0116
--longitude 135.7681 --output pipeline_output/how_hot_kyoto``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import build_dashboard_page as page
from tools import dashboard_specs as specs

# template -> (spec builder, folder under pipeline_output, GeoJSON file or None). A skill
# can have several templates, one per shape its dashboard takes (a link uses the one it
# differs from least).
SOURCES = {
    # Phoenix: has a nearby weather station, so the dashboard shows its measured past
    "how_hot_station": (specs.how_hot, "how_hot", None),
    # Kyoto, Japan: no station
    "how_hot_plain": (specs.how_hot, "how_hot_kyoto", None),
    "how_hard_rain": (specs.how_hard_rain, "how_hard_rain", None),
    "farm": (specs.farm, "farm", None),
    # the map skills: the template holds the dashboard's text, not its locations
    "sites": (specs.sites, "sites", "sites.geojson"),
    "company": (specs.company, "company", "locations.geojson"),
}


def main(root: Path = Path("pipeline_output")) -> None:
    templates = {}
    for skill, (make, folder, geo) in SOURCES.items():
        summary = json.loads((root / folder / "summary.json").read_text("utf-8"))
        if geo:
            geojson = json.loads((root / folder / geo).read_text("utf-8"))
            spec = page.link_pack(make(summary, geojson))["spec"]
        else:
            spec = page.link_pack(make(summary))["spec"]
        if not page.template_ready(spec):
            raise SystemExit(f"{skill}: the template has a character outside the BMP")
        templates[skill] = spec
    text = json.dumps(templates, separators=(",", ":"), ensure_ascii=False, indent=None)
    page.TEMPLATES_FILE.write_text(text + "\n", encoding="utf-8")
    print(f"Wrote {page.TEMPLATES_FILE} ({len(text):,} bytes, {', '.join(templates)}).")


if __name__ == "__main__":
    main()
