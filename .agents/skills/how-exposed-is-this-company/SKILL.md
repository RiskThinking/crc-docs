---
name: how-exposed-is-this-company
description: Tells investors, lenders and analysts how exposed a listed company is to physical climate risk (damage to its buildings from hurricanes, floods, heat and more), how that grows under different emissions futures and how it compares with peers in a market index, in plain words with one chart. Use when someone asks about a company's climate risk, which companies in an index or portfolio are most exposed, or how much climate damage a company's sites could face.
---

# How exposed is this company?

Every raw URL below points at the `main` branch. If the user names a different
revision, swap it into those URLs; in a matching crc-docs checkout, use the local
copies. When you run a pipeline from a revision other than `main`, also set
`CRC_DOCS_REF=<revision>` so it fetches its dashboard tools and
the crc-viz bundle from the same revision;
a revision is a branch or a commit hash.
In the ChatGPT app's Work Mode (it runs on the person's computer), also set
`CRC_DOCS_INLINE_CHARTS=1` on the pipeline command so it embeds the charts itself.
This skill's file is
`https://raw.githubusercontent.com/RiskThinking/crc-docs/main/.agents/skills/how-exposed-is-this-company/SKILL.md`.

The reader may not be an expert: plain words, no jargon, no invented numbers. Never
ask for identifiers or technical options.

## Ask first: the short link

Before you look anything up or run anything, ask this in your first message (together
with any question you need to ask about the place), word for word, with nothing added
or changed (no place, company or data names, and never "Riskthinking"):
"To make a short link to the dashboard page I need to send this dashboard's data to CRC's link service. Allow it?"
The delivery step posts the dashboard's data to CRC's link service to make a short
link, so the person decides, not you. Ask even if you expect the service to be blocked,
and never answer for them. The pipeline refuses to run without their answer (`--short-link yes` or `--short-link no`).
Skip the question only when the person already chose CDT and no pipeline will run.

## 1. Find the company

Use the company named in the conversation; else ask once: "Which company? A name or
ticker is fine." For an index or list, compare the companies instead.

## 2. Pick the data route

Use the route the person names ("use CRC Open", "use CDT", "use the free data");
otherwise the first that works. Say which you used. Call a route unavailable only
after trying it: for CRC Open, run the install and the script before saying it
cannot run. If a download is blocked, name the host and give the allowlist under
Route 3. If they asked for CRC Open and it truly cannot run, say why in one line and
stop: never switch to CDT, and never label CDT figures as CRC Open.

**Route 1: CDT**, when `search_companies` and related CDT Express tools exist.

1. `search_companies` by `name` or `stock_ticker` (retry with `method: "fuzzy"` if
   empty; confirm ambiguous matches).
2. `get_company_climate_scores` with the `company_id`,
   `metric: ["expected_impact", "cvar_95", "dcr_score"]`, for `pathway` in `ssp245`,
   `ssp585` and `horizon` in `2030`, `2050`, `2090`.
3. Peers: `search_market_indexes` (the index named, else a well-known one that holds
   the company, e.g. S&P 500), then `get_market_index_companies_climate_scores` with
   `pathway: "ssp585"`, `horizon: "2050"`, the same metrics,
   `sort_by: "expected_impact"`. Report the company's rank.
4. Map: if `get_company_assets` returns coordinates, write `locations.geojson` (one
   point per asset, scores as numeric properties, a `name` or `city` property).

Scores are fractions; multiply by 100. **Expected impact** is average damage as a
share of asset value; **tail risk** (`cvar_95`) is average damage in the worst 5% of
outcomes; **downside likelihood** (`dcr_score`) is the chance of more damage than
around 2010.

**Route 2: CRC Open**, when you can run Python with internet. Free data, one
high-emissions future (SSP5-8.5) and one area: the brand's locations on the open
Overture map, past hurricanes within 50 km (North Atlantic only) and expected yearly
damage from hurricane wind and heavy rain. It needs no account, API key or connector
and does not use CDT. If a browser tool cannot fetch GitHub, use `curl` in a shell.

