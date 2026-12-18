---
name: which-sites-are-most-at-risk
description: Ranks a list of places (stores, offices, warehouses, plants, homes) by how much their climate changes later this century, hazard by hazard, in plain words with one chart. Use when someone asks which of several sites, locations or properties is most at risk from climate change, heat, heavy rain or wildfire. Not for one farm or one place (use the farm, heat or rain skills).
---

# Which of my sites are most at risk?

Every raw URL below points at the `main` branch. If the user names a different
revision, swap it into those URLs; in a matching crc-docs checkout, use the local
copies. When you run a pipeline from a revision other than `main`, also set
`CRC_DOCS_REF=<revision>` so it fetches its dashboard tools and
the crc-viz bundle from the same revision;
a revision is a branch or a commit hash.
In the ChatGPT app's Work Mode (it runs on the person's computer), also set
`CRC_DOCS_INLINE_CHARTS=1` on the pipeline command so it embeds the charts itself.
This skill's file is
`https://raw.githubusercontent.com/RiskThinking/crc-docs/main/.agents/skills/which-sites-are-most-at-risk/SKILL.md`.

The reader may not be an expert: plain words, no jargon, no invented numbers. Never
ask for coordinates or technical options.

## Ask first: the short link

Before you look anything up or run anything, ask this in your first message (together
with any question you need to ask about the place), word for word, with nothing added
or changed (no place, company or data names, and never "Riskthinking"):
"To make a short link to the dashboard page I need to send this dashboard's data to CRC's link service. Allow it?"
The delivery step posts the dashboard's data to CRC's link service to make a short
link, so the person decides, not you. Ask even if you expect the service to be blocked,
and never answer for them. The pipeline refuses to run without their answer (`--short-link yes` or `--short-link no`).
Skip the question only when the person already chose CDT and no pipeline will run.

## 1. Collect the sites

