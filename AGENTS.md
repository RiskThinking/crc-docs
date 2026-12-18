# Agent guide

crc-docs answers everyday climate-risk questions three ways: free public data,
CRC Open and CDT (Riskthinking.AI's Climate Digital Twin). Each question has a
skill, a notebook and a pipeline. Claude Code loads this file through
`@AGENTS.md` in [CLAUDE.md](CLAUDE.md); other agentic tools read it directly.
A short index for language models is in [llms.txt](llms.txt).

**Answering a question with this repository (AI assistants):** open the matching
skill below first and follow every step, every time. Run its pipeline again even when
results from an earlier run exist (a rerun takes seconds), then send the pipeline's
`reply_final.md` as the answer, all four sections included. Never answer from memory,
saved files or your own recalculation.

## Skills

One `SKILL.md` per question under [`.agents/skills/`](.agents/skills):

| Question | Skill |
|---|---|
| How hot will the hottest day get? | [how-hot-will-it-get](.agents/skills/how-hot-will-it-get/SKILL.md) |
| How hard will it rain? | [how-hard-will-it-rain](.agents/skills/how-hard-will-it-rain/SKILL.md) |
| Which of my sites are most at risk? | [which-sites-are-most-at-risk](.agents/skills/which-sites-are-most-at-risk/SKILL.md) |
| Will my farm get drier? | [will-my-farm-get-drier](.agents/skills/will-my-farm-get-drier/SKILL.md) |
| How exposed is this company? | [how-exposed-is-this-company](.agents/skills/how-exposed-is-this-company/SKILL.md) |

Each skill picks its data route in this order unless the person names one:
CDT through the CDT Express MCP server ([`.mcp.json`](.mcp.json),
`https://mcp.riskthinking.ai/mcp`), then CRC Open through the matching pipeline,
then the Colab notebook. Hosts without repository access can fetch a skill from
`https://raw.githubusercontent.com/RiskThinking/crc-docs/main/.agents/skills/<name>/SKILL.md`.
CI also packages every skill as an uploadable zip (`tools/package_skills.py`).

**Always open the matching `SKILL.md` before answering, even when the request
only names this repository and a route ("use CRC Open").** The company and
sites skills, like the other three, end with a **Dashboard and files** block:
the full live link, the dashboard HTML file and the data files. Every
pipeline writes them into `reply_final.md` (the whole answer) with a
ready-made list; send that file, never write from memory.
CDT-only results (no pipeline run) have no dashboard and no live link.

## Layout

- `notebooks/<question>.ipynb`: the explained answer, A → B → C, with saved
  chart previews. `notebooks/climate_risk_curves_primer.ipynb` teaches the
  concepts.
- `notebooks/sources/`: tours of individual public data sources.
- `pipelines/<question>.py`: the headless answer; writes `summary.json`
  (the company and sites pipelines also write `locations.geojson` / `sites.geojson` for the crc-viz map). Every question pipeline ends by printing the live dashboard link.
  Other files in `pipelines/` back the source notebooks.
- `tools/build_reply.py`: writes `reply.md` (interpretation, table, chart, dashboard and
  files) and `chart.png` from the dashboard spec; a skill sends `reply_final.md` (`reply.md` with the live link filled in) unchanged.
- `tools/dashboard_specs.py`, `tools/build_dashboard_page.py`, `tools/deliver_dashboard.py`:
  a skill's dashboard as a JSON spec, the page builder (also the live link and the
  hosted viewers in `docs/dashboard/`), and the delivery step each pipeline calls.
  Rebuild the viewers after `npm run build`:
  `uv run python tools/build_viewers.py`. `tools/link_templates.json` (from
  `tools/build_link_templates.py`) holds the reference specs that keep the charts-only
  live links short; rebuild both after changing a dashboard's wording.
- `tools/map_layers.py`: the map's layer settings (field, unit and colours per hazard) and the packed
  location format a live link carries. The crc-viz bundle in `assets/crc-viz` is built from the npm
  package in `tools/crc-viz-bundle`.
- `tests/`: offline checks, plus live runs behind `CRC_DOCS_LIVE=1`. Pull requests
  run only the offline checks; `.github/workflows/live.yml` runs the live pipelines
  nightly and the notebooks weekly, and can be started by hand on any branch.

## Checks

```sh
uv sync --locked --extra velo
uv run pytest -q
uv run ruff check pipelines tests tools && uv run ruff format --check pipelines tests tools
CRC_DOCS_LIVE=1 uv run pytest -q tests/test_live.py   # downloads data
```

Set `CRC_DOCS_CACHE` to share one source cache across pipeline runs.

```sh
gh workflow run live.yml --ref <branch> -f notebooks=true   # live run on CI
```

## Rules

- Notebooks keep sequential execution counts and a PNG preview for every chart.
  Set `CRC_DOCS_CI=1` for small runs and `CRC_NOTEBOOK_STATIC_PREVIEW=1` to save
  previews. `metadata.crc_docs` controls CI (`ci`, `timeout_seconds`,
  `cdt_outputs`).
- Saved CDT outputs stay small and aggregated. Never commit API keys; CDT code
  reads `RISKTHINKING_API_KEY`.
- CDT REST takes the singular `risk_factor` parameter; MCP tools take arrays.
- CRC Open has no historical baseline and covers SSP5-8.5; say so wherever its
  results appear.
- Write outputs atomically (temporary file, then `os.replace`).
- Docs, code and commit messages are in English.