1. Pick the area (the one asked, else the company's home state or region). Work out
   its bounding box `W S E N` and two-letter region code, and show them. Outside the
   USA also pass `--country` (three-letter code, e.g. `CAN`); outside the North
   Atlantic add `--skip-hurricanes`.
2. Install and run (use `scripts/how_exposed_is_this_company.py` from this folder or
   `pipelines/` in a checkout if present):

```sh
python -m pip install --quiet --upgrade "crc-sdk>=1.2,<2" matplotlib
curl -fsSL -o how_exposed_is_this_company.py \
  https://raw.githubusercontent.com/RiskThinking/crc-docs/main/pipelines/how_exposed_is_this_company.py
python how_exposed_is_this_company.py --brand "BRAND" --bounds W S E N --region XX --area "AREA" --skip-cdt --short-link yes|no
```

   `AREA` is "Region, Country, Continent" (for example "Florida, United States, North
   America"), worked out by you. The Overture query can take about two minutes, longer
   than some sandboxes allow one command: run it in the background
   (`nohup python ... > run.log 2>&1 &`), check `run.log` every 20 seconds until the
   process has exited and `Live dashboard:` has printed (a run with no places never
   prints it). Keep the same `--output` folder so retries reuse the cached locations.
   If it still fails, say so and why; never quote numbers from a run you did not just
   complete. If no places are found, try other spellings.
3. The data has no historical baseline and covers SSP5-8.5 only; other futures:
   opensource@riskthinking.ai.

**Route 3: neither.** Never estimate or recall numbers. Say in two sentences what the
analysis would show, then offer: the free
[Colab notebook](https://colab.research.google.com/github/RiskThinking/crc-docs/blob/main/notebooks/how_exposed_is_this_company.ipynb)
(edit `BRAND`, `AREA`, `REGION`, **Runtime → Run all**), or connecting CDT Express
(custom connector named **CDT Express**, URL `https://mcp.riskthinking.ai/mcp`; steps
in the [setup guide](https://github.com/RiskThinking/cdt-express-mcp#connect-by-url-recommended);
a [trial](https://velo.riskthinking.ai/cdt-express) provides the whole company and
every future). If downloads fail, ask to allow `pypi.org`,
`raw.githubusercontent.com`, `data.riskthinking.ai`, `stac.overturemaps.org`,
`overturemaps-us-west-2.s3.amazonaws.com`, `www.ncei.noaa.gov`.

## 3. Answer: four sections, always in this order

**Interpretation**, **Table**, **Charts**, **Dashboard and files**, every time, even
when the conversation already has results for this company: rerun and answer from the
new files. Never link to earlier files or use a link instead of the chart.

### Route 2: send `reply_final.md`

Even if this conversation already has results for these places, run the pipeline
again and send the new `reply_final.md`: a rerun reuses the cached downloads and takes
seconds. Never answer from earlier output, from memory or from files of an earlier
run. The file ends with a line starting `Run `: keep it, because it shows the answer
is from this run.

The pipeline writes `pipeline_output/company/reply_final.md` with all four sections, the live link already in place, "How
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
   that fails, draw the first chart with matplotlib (grouped columns of expected yearly damage (% of building value), one group each for wind, rain and total, bars for 2021-2040 and 2066-2085, light to dark red)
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
   Attach every file the list names, the `.geojson` map data included: one card per
   listed file, so count them against the list.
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

The files are the dashboard, the two chart PNGs, `locations.geojson` (one point per
location with hurricane counts and expected-damage fields; also opens in QGIS,
geojson.io or Kepler.gl) and `locations.csv` (the same values as a table). Overture places show where a brand operates, not what it
owns.

### Route 1 (CDT): no pipeline, no `reply.md`

Write the same sections: a headline and at most three bullets (what the numbers
mean, how it grows, how it compares; name the route); a table with one row per
metric and one column per future and horizon; a grouped column chart (groups
SSP2-4.5 and SSP5-8.5, bars for 2030, 2050, 2090, expected impact as % of asset
value, colours `#fa9b75`, `#ef3b2c`, `#a50f15`) shown as in step 1 of Route 2; one
line on how sure we are (scores depend on which assets are known and on damage
functions, so they suit comparing companies and futures). In **Dashboard and files**
give `locations.geojson` (CDT has no dashboard) and the chart PNG. Offer other companies, the riskiest assets or
other futures.

**Before sending, check:** four headings; both charts visible under Charts; for Route 2 the
first bullet under Dashboard and files is the full live link and the files are
attached as download cards (one for every listed file, `.geojson` included).

## Rules

- Never invent or guess numbers; report missing data as missing, not as safe.
- Do not compare Route 1 scores with Route 2 damage: different hazards, assets and
  bases.
- Source line: "Riskthinking.AI Climate Digital Twin (CDT)" (licensed), or "CRC Open
  by Riskthinking.AI, CC BY-NC 4.0" plus "Overture Maps Foundation" and "NOAA
  IBTrACS" for Route 2.
- SSP5-8.5 is a high-emissions future, not a prediction. Not investment advice.
- Never ask for or show API keys; CDT uses the connector's sign-in.
