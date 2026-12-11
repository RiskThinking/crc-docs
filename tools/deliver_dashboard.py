"""Hand a skill's dashboard to the person: live link, page file and data files.

Every pipeline calls ``deliver`` as its last step. It prints the lines a skill pastes
into its answer, so the link is never retyped from memory:

    Live dashboard: <link>
    - [Open the live dashboard](<link>)
    - <name>-dashboard.html: ...

The live link opens the hosted page (``docs/dashboard``) with the whole dashboard packed
into the link; the page file is the same dashboard as one self-contained HTML file.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import urllib.request
from pathlib import Path

from tools import build_dashboard_page as page
from tools import dashboard_specs as specs

BUNDLE_URL = (
    "https://raw.githubusercontent.com/RiskThinking/crc-docs/"
    f"{os.environ.get('CRC_DOCS_REF') or 'main'}/assets/crc-viz"
)
HOST_DOWNLOADS = (Path("/mnt/user-data/outputs"), Path("/mnt/data"))

# skill -> (spec builder, file-name prefix, extra data files worth attaching)
SKILLS = {
    "how_hot": (specs.how_hot, "how-hot", ["return_levels.csv"]),
    "how_hard_rain": (specs.how_hard_rain, "how-hard-rain", ["return_levels.csv"]),
    "farm": (specs.farm, "farm", []),
    "sites": (specs.sites, "sites", ["sites.geojson"]),
    "company": (specs.company, "company", ["locations.geojson"]),
}


def write_atomic(path: Path, text: str) -> None:
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=path.parent, delete=False, suffix=".tmp"
    ) as handle:
        handle.write(text)
    os.chmod(handle.name, 0o644)
    os.replace(handle.name, path)


def find_bundle(with_map: bool, download: bool = True) -> Path | None:
    """Folder with the crc-viz files the page needs (charts-only or full), or None."""
    name = "crc-viz" if with_map else "crc-viz-charts"
    files = (f"{name}.js", f"{name}.css")
    here = Path(__file__).resolve().parents[1] / "assets" / "crc-viz"
    if all((here / f).is_file() for f in files):
        return here
    if not download:
        return None
    base = os.environ.get("CRC_VIZ_BASE_URL", BUNDLE_URL).rstrip("/")
    folder = Path(tempfile.mkdtemp(prefix="crc-viz-"))
    try:
        for f in files:
            with urllib.request.urlopen(f"{base}/{f}", timeout=60) as response:
                (folder / f).write_bytes(response.read())
    except OSError as error:
        print(f"Could not download the crc-viz bundle from {base}: {error}")
        return None
    return folder


def publish_downloads(files: dict[str, Path]) -> bool:
    """Copy files into the chat host's downloads folder, if it has one.

    ChatGPT serves files in ``/mnt/data`` and Claude in ``/mnt/user-data/outputs``; the
    chat shows each file there as a download button. Links to file paths (even
    ``sandbox:``) open the sandbox instead of downloading, so the answer must not use them.
    """
    for folder in HOST_DOWNLOADS:
        if not (folder.is_dir() and os.access(folder, os.W_OK)):
            continue
        for name, source in files.items():
            if source.is_file():
                shutil.copy2(source, folder / name)
                print(f"Download file: {folder / name}")
        print(
            f"These files are in the chat's downloads folder {folder}: the chat shows "
            "them as download buttons. Name them in plain text; do not write links."
        )
        return True
    return False


def deliver(skill: str, output: Path, local: bool = True) -> str | None:
    """Print the dashboard outputs for ``skill`` from the files its pipeline wrote.

    Returns the live link, or None when the dashboard could not be built (the
    pipeline's answer and files are still valid then).
    """
    make, prefix, data_files = SKILLS[skill]
    summary = json.loads((output / "summary.json").read_text(encoding="utf-8"))
    geojson = None
    if skill in ("sites", "company"):
        geojson = json.loads((output / data_files[0]).read_text(encoding="utf-8"))
    spec = make(summary, geojson) if geojson else make(summary)
    link = page.encode_link(spec)
    print(f"Live dashboard: {link}")
    write_atomic(output / "live_dashboard_link.txt", link + "\n")
    write_atomic(
        output / "live_dashboard.html",
        '<!doctype html><meta charset="utf-8"><title>Open the dashboard</title>'
        f'<meta http-equiv="refresh" content="0;url={link}">'
        f'<p><a href="{link}">Open the live dashboard</a></p>\n',
    )
    print(
        f"Link files: {(output / 'live_dashboard.html').resolve()} (opens the dashboard "
        f"when opened in a browser) and {(output / 'live_dashboard_link.txt').resolve()} "
        "(the full link as text)"
    )
    viz = find_bundle(bool(spec.get("map")), download=not local)
    dashboard = None
    if viz is not None:
        dashboard = page.build(spec, output / "dashboard", viz)
        print(
            f"Dashboard: {dashboard.resolve()} (one self-contained file; open it in "
            "a browser, the map also needs internet for the basemap)"
        )
    else:
        print(
            "No dashboard file built (crc-viz bundle not found); the live link works."
        )
    for name in data_files:
        print(f"Data: {(output / name).resolve()}")
    files = {f"{prefix}-{n}": output / n for n in data_files}
    if dashboard:
        files = {f"{prefix}-dashboard.html": dashboard} | files
    shared = publish_downloads(files)
    print(
        "Paste this Dashboard and files list into your answer unchanged. The live "
        "dashboard line is the only link; the file names are plain text, never links:"
    )
    print(f"- [Open the live dashboard]({link})")
    note = " (download button below)" if shared else ""
    if dashboard:
        shown = f"{prefix}-dashboard.html" if shared else str(dashboard.resolve())
        print(
            f"- {shown}: the interactive dashboard as one file{note}; opens in "
            "Chrome, Safari or Firefox"
        )
    kinds = {".csv": "the numbers as a table", ".geojson": "the map data"}
    for name in data_files:
        shown = f"{prefix}-{name}" if shared else str((output / name).resolve())
        print(f"- {shown}: {kinds[Path(name).suffix]}{note}")
    return link


def build_viewers(folder: Path) -> list[Path]:
    """Write the two hosted pages (``charts`` and ``map``) into ``folder``."""
    return [
        page.build_viewer(folder / "charts", with_map=False),
        page.build_viewer(folder / "map", with_map=True),
    ]
