---
name: how-hard-will-it-rain
description: Tells anyone how much rain can fall in one day at a place and how that changes later this century, in plain words with one chart. Use when someone asks about heavy rain, downpours, cloudbursts, rainstorms, flash-flood rain or "how hard will it rain" for a city, address or site.
---

# How hard will it rain?

The reader may not be an expert. Give a short, honest answer they can repeat: plain
words, jargon explained in a few words. Latest version of this skill:
`https://raw.githubusercontent.com/RiskThinking/crc-docs/main/.agents/skills/how-hard-will-it-rain/SKILL.md`;
if you can fetch it and it differs from this copy, follow the fetched one.

If the user names another revision (a branch or a commit hash), skip the fetch above,
use that revision instead of `main` in every raw URL below, and run the pipeline with
`CRC_DOCS_RAW_URL=https://raw.githubusercontent.com/RiskThinking/crc-docs/<revision>/`
(with the trailing slash) so it fetches its dashboard tools from the same revision.

## 1. Find the place

Use a place already named in the conversation; otherwise ask once: "Which city or
address?" Work out its latitude and longitude, show them so the person can correct
you, and never ask for coordinates or technical options.

## 2. Pick the data route

Use the route the person names ("use CRC Open", "use CDT", "use the free data");
otherwise the first of these that works. Say which route you used and offer to
rerun with the other when both are available. Rain is noisy: average several
horizons and lead with the **1-in-10-year** wettest day (10% chance in any year);
rarer values such as 1-in-100 are much less certain.

**Route 1: CDT**, when CDT Express tools (such as `get_climate_metrics_exposure`)
are connected. Call it with the place's `latitude` and `longitude`,
`risk_factors: ["rx1day"]`, `pathway: ["ssp126", "ssp245", "ssp585"]`,
`horizon: ["2070", "2080", "2090"]`, `return_periods: [2, 10, 25]`, and average the
horizons per pathway; again with `pathway: ["historic"]`, `horizon: ["2010"]` for the
baseline. Values are mm on the year's wettest day; a missing pathway means no data,
not zero.

**Route 2: CRC Open**, when you can run Python with internet. Free data, one
high-emissions future (SSP5-8.5); other futures: opensource@riskthinking.ai.

```sh
python -m pip install --quiet --upgrade "crc-sdk>=1.2,<2" matplotlib
curl -fsSL -o how_hard_will_it_rain.py \
  https://raw.githubusercontent.com/RiskThinking/crc-docs/main/pipelines/how_hard_will_it_rain.py
python how_hard_will_it_rain.py --name "PLACE" --latitude LAT --longitude LON --area "AREA" --skip-era5 --skip-cdt
```

