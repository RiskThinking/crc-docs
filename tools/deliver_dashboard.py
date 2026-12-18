"""Hand a skill's dashboard to the person: live link, page file and data files.

Every pipeline calls ``deliver`` as its last step. It prints the lines a skill pastes
into its answer, so the link is never retyped from memory:

    ANSWER: cat reply_final.md
    (the whole answer, live link included, is in reply_final.md)

The live link opens the hosted page (``docs/dashboard``) with the whole dashboard packed
into the link; the page file is the same dashboard as one self-contained HTML file.
"""

from __future__ import annotations

import csv
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from tools import build_dashboard_page as page
from tools import build_reply
from tools import dashboard_specs as specs

BUNDLE_URL = (
    "https://raw.githubusercontent.com/RiskThinking/crc-docs/"
    f"{os.environ.get('CRC_DOCS_REF') or 'main'}/assets/crc-viz"
)
# Tried in order; the data host is preferred (the sandboxes already allow it), and the
# workers.dev address answers while the zone's security rules still block that path.
LINK_APIS = (
    "https://data.riskthinking.ai/crc-link",
    "https://crc-live-link.riskthinking.workers.dev/crc-link",
)
# Cloudflare refuses the default Python user agent, so both calls name this client.
LINK_HEADERS = {"User-Agent": "crc-docs"}
HOST_DOWNLOADS = (Path("/mnt/user-data/outputs"), Path("/mnt/data"))

# skill -> (spec builder, file-name prefix, extra data files worth attaching)
SKILLS = {
    "how_hot": (specs.how_hot, "how-hot", ["return_levels.csv"]),
    "how_hard_rain": (specs.how_hard_rain, "how-hard-rain", ["return_levels.csv"]),
    "farm": (specs.farm, "farm", ["measures.csv"]),
    "sites": (specs.sites, "sites", ["sites.geojson", "site_hazards.csv"]),
    "company": (specs.company, "company", ["locations.geojson", "locations.csv"]),
}


def write_atomic(path: Path, text: str) -> None:
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=path.parent, delete=False, suffix=".tmp"
    ) as handle:
        handle.write(text)
    os.chmod(handle.name, 0o644)
    os.replace(handle.name, path)


def farm_measures_csv(summary: dict) -> str:
    """The farm's four measures, early against late, as CSV (the pipeline writes only JSON)."""
    crc = summary["b_crc_open"]
    early, late = crc["windows"]
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["measure", "unit", early, late, "change_percent"])
    for key, (name, unit) in specs.FARM_MEASURES.items():
        if key in crc["measures"]:
            m = crc["measures"][key]
            writer.writerow([name, unit, m[early], m[late], m["change_percent"]])
    return out.getvalue()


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


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


_WHY: list[str] = []


def short_link(link: str, timeout: float = 10) -> str | None:
    """A short URL on the live-link Worker that redirects to exactly ``link``, or None.

    A chat has to copy the link into its answer, and a model cannot reliably copy a link
    of several thousand characters. The Worker stores the packed
    data for a limited time and returns a short URL; the short URL is used only after it
    is seen to redirect to the same link. Set ``CRC_DOCS_NO_SHORTEN=1`` to keep the long
    link, or ``CRC_DOCS_LINK_API`` to use one other Worker.
    """
    if os.environ.get("CRC_DOCS_NO_SHORTEN"):
        print("Short link not made: CRC_DOCS_NO_SHORTEN is set.")
        return None
    custom = os.environ.get("CRC_DOCS_LINK_API")
    for api in (custom,) if custom else LINK_APIS:
        short = _store_link(link, api.rstrip("/"), timeout)
        if short:
            return short
    print(
        "Short link not made: the link service could not be reached from here "
        f"({'; '.join(_WHY) or 'no reply'}). Use the full link below as the first bullet "
        "of Dashboard and files, with the note under it."
    )
    return None


def _store_link(link: str, api: str, timeout: float) -> str | None:
    viewer, _, data = link.partition("#")
    page = "map" if viewer.rstrip("/").endswith("/map") else "charts"
    request = urllib.request.Request(
        api,
        data=json.dumps({"page": page, "data": data}).encode("utf-8"),
        headers={"Content-Type": "application/json", **LINK_HEADERS},
    )
    short = ""
    try:
        with urllib.request.urlopen(request, timeout=timeout) as reply:
            short = json.loads(reply.read().decode("utf-8")).get("url", "")
        if not (isinstance(short, str) and short.startswith(api + "/")):
            return None
        check = urllib.request.Request(short, headers=LINK_HEADERS)
        urllib.request.build_opener(_NoRedirect).open(check, timeout=timeout)
    except urllib.error.HTTPError as redirect:
        if not short:
            _WHY.append(f"{api.split('/')[2]} HTTP {redirect.code}")
        if redirect.code in (301, 302, 307, 308) and (
            redirect.headers.get("Location") == link
        ):
            return short
    except (OSError, ValueError, AttributeError) as error:
        _WHY.append(f"{api.split('/')[2]} {type(error).__name__}")
    return None