Use every place already in the conversation or an attached file; else ask once:
"Which places should I compare? Names or addresses are fine." If the person names a
company or brand without a list, get its real locations (its own store or office
directory, or the how-exposed-is-this-company skill's open-map lookup) and map all
of them. Never invent, sample or trim sites; if you can only get some, say how many
and from where. Work out each latitude and longitude, show a short list (or the
count, for more than 25) so the person can correct you, and give every site a short
unique name. The map takes every site; the table and chart show the leaders. For
more than about 100 sites, suggest the Colab notebook.

## 2. Pick the data route

Use the route the person names ("use CRC Open", "use CDT", "use the free data");
otherwise the first that works. Say which you used. Call a route unavailable only
after trying it: for CRC Open, run the install and the script before saying it
cannot run. If a download is blocked, name the host and give the allowlist under
Route 3. If they asked for CRC Open and it truly cannot run, say why in one line and
stop: never switch to CDT, and never label CDT figures as CRC Open. Compare
**1-in-10-year** values (10% chance in any year), averaged over several horizons.

**Route 1: CDT**, when CDT Express tools (such as `get_climate_metrics_exposure`)
exist. For each site call it with `latitude`, `longitude`,
`risk_factors: ["tx_max", "rx1day"]`, `pathway: ["ssp126", "ssp245", "ssp585"]`,
`horizon: ["2070", "2080", "2090"]`, `return_periods: [10]`, average the horizons per
pathway; again with `pathway: ["historic"]`, `horizon: ["2010"]` for the baseline.
`tx_max` is kelvin (subtract 273.15 for °C), `rx1day` is mm; a missing value is no
data, not zero. Rank by the change from the baseline to 2070-2090, and write
`sites.geojson`: one point per site with a `title` (name, plus city when known) and
numeric `tx_max_change`, `rx1day_change` (SSP5-8.5 minus baseline, in °C, mm), plus
`<hazard>_<pathway>_change` for the other pathways; any absolute `tx_max` in °C,
never kelvin; leave out values CDT did not return.

**Route 2: CRC Open**, when you can run Python with internet. Free data, one
high-emissions future (SSP5-8.5); other futures: opensource@riskthinking.ai. It needs
no account, API key or connector and does not use CDT, so a rejected CDT connection
says nothing about it. If a browser tool cannot fetch GitHub, use `curl` in a shell.
Write the sites to `sites.csv` with the header `site,latitude,longitude,city`. Always fill
`city` (the town or city each site is in; take it from the address or the store
directory when the person did not give it): charts and the dashboard put it before the
site name, so a street address alone is not enough. Then run (use `scripts/which_sites_are_most_at_risk.py` from this folder
or `pipelines/` in a checkout if present):

```sh
python -m pip install --quiet --upgrade "crc-sdk>=1.2,<2" matplotlib
curl -fsSL -o which_sites_are_most_at_risk.py \
  https://raw.githubusercontent.com/RiskThinking/crc-docs/main/pipelines/which_sites_are_most_at_risk.py
python which_sites_are_most_at_risk.py --sites sites.csv --area "AREA" [--entity "NAME"] --skip-era5 --skip-cdt --short-link yes|no
```

`AREA` is the regions, countries and continent the sites cover (for example "United
States and Canada, North America"), worked out by you. Add `--entity "NAME"` only
when the person names whose sites these are (a company or portfolio): the dashboard
subtitle then starts with it, otherwise it lists the site names. The run takes
several minutes.

**Route 3: neither.** Never estimate or recall numbers. Say in two sentences what the
screening would show, then offer: the free
[Colab notebook](https://colab.research.google.com/github/RiskThinking/crc-docs/blob/main/notebooks/which_sites_are_most_at_risk.ipynb)
(replace `SITES`, **Runtime → Run all**), or connecting CDT Express (custom connector
named **CDT Express**, URL `https://mcp.riskthinking.ai/mcp`; steps in the
[setup guide](https://github.com/RiskThinking/cdt-express-mcp#connect-by-url-recommended);
a [trial](https://velo.riskthinking.ai/cdt-express) provides access). If downloads
fail, ask to allow `pypi.org`, `raw.githubusercontent.com`, `data.riskthinking.ai`.

## 3. Answer: four sections, always in this order

**Interpretation**, **Table**, **Charts**, **Dashboard and files**, every time, even
when the conversation already has results for these sites: rerun and answer from the
new files. Never link to earlier files or use a link instead of the chart.

### Route 2: send `reply_final.md`

Even if this conversation already has results for these places, run the pipeline
again and send the new `reply_final.md`: a rerun reuses the cached downloads and takes
seconds. Never answer from earlier output, from memory or from files of an earlier
run. The file ends with a line starting `Run `: keep it, because it shows the answer
is from this run.

The pipeline writes `pipeline_output/sites/reply_final.md` with all four sections, the live link already in place, "How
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
   that fails, draw the first chart with matplotlib (horizontal bars of the change in the hottest day (°C), one bar per site, largest first, value at the end of each bar, light red to dark red)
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

The files are the dashboard, the two chart PNGs, `sites.geojson` (one point per site;
also opens in QGIS, geojson.io or Kepler.gl) and `site_hazards.csv` (every value). Name how many sites you ran.

### Route 1 (CDT): no pipeline, no `reply.md`

Write the same sections: a headline naming the sites that change most and from what,
and at most three bullets (name the route); a table of the 3 sites with the largest
change in each hazard, combined, with one short column per hazard (hottest day °C,
wettest day mm), changes with units, the highest value in each column in **bold**;
one chart image with one horizontal-bar panel per hazard, one bar per site, sorted
largest first, value at the bar end, each bar coloured by its change from `#fa9b75`
(smallest in the panel) to `#a50f15` (largest), shown as in step 1 of Route 2; one line on how sure we are. In **Dashboard and files** give
`sites.geojson` (CDT has no dashboard) and the chart PNG. Offer other
emissions futures, more hazards, or financial impact on the buildings.

**Before sending, check:** four headings; both charts visible under Charts; for Route 2 the
first bullet under Dashboard and files is the full live link and the files are
attached as download cards (one for every listed file, `.geojson` included).

## Rules

- Never invent or guess numbers; report missing data as missing, not as safe.
- Rank by the data, one hazard at a time; no made-up overall score. Exposed is not
  the same as damaged.
- Source line: "Riskthinking.AI Climate Digital Twin (CDT)" (licensed), or "CRC Open
  by Riskthinking.AI, CC BY-NC 4.0" (free for non-commercial use).
- SSP5-8.5 is a high-emissions future, not a prediction. A horizon such as 2080 is
  typical conditions around then, not a forecast for that year.
- Never ask for or show API keys; CDT uses the connector's sign-in.
