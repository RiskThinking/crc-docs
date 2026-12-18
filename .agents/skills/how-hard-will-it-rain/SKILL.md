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
`CRC_DOCS_REF=<revision>` so it fetches its dashboard tools and
the crc-viz bundle from the same revision.
In the ChatGPT app's Work Mode (it runs on the person's computer), also set
`CRC_DOCS_INLINE_CHARTS=1` on the pipeline command so it embeds the charts itself.

## Ask first: the short link

Before you look anything up or run anything, ask this in your first message (together
with any question you need to ask about the place), word for word, with nothing added
or changed (no place, company or data names, and never "Riskthinking"):
"To make a short link to the dashboard page I need to send this dashboard's data to CRC's link service. Allow it?"
The delivery step posts the dashboard's data to CRC's link service to make a short
link, so the person decides, not you. Ask even if you expect the service to be blocked,
and never answer for them. The pipeline refuses to run without their answer (`--short-link yes` or `--short-link no`).
Skip the question only when the person already chose CDT and no pipeline will run.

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
python how_hard_will_it_rain.py --name "PLACE" --latitude LAT --longitude LON --area "AREA" --skip-era5 --skip-cdt --short-link yes|no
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
sure are we" and "Next step". Its text is printed at the end of the run between ANSWER START and ANSWER END
(`cat` the file if that output was cut); send it unchanged, with three edits.
Copy it as it is, headings included: the four `##` headings (Interpretation, Table,
Charts, Dashboard and files) are part of the answer, so never turn them into prose,
merge sections, rebuild the table or reword the text:

1. **Charts:** replace each of the two `[[CHART path="..." alt="..."]]` lines with
   its image, in the same order, static and full chat width (not a thumbnail, file
   name or link):
   - **ChatGPT Work Mode:** the pipeline already embedded the charts (it ran with
     `CRC_DOCS_INLINE_CHARTS=1`): a `visualize{...}` line stands in place of each
     `[[CHART ...]]` line. Leave those lines exactly as they are. The PNGs are also
     listed as downloads; attach them as listed, never in place of the chart. Only if a
     `[[CHART ...]]` line is still there, run, from the crc-docs checkout the pipeline
     ran from, `python3 tools/prepare_inline_chart.py "<path>" --alt "<alt>"` (the
     skill folder's `scripts/` has the same file) and paste the one line it prints, on
     its own line, outside a code block. If it reports the image is too large, export
     a smaller PNG.
   - **Another client with an image renderer:** use its final-message format.
   - **Claude, or any client that cannot show an inline image:** under Charts, write
     that the charts are attached as downloads (the chart PNGs listed under Dashboard
     and files) and keep the table. Replace each `[[CHART ...]]` line with that
     sentence; never leave the placeholder in the answer.
   - **ChatGPT, embed fails:** say so under Charts, keep the table and attach the
     chart PNGs as downloads.

   If the file has `[[NO CHART ...]]`, run `python -m pip install matplotlib`, run the
   pipeline again (the downloads are cached) and send the new `reply_final.md`; only if
   that fails, draw the first chart with matplotlib (the 1-in-10-year wettest day in mm for each window of years, value printed on each bar, light to dark blue)
   and show it the same way.
2. **Link and files:** the live link is already the first bullet under Dashboard and
   files. Keep that line exactly as printed, never retyped, shortened or reworded
   (a full link of a few thousand characters is normal when the short-link service cannot be reached: paste it whole) and add no other link; the
   rest of the list is final and file names are plain text. Never attach
   `live_dashboard.html`. The pipeline
   copies the files to the downloads folder (`/mnt/data` in ChatGPT,
   `/mnt/user-data/outputs` in Claude): attach exactly those as download cards after
   your closing lines. A rerun gets new file names from the pipeline: never rename
   files or retype the list. Never claim a file was provided if it was not.
   Attach every file the list names: one card per listed file, so count them against
   the list.
3. **Your words:** optionally up to two sentences after the interpretation bullets
   about the person's situation. Never change a number or the section order.

**The answer is the text the last run printed between ANSWER START and ANSWER END.**
If the first run failed (a download or certificate error), rerun it; the rerun's answer
is the whole answer, with its live link. A run that printed no ANSWER block has no
answer: every run clears the old files, so never use an older `reply_final.md`, never
write your own answer, never swap the link for the dashboard file, and never say a link
could not be made when the pipeline printed one (a short link, or "Full link: N
characters"). Say what failed instead.

**The link is its own last step.** Its
last printed line is the
`- [Open the live dashboard](…)` line. Before sending, make sure the first bullet
under Dashboard and files is exactly that line: same text, complete, never
retyped, shortened or replaced by a description of the dashboard. If your answer's
line differs, copy the printed one over it.

**The short link answer comes from "Ask first: the short link" above.** Do not ask again.
- **They agree:** `--short-link yes`; the pipeline makes the short link.
- **They decline, or your host blocks or reviews the call:** `--short-link no`. The
  first bullet is then the full link the pipeline prints; paste it whole.
- **The service cannot be reached:** the pipeline falls back to the full link by itself.
- **The pipeline printed "Full link: N characters":** copy the last printed line
  exactly, character for character, as the first bullet, and keep the note under it
  (a long link can be cut or changed when copied; the dashboard file opens the same
  dashboard). Never say you cannot copy it, never leave it out and never write a link of
  your own.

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
attached as download cards (one for every listed file).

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
