# Climate Risk Commons

[![Join the community on Discord](https://img.shields.io/badge/Discord-Join%20the%20community-5865F2?logo=discord&logoColor=white)](https://discord.gg/quuhzr3wS4)

> **Answering a question with this repository (AI assistants):** open the matching
> skill below first and follow every step, every time. Run its pipeline again even when
> results from an earlier run exist (a rerun takes seconds), then send the pipeline's
> `reply_final.md` as the answer, all four sections included. Never answer from memory,
> saved files or your own recalculation.

Answers to everyday climate-risk questions, three ways each: with free public
data, with **CRC Open** (free, ready-made climate curves for 63 hazards
worldwide), and with Riskthinking.AI's **Climate Digital Twin (CDT)**. Every
answer comes as an AI skill you can ask in one sentence, a notebook that
explains it, and a pipeline that runs it. The open toolkit
[crc-sdk](https://github.com/RiskThinking/crc-sdk) puts free public data into
the same curve format as CRC Open, so your own data, CRC Open and CDT can be
compared like for like.

> These notebooks, pipelines and skills use crc-sdk 1.2 and crc-framework 1.2.
> Still on crc-sdk 0.x? Use the
> [0.x edition (`v0.1.0`)](https://github.com/RiskThinking/crc-docs/tree/v0.1.0),
> or move to 1.0 with the
> [crc-sdk migration guide](https://github.com/RiskThinking/crc-sdk/blob/main/docs/migration-v1.md).

## Pick a question

| Question | Ask an AI | Explore | Run at scale |
|---|---|---|---|
| **How hot will the hottest day get?** | `How hot will the hottest day get in my city in the future?` · [skill](.agents/skills/how-hot-will-it-get/SKILL.md) | [Preview](notebooks/how_hot_will_it_get.ipynb) · [Open in Colab](https://colab.research.google.com/github/RiskThinking/crc-docs/blob/main/notebooks/how_hot_will_it_get.ipynb) | [Pipeline](pipelines/how_hot_will_it_get.py) |
| **How hard will it rain?** | `How much rain can fall in one day where I live, and is it getting worse?` · [skill](.agents/skills/how-hard-will-it-rain/SKILL.md) | [Preview](notebooks/how_hard_will_it_rain.ipynb) · [Open in Colab](https://colab.research.google.com/github/RiskThinking/crc-docs/blob/main/notebooks/how_hard_will_it_rain.ipynb) | [Pipeline](pipelines/how_hard_will_it_rain.py) |
| **Which of my sites are most at risk?** | `Which of my stores is most at risk from climate change?` · [skill](.agents/skills/which-sites-are-most-at-risk/SKILL.md) | [Preview](notebooks/which_sites_are_most_at_risk.ipynb) · [Open in Colab](https://colab.research.google.com/github/RiskThinking/crc-docs/blob/main/notebooks/which_sites_are_most_at_risk.ipynb) | [Pipeline](pipelines/which_sites_are_most_at_risk.py) |
| **Will my farm get drier?** | `Will my farm get less rain and longer dry spells in the future?` · [skill](.agents/skills/will-my-farm-get-drier/SKILL.md) | [Preview](notebooks/will_my_farm_get_drier.ipynb) · [Open in Colab](https://colab.research.google.com/github/RiskThinking/crc-docs/blob/main/notebooks/will_my_farm_get_drier.ipynb) | [Pipeline](pipelines/will_my_farm_get_drier.py) |
| **How exposed is this company?** | `How exposed is Walmart to climate change?` · [skill](.agents/skills/how-exposed-is-this-company/SKILL.md) | [Preview](notebooks/how_exposed_is_this_company.ipynb) · [Open in Colab](https://colab.research.google.com/github/RiskThinking/crc-docs/blob/main/notebooks/how_exposed_is_this_company.ipynb) | [Pipeline](pipelines/how_exposed_is_this_company.py) |

New to return periods and risk curves? Start with the five-minute primer:
[Preview](notebooks/climate_risk_curves_primer.ipynb) ·
[Open in Colab](https://colab.research.google.com/github/RiskThinking/crc-docs/blob/main/notebooks/climate_risk_curves_primer.ipynb).

## Three ways in

- **Ask an AI assistant.** Paste this into Claude, ChatGPT or a coding agent,
  with your own question at the end:

  ```text
  Using the matching skill from https://github.com/RiskThinking/crc-docs
  answer: How exposed is Walmart to climate change?
  ```

  The skill uses CDT when the
  [CDT Express connector](https://github.com/RiskThinking/cdt-express-mcp) is
  available, otherwise CRC Open through Python, otherwise it points you to the
  notebook. Say "use CRC Open" or "use CDT" to steer explicitly. To keep a skill
  installed, add its folder from [`.agents/skills`](.agents/skills/) to your
  assistant.
- **Open a notebook.** If opened in Colab, choose **Runtime → Run all**. No
  account is needed for the free parts. Saved charts are visible on GitHub.
- **Run a pipeline.** Clone this repo, `uv sync --locked`, then `uv run python pipelines/<name>.py --help`.
  Each writes a `summary.json` with a plain-language answer and full provenance.

## Dashboards

When an assistant answers with CRC Open, every question skill ends with a dashboard
you can open and share: a headline and bullets, a table that follows the switches
(return period, hazard, view), and interactive charts. The company and sites
dashboards add a map. You get it two ways:

- **A live link.** The dashboard is packed into the link's `#` part, so nothing is
  uploaded. To keep links short enough to paste, a link thins long distributions and
  shows the 100 most exposed locations on its map (the page says so); the HTML file
  below has every location. The link opens the hosted viewer in
  [docs/dashboard](docs/dashboard/) on GitHub Pages
  (`riskthinking.github.io/crc-docs/dashboard/`). The skill asks before it makes a
  short link, which sends the dashboard's data to CRC's link service; without one, the full link is pasted with a note that a long link may be cut when
  copied (the dashboard file opens the same dashboard).
- **One HTML file.** The same dashboard as a single self-contained file that
  opens in Chrome, Safari or Firefox (the map also needs internet for the basemap).

The pipelines build both as their last step and print them. CDT-only answers have
no dashboard, because they do not run a pipeline. How it is built and how to rebuild the hosted
viewers: [docs/dashboard/README.md](docs/dashboard/README.md).

## What each data route gives you

| | Free public data | CRC Open | CDT |
|---|---|---|---|
| Past | ✅ | ➖ | ✅ modelled baseline |
| Future, 2025–2100 | Some: raw climate-model runs ([CMIP6, NEX-GDDP-CMIP6](notebooks/sources/)), NOAA sea-level scenarios | ✅ ready-made | ✅ |
| Emissions pathways | Some, one model at a time | SSP5-8.5 ([others on request](mailto:opensource@riskthinking.ai)) | All, plus warming levels |
| Hazards | Some per source, in the same format through crc-sdk | 63, same format | 63, same format |
| Financial impact | ❌ | CRC generic impact functions or bring your own | Built-in & industry-validated |
| Companies and assets | ❌ | ❌ | ✅ |
| Cost | Free | Free for non-commercial use (CC BY-NC 4.0) | [Trial](https://velo.riskthinking.ai/cdt-express), then licence |

## Appendix: data-source notebooks

Hands-on tours of individual public sources through crc-sdk (ERA5, NOAA
stations, JRC flood and drought, CMIP6, ECCC, USGS, HYDAT, CHIRPS, IBTrACS, NOAA
sea level and water levels, USDA and Fields of The World cropland, and flood
risk by province) are in [notebooks/sources](notebooks/sources/). Even with
free data alone, crc-sdk does the heavy lifting:

- **One format for every source.** Station readings, reanalysis grids, flood
  maps and your own rasters or tables become the same fitted curve per hexagon
  as CRC Open, with units and meaning attached. The same ranking, damage and
  portfolio code then runs on any of them.
- **Traceable.** Every dataset records its source, licence, attribution,
  retrieval time and checksum, ready for an audit or a disclosure report.
- **Light.** It downloads only the area you ask for, checks and caches it, and
  shows its plan before downloading anything.

In practice that lets you check CRC Open or CDT against local measurements,
fill a region or hazard with data you trust, and switch sources without
rewriting the analysis.

## Packages

| Package | Covers |
|---|---|
| [crc-sdk](https://github.com/RiskThinking/crc-sdk) | Data sources, canonical hazard curves, portfolio evaluation, impacts, fitting |
| [crc-framework](https://github.com/RiskThinking/crc-framework-rs) | Distributions, fitting, impact functions, risk metrics |
| [cdt-express-mcp](https://github.com/RiskThinking/cdt-express-mcp) | Connect CDT to Claude, ChatGPT and other AI assistants |

Machine-readable index for AI agents: [llms.txt](llms.txt) · [AGENTS.md](AGENTS.md).

## Community

Questions and ideas are welcome on [Discord](https://discord.gg/quuhzr3wS4).
Report problems as GitHub issues in
[crc-docs](https://github.com/RiskThinking/crc-docs/issues),
[crc-sdk](https://github.com/RiskThinking/crc-sdk/issues) or
[crc-framework](https://github.com/RiskThinking/crc-framework-rs/issues).

- More CRC Open data, such as other emissions futures, and contributions:
  [opensource@riskthinking.ai](mailto:opensource@riskthinking.ai)
- Research access: [academic@riskthinking.ai](mailto:academic@riskthinking.ai)
- Every pathway, a historical baseline, impacts and company data:
  [CDT Express trial](https://velo.riskthinking.ai/cdt-express)
