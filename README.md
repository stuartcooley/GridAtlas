# Grid Atlas

A utility capacity and siting atlas for the United States, built from public data.
It maps every electric utility's service territory, shows its load shape and customer mix,
and, for reviewed utilities, the data center demand it faces and what it would take to firm
a large flat load with solar, wind and batteries.

**Live version:** https://claude.ai/artifact/VrhhjpqRYKwWR7vJq954Mo

![National view: NERC reliability risk and announced 500 MW+ data center sites](docs/national_dc_constraint_map.png)

## What's in it

- **All 2,949 U.S. utilities** with automated pages: territory map (HIFLD/PNNL), customers and
  sales by class (EIA-861, 2024), and 2025 hourly load shape for their balancing area (EIA-930).
- **Reviewed utilities** (gold badge): data center pipeline figures with dates and sources, rules and
  markets, NERC risk, neighbors, and a firming calculator. Southern California Edison has the full
  hand-built page; 20 more states have reviews (see `PROGRESS.md`).
- **National view** (`#national`): NERC 2025 LTRA risk by region, a Grid Atlas pressure score,
  and 73 announced 500 MW+ data center campuses or dedicated plants, flagged where gas or
  coal-to-gas supply is documented.

## Folder layout

| Path | What it is |
|---|---|
| `site/` | The web app. `index.html` plus `data/` (state packs, reviews, national map data). Open with any static web server. |
| `site/data/reviews/ST.json` | One hand-checked review per state; add a file and list it in `index.json` to publish a new one. |
| `atlas_national.py` | Downloads national data and builds `site/data/packs/`. Cleans EIA-930 spike errors (any month above 2x the median month). |
| `tlines.py`, `run_tlines.bat` | Fetches the archived HIFLD Open transmission-line layer, keeps 115 kV and up (voltage and owner only), writes `data/tlines115.json`. Run before `run_packs.bat`. |
| `build8760.py`, `run_8760.bat` | 2025 hour-by-hour statistics from EIA-930 for every balancing area and zone: load and net-load duration curves, top-100 hours, ramps (99.9th percentile), peak-shaving storage table; plus hourly solar/wind shapes in `site/data/shapes/`. |
| `gridatlas.py`, `sources.yaml` | Original SCE pipeline and the list of every public source. |
| `data/` | Processed inputs (Parquet / JSON). `data/raw/` is excluded from git; rebuild it with `run_atlas.bat`. |
| `docs/` | Rendered figures. |
| `PROGRESS.md` | What's done and the queue of state reviews. |

## Rebuild (Windows)

    run_atlas.bat      # first time: installs packages, downloads data, builds packs
    run_packs.bat      # rebuild packs from data already downloaded

To view locally: `py -m http.server` inside `site/`, then open http://localhost:8000.

## Data sources

EIA-861 and EIA-930 (U.S. Energy Information Administration), HIFLD electric retail service
territories (hosted by PNNL), HIFLD Open transmission lines (archived after HIFLD Open closed in Aug 2025, by SeerAI on Source Cooperative, CC BY 4.0), U.S. Census TIGERweb, Natural Earth, WECC path ratings, NERC 2025
Long-Term Reliability Assessment. Data center figures in reviews cite their own sources and dates.
All are public; check each source's terms before redistributing.

## Caveats

Screening tool, not an interconnection study. Solar inputs in reviews are approximate typical-year
values until NREL site data is pulled. Territory boundaries from HIFLD are dated in places.

---
Built by Stuart Cooley (pvGuru) with Claude.