def revision_hash(ref: str, timeout: float = 5) -> str:
    """The short commit hash behind ``ref``, or "" when it cannot be found.

    A branch name looks the same before and after a push, so the stamp also says which
    commit was run: this checkout's HEAD when the tools sit in a git clone, a ref that
    already is a hash, or else what GitHub says the ref points to now.
    """
    if re.fullmatch(r"[0-9a-f]{7,40}", ref):
        return ref[:7]
    try:
        done = subprocess.run(
            [
                "git",
                "-C",
                str(Path(__file__).resolve().parent),
                "rev-parse",
                "--short=7",
                "HEAD",
            ],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        if done.returncode == 0 and re.fullmatch(
            r"[0-9a-f]{7,40}", done.stdout.strip()
        ):
            return done.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        request = urllib.request.Request(
            f"https://api.github.com/repos/RiskThinking/crc-docs/commits/{ref}",
            headers={
                "Accept": "application/vnd.github.sha",
                "User-Agent": "crc-docs",
            },
        )
        with urllib.request.urlopen(request, timeout=timeout) as response:
            sha = response.read().decode("ascii", "replace").strip()
        return sha[:7] if re.fullmatch(r"[0-9a-f]{40}", sha) else ""
    except (OSError, ValueError):
        return ""


def run_stamp() -> str:
    """One line saying when and from which crc-docs revision this answer was built.

    The chat sends it with the answer, so an answer without a fresh stamp was not built
    from this run's ``reply_final.md``.
    """
    revision = os.environ.get("CRC_DOCS_REF") or "main"
    short = revision_hash(revision)
    if not os.environ.get("CRC_DOCS_REF"):  # a clone says which branch it is on
        try:
            branch = subprocess.run(
                [
                    "git",
                    "-C",
                    str(Path(__file__).resolve().parent),
                    "branch",
                    "--show-current",
                ],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            ).stdout.strip()
            revision = branch or revision
        except (OSError, subprocess.SubprocessError):
            pass
    shown = (
        f"{revision} @ {short}"
        if short and not revision.startswith(short)
        else revision
    )
    return (
        time.strftime("Run %Y-%m-%d %H:%M UTC", time.gmtime()) + f" · crc-docs {shown}"
    )


def fresh_prefix(prefix: str) -> str:
    """``prefix``, or ``prefix-2``, ``prefix-3`` ... when a run already left files with it.

    A chat that reruns a skill must not overwrite the earlier download cards, and the
    model must not rename files or rewrite the list by hand: it can drop the link line.
    """
    for folder in HOST_DOWNLOADS:
        if folder.is_dir() and os.access(folder, os.W_OK):
            name, count = prefix, 2
            while any(folder.glob(f"{name}-*")):
                name, count = f"{prefix}-{count}", count + 1
            return name
    return prefix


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


def deliver(
    skill: str, output: Path, local: bool = True, short: bool = True
) -> str | None:
    """Print the dashboard outputs for ``skill`` from the files its pipeline wrote.

    Returns the live link, or None when the dashboard could not be built (the
    pipeline's answer and files are still valid then).
    """
    make, prefix, data_files = SKILLS[skill]
    prefix = fresh_prefix(prefix)
    summary = json.loads((output / "summary.json").read_text(encoding="utf-8"))
    geojson = None
    if skill in ("sites", "company"):
        geojson = json.loads((output / data_files[0]).read_text(encoding="utf-8"))
    spec = make(summary, geojson) if geojson else make(summary)
    if skill == "farm":
        write_atomic(output / "measures.csv", farm_measures_csv(summary))
    # attach only the data files this run wrote (an older pipeline may lack one)
    data_files = [n for n in data_files if (output / n).is_file()]
    link = page.encode_link(spec, template=skill)
    write_atomic(output / "live_dashboard_link.txt", link + "\n")
    write_atomic(
        output / "live_dashboard.html",
        '<!doctype html><meta charset="utf-8"><title>Open the dashboard</title>'
        f'<meta http-equiv="refresh" content="0;url={link}">'
        f'<p><a href="{link}">Open the live dashboard</a></p>\n',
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
    chart = output / "chart.png"
    if not build_reply.draw_chart(spec, chart, skill, summary):
        chart = None
    else:
        print(f"Chart: {chart.resolve()}")
    chart2 = output / "chart-2.png"
    if chart and build_reply.draw_second_chart(skill, summary, geojson, chart2):
        print(f"Chart 2: {chart2.resolve()}")
    else:
        chart2 = None
    files = {f"{prefix}-{n}": output / n for n in data_files}
    # Where the chat can embed charts itself they are inline in the answer, and the PNGs
    # are still offered as downloads.
    workspace = build_reply.inline_workspace(output)
    if chart:
        files = {f"{prefix}-chart.png": chart} | files
    if chart2:
        files = {f"{prefix}-chart-2.png": chart2} | files
    if dashboard:
        files = {f"{prefix}-dashboard.html": dashboard} | files
    shared = publish_downloads(files)
    if not shared:  # no downloads folder: keep the same names beside the run's files
        for name, source in files.items():
            if source.is_file():
                shutil.copy2(source, output / name)
    # The Worker stores plain packed data (it checks it inflates to a dashboard), so the
    # short link carries the plain link; the template form is only for the full link.
    short_url = short_link(page.encode_link(spec)) if short else None
    if not short:
        print("Short link not made: the person did not allow it.")
    short = short_url
    if short:
        print(f"Short link: {short}")
    live = short or link
    if not short:
        print(
            f"Full link: {len(link)} characters. Copy the last printed line exactly, "
            "character for character."
        )
    listing = [f"- [Open the live dashboard]({live})"]
    if not short:  # a long link can be cut or changed when a chat copies it
        listing.append(
            "  - This is a long link, so it may be cut or contain errors when copied. "
            "If it does not open, use the dashboard file below."
        )
    note = " (download button below)" if shared else ""
    if dashboard:
        shown = f"{prefix}-dashboard.html"
        listing.append(
            f"- {shown}: the interactive dashboard as one file{note}; opens in "
            "Chrome, Safari or Firefox"
        )
    if chart:
        shown = f"{prefix}-chart.png"
        listing.append(f"- {shown}: the chart as an image{note}")
    if chart2:
        shown = f"{prefix}-chart-2.png"
        listing.append(f"- {shown}: the second chart as an image{note}")
    kinds = {".csv": "the numbers as a table", ".geojson": "the map data"}
    for name in data_files:
        shown = f"{prefix}-{name}"
        listing.append(f"- {shown}: {kinds[Path(name).suffix]}{note}")
    if not shared:
        listing.append(f"- These files are saved in {output.resolve()}")
    link_file = output / "live_link_line.md"
    if live:
        write_atomic(link_file, listing[0] + "\n")
    reply = output / "reply.md"
    write_atomic(
        reply,
        build_reply.reply_md(
            spec,
            listing,
            chart.resolve() if chart else None,
            skill,
            summary,
            chart2.resolve() if chart2 else None,
            link_file.resolve() if live else None,
        ),
    )
    final = output / "reply_final.md"
    write_atomic(
        final,
        build_reply.reply_md(
            spec,
            listing,
            chart.resolve() if chart else None,
            skill,
            summary,
            chart2.resolve() if chart2 else None,
            stamp=run_stamp(),
            workspace=workspace,
        ),
    )
    print(
        "ANSWER: the text between the ANSWER START and ANSWER END lines below (also "
        f"saved in {final.resolve()}) is the whole answer"
        + (
            ", with the live link already in place"
            if live
            else " (it has no live link)"
        )
        + ". Charts are already "
        "embedded; if a [[CHART ...]] line remains, replace it with its chart image. "
        "Attach the files named in it. Do not rewrite it, shorten the link or add other links; the "
        "file names are plain text."
        + (
            " The live link line is printed once more below, last: the first bullet of "
            "your Dashboard and files must be exactly that line"
            + (" and the note under it stays." if not short else ".")
            if live
            else ""
        )
    )
    print("----- ANSWER START -----")
    print(final.read_text(encoding="utf-8").rstrip())
    print("----- ANSWER END -----")
    if live:
        print(listing[0])
    return link


def build_viewers(folder: Path) -> list[Path]:
    """Write the two hosted pages (``charts`` and ``map``) into ``folder``."""
    return [
        page.build_viewer(folder / "charts", with_map=False),
        page.build_viewer(folder / "map", with_map=True),
    ]