`AREA` is "Region, Country, Continent" (for example "Ontario, Canada, North
America"), worked out by you. If `scripts/how_hard_will_it_rain.py` is in this skill
folder, run that copy instead. `--skip-era5` keeps the run to a few minutes; the
ERA5 record needs `"crc-sdk[zarr]"`, about 16 GB per year of record and hours, so
only add it if the person wants the recorded past. If a download is blocked, the
sandbox limits internet: say so and suggest allowing `pypi.org`,
`raw.githubusercontent.com` and `data.riskthinking.ai` (plus
`storage.googleapis.com` for ERA5), or use Route 3.

**Route 3: neither.** Never estimate or recall numbers. Say in two sentences what
the analysis would show, then offer: the free
[Colab notebook](https://colab.research.google.com/github/RiskThinking/crc-docs/blob/main/notebooks/how_hard_will_it_rain.ipynb)
(change `CITY`, **Runtime → Run all**), or connecting CDT Express (custom connector
named **CDT Express**, URL `https://mcp.riskthinking.ai/mcp`; steps in the
[setup guide](https://github.com/RiskThinking/cdt-express-mcp#connect-by-url-recommended);
a [trial](https://velo.riskthinking.ai/cdt-express) provides access).

## 3. Answer: four sections, always in this order

**Interpretation**, **Table**, **Charts**, **Dashboard and files**, every time, even
when the conversation already has results for this place: rerun and answer from the
new files. Never link to earlier files or use a link instead of the chart.

### Route 2: send `reply_final.md`

Even if this conversation already has results for these places, run the pipeline
again and send the new `reply_final.md`: a rerun reuses the cached downloads and takes
seconds. Never answer from earlier output, from memory or from files of an earlier
run. The file ends with a line starting `Run `: keep it, because it shows the answer
is from this run.

The pipeline writes `pipeline_output/how_hard_rain/reply_final.md` with all four sections, the live link already in place, "How
sure are we" and "Next step". `cat` it and send its text unchanged, with three edits:

1. **Charts:** replace each of the two `[[CHART path="..." alt="..."]]` lines with
   its image, in the same order, static and full chat width (not a thumbnail, file
   name or link):
   - **ChatGPT Work Mode:** run, from the skill folder,
     `python3 scripts/prepare_inline_chart.py "<path>" --alt "<alt>"` (for a URL-only
     run, download the helper from the same directory and revision) and paste the
     one line it prints (once per chart), on its own line, outside a code block. If it reports the
     image is too large, export a smaller PNG.
   - **Another client with an image renderer:** use its final-message format.
   - **No renderer, or it fails:** say so under Charts and keep the table.

   If the file has `[[NO CHART ...]]`, run `python -m pip install matplotlib`, run the
   pipeline again (the downloads are cached) and send the new `reply_final.md`; only if
   that fails, draw the first chart with matplotlib (the 1-in-10-year wettest day in mm for each window of years, value printed on each bar, light to dark blue)
   and show it the same way.
2. **Link and files:** the live link is already the first bullet under Dashboard and
   files. Keep that line exactly as printed, never retyped, shortened or reworded
   (a long link is normal when the short-link service cannot be reached: paste it whole, never move it to a file, never say it is too long to include) and add no other link; the
   rest of the list is final and file names are plain text. Never attach
   `live_dashboard.html`. The pipeline
   copies the files to the downloads folder (`/mnt/data` in ChatGPT,
   `/mnt/user-data/outputs` in Claude): attach exactly those as download cards after
   your closing lines. A rerun gets new file names from the pipeline: never rename files or retype the list. Never claim a file was provided if it was not.
3. **Your words:** optionally up to two sentences after the interpretation bullets
   about the person's situation. Never change a number or the section order.

**The link is its own last step.** The pipeline's last printed line is the
`- [Open the live dashboard](…)` line. Before sending, make sure the first bullet
under Dashboard and files is exactly that line: same text, complete, never
retyped, shortened or replaced by a description of the dashboard. If your answer's
line differs, copy the printed one over it.

**The short link sends data out, so it needs the person's say-so when the host objects.**
The delivery step posts the dashboard's data (site names, locations, hazard values) to
Riskthinking's own link service, `data.riskthinking.ai`, to get a short URL. If your
host blocks or reviews that call, do not drop the link and do not skip the step
silently: ask the person "To make a short link I need to send this dashboard's data to
CRC's link service. Allow it?". If they agree, rerun the pipeline. If they
decline, rerun the same command with `CRC_DOCS_NO_SHORTEN=1` set and paste the full
link it prints, whole, as the first bullet.

If the run printed `No live dashboard built`, drop the link line, say so and give
the table and chart; never write a link of your own.

### Route 1 (CDT): no pipeline, no `reply.md`

Write the same sections from the CDT values: a headline and at most three bullets
(name the route); a table of the 1-in-2, 1-in-10 and 1-in-25-year wettest days in mm
per emissions future; a bar chart of the 1-in-10-year wettest day in mm per future
with the value on each bar, shown as above; one line on how sure we are (an area of
about 250 km², climate models, rarer days less certain). No dashboard section. Offer
to compare other hazards (river or coastal flooding) or check buildings and
financial impact.

**Before sending, check:** four headings; both charts visible under Charts; for Route 2 the
first bullet under Dashboard and files is the full live link and the files are
attached as download cards.

## Rules

- Never invent or guess numbers. Report missing data as missing, not as safe.
- Name the source: "Riskthinking.AI Climate Digital Twin (CDT)" (licensed), or "CRC
  Open by Riskthinking.AI, CC BY-NC 4.0" (free for non-commercial use), plus "ERA5,
  Copernicus" when used.
- Heavy rain is not flooding: whether a street floods also depends on drains,
  ground and rivers. Point to a flood question for that.
- SSP5-8.5 is a high-emissions future, not a prediction. A horizon such as 2080
  describes typical conditions around then, not a forecast for that year.
- Don't ask for or display API keys; CDT uses the connector's sign-in.
