"""Build one demo dashboard per skill from existing pipeline outputs.

    uv run python tools/demo_dashboards.py --data pipeline_output --output pipeline_output/dashboards

``--data`` holds one folder per skill (how_hot, how_hard_rain, farm, sites,
company), each with the ``summary.json`` its pipeline wrote. Skills whose folder
is missing are skipped. Writes ``<output>/<skill>/index.html`` and an
``index.html`` that links them all.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import build_dashboard_page as page
from tools import dashboard_specs as specs

SKILLS = {
    "how_hot": ("How hot will the hottest day get?", "charts only", specs.how_hot),
    "how_hard_rain": ("How hard will it rain?", "charts only", specs.how_hard_rain),
    "farm": ("Will my farm get drier?", "charts only", specs.farm),
    "sites": ("Which sites are most at risk?", "charts + map", specs.sites),
    "company": ("How exposed is this company?", "charts + map", specs.company),
}
GEOJSON = {"sites": "sites.geojson", "company": "locations.geojson"}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("pipeline_output"))
    parser.add_argument(
        "--output", type=Path, default=Path("pipeline_output/dashboards")
    )
    args = parser.parse_args(argv)
    built = []
    for folder, (question, variant, make) in SKILLS.items():
        summary_file = args.data / folder / "summary.json"
        if not summary_file.is_file():
            print(f"skip {folder}: {summary_file} not found")
            continue
        extra = []
        if folder in GEOJSON:
            extra.append(json.loads((args.data / folder / GEOJSON[folder]).read_text()))
        spec = make(json.loads(summary_file.read_text()), *extra)
        path = page.build(spec, args.output / folder)
        print(f"{folder}: {path}")
        built.append((folder, question, variant))
    args.output.mkdir(parents=True, exist_ok=True)
    items = "".join(
        f'<li><a href="{f}/index.html">{q}</a> <small>({v})</small></li>'
        for f, q, v in built
    )
    page.write_atomic(
        args.output / "index.html",
        f"<!doctype html><meta charset=utf-8><title>crc-docs dashboards</title>"
        f"<body style='font:16px system-ui;max-width:640px;margin:40px auto'>"
        f"<h1>crc-docs dashboards (prototype)</h1><ul>{items}</ul>",
    )


if __name__ == "__main__":
    main()
