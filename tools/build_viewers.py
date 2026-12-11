"""Rebuild the hosted dashboard pages in docs/dashboard (publish with GitHub Pages).

    uv run python tools/build_viewers.py

Run it after ``npm run build`` in tools/crc-viz-bundle. ``docs/dashboard/charts`` serves the
charts-only dashboards and ``docs/dashboard/map`` the ones with a map; both read their
dashboard from the link (see ``tools/build_dashboard_page.py``).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import deliver_dashboard

if __name__ == "__main__":
    folder = Path(__file__).resolve().parents[1] / "docs" / "dashboard"
    for path in deliver_dashboard.build_viewers(folder):
        print(f"Wrote {path}.")
