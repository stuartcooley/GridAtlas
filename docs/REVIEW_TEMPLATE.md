# Grid Atlas state review template (Level B), v2 with water and land — 2026-12-19

One file per state: `site/data/reviews/ST.json`, keyed by utility id from the state pack. Add the state to
`reviews/index.json` (states, utilities, batches). Every figure carries a date and a link; if a figure is not
public, say so with a dated source rather than leaving it blank.

## Fields

| Field | What goes in it | Source to use |
|---|---|---|
| `headline` | One or two sentences: the siting story for this utility | Your synthesis |
| `nerc` | `[assessment area, risk]` from the 2025 LTRA (High / Elevated / Normal, with first year if given) | NERC 2025 LTRA |
| `load` | Only if the pack's automated load area is wrong or too coarse. MISO: `MISO:0001/0004/0006/0027/0035/8910`; ERCOT: `ERCO:<zone>`; RTO zones like `PJM:DOM` | EIA-930 subregions |
| `kpi` | Only if EIA-861 lacks customers or sales (Texas wires-only): `cust, cust_label, sales{res_mwh,com_mwh,ind_mwh,tot_mwh}, sales_label, ba, src` | Utility reports |
| `dc` | Rows `[measure, value, as of, source name, url]`: pipeline, contracted/ESA load, named campuses, new supply | Earnings calls, IRPs, PSC filings, trade press |
| `policy` | Large-load tariffs, state laws, capacity prices | PSC/PUC orders, statutes |
| `neighbors` | `[utility, region, why it matters]` | Pack + judgment |
| `ghi`, `ghi_label`, `lat`, `ghi_note` | 12 monthly GHI values (kWh/m²/day) for the main load center | Approximate until NREL pull |
| `wind_cf`, `wind_note` | Approximate capacity factor; 0 where onshore wind is weak | Approximate |
| `notes` | Load-shape caveats, data fixes, anything a reader must know | — |
| `water` | See below | — |
| `land` | See below | — |

### `water`
```json
"water": {
  "stress": ["one-line stress level", "link text", "url"],
  "supply": "main rivers, reservoirs or aquifers near the utility's load centers",
  "rights": "state doctrine (riparian / prior appropriation / hybrid) and permitting agency",
  "notes": ["known data center cooling practice, big users, drought history"],
  "rules": [["state or local data center water rule, with date", "url"]]
}
```
- Stress: name the WRI Aqueduct category only where a source gives it (WRI ranks New Mexico extremely high;
  Arizona, Colorado, California, Nebraska and the other Colorado River states high). Otherwise say the state is
  not among WRI's high-stress states and link Aqueduct for the site watershed.
- Rules: any data center water law, cooling restrictions, reporting, and whether buying from a city avoids permits.

### `land`
```json
"land": {
  "value": ["State 2026", cropland_$per_acre, pasture_$per_acre],
  "sites": [["site name (utility)", "size", "power, water, rail notes", "source", "url"]],
  "rules": [["state siting law, local moratoria, zoning", "url"]],
  "flood": "where flood checks matter (optional)"
}
```
- Value: USDA NASS Land Values 2026 Summary (July 2026), state table. Farmland is a floor; industrial sites cost more.
- Sites: two to four certified megasites, industrial parks or announced campuses inside or next to the utility,
  with acreage. Say which utility serves each.
- The page always adds a FEMA flood map link.

## What the page computes (Water and land card)
Uses the load in the firming calculator:
- Cooling water = load × 24 h × WUE, at 0.1 L/kWh (closed-loop or dry) to 0.36 L/kWh (2023 U.S. average, EPRI 2025).
  Evaporative sites run several times higher in summer and can pass 1 million gallons a day.
- Acre-feet per year at the U.S. average (Mgal/d × 1,120).
- Campus land: 20–110 acres per 100 MW, the range of public projects (Stargate Saline 250 ac / 1.4 GW;
  Project Jupiter 1,400 ac / 2.5 GW; Meta Hyperion 2,250 ac / first 2 GW). Buffers and on-site power push it higher.
- Solar and wind land: the firming mix (6 ac per MW solar, 1 ac per MW wind footprint, plus batteries).

## Checks before a review is done
1. Every `dc`, `rules` and `sites` row has a date and a working link, or says "not disclosed" with a dated source.
2. Load area is the utility's own zone where EIA-930 has one; run `python3 audit.py` from site/data.
3. Page renders with no console errors (`#st-id`), Water and land card shows, numbers look sane at 300 MW.
4. Client deliverables add the explanation page and the 8760 deep dive (see PROGRESS.md, Client deliverables).
