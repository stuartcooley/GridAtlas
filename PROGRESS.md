# Grid Atlas - progress and plan

## Done (Dec 14, 2026)
- SCE interface published as a Claude artifact "Grid Atlas: Southern California Edison"
  (https://claude.ai/artifact/VrhhjpqRYKwWR7vJq954Mo); copy in sce_atlas.html.
- Map: HIFLD territories (via PNNL), neighbors, schematic interties and substations,
  solar and wind zones, edge labels for neighbors and balancing authorities.
- Firming calculator (solar + wind + battery for a flat data center load); same model in gridatlas.py.
- Intertie ratings from the WECC 2026 Path Rating Catalog (public PDF):
  Path 26 4,000/3,000; Path 46 12,250 both ways; Path 42 750 E-W; Path 41 1,600; Path 61 2,400/900;
  Path 65 3,220/3,100; Path 60 56; Path 44 deleted 2015.
- Summary spreadsheet: "Grid Atlas: SCE Summary" (https://claude.ai/artifact/4RcVVhsREVZZqmT8Y2z7Vd).

## Done (Dec 15, 2026): look session v2
- Artifact renamed "Grid Atlas" (same link). Opens on a US map + search over 2,949 HIFLD utilities; SCE live.
- SCE map: Natural Earth highways (interstates, US routes; state routes at zoom >=1.5x),
  2020 Census cities >=10k (shown by zoom: 100k+, 25k+, 10k+), label collision, hover boxes everywhere.
- Load: EIA-930 SCE subregion 2025 -> seasonal typical-day curves + monthly peaks
  (peak 22,157 MW, Aug 22 2025, hour ending 18; 107,042 GWh; load factor 55%).
- Sector split: EIA-861 2024, SCE bundled + delivery: residential 34.1%, commercial 60.0%, industrial 6.0% of 80.4 TWh.
- Data center panel: ~4.8 GW dated transmission requests (22% of peak), 1.1 GW undated/unconfirmed,
  1.3 GW withdrawn (SCE filing to CEC, 2024 IEPR, via New Project Media Mar 17 2026). Contracted load not disclosed.
- Site files: Grid Atlas/site (index.html + data/). Serve with `py -m http.server` to open locally.
- Preferences chosen: US map + search; dense map detail; seasonal curves + monthly peaks; screen-share audience.

## Previously planned look session (now done)
1. Opening screen: pick a state, then a utility (SCE live, others "coming").
2. Highways and cities that add detail as you zoom (Natural Earth + Census TIGER, stored with the page).
3. Load shape: latest-year typical-day curve, annual and by season (CAISO zone data for SCE).
4. Sector split: residential / commercial / industrial from EIA-861, delivery-only (CCA) customers included.
5. Data center panel: requested vs contracted GW and % of peak, each with source and date.
6. Hover boxes on lines, paths and cities.

## Then: data session
- Path and border flows: last year's average and peak MW and hours near the limit
  (EIA-930 balancing-authority interchange; CAISO intertie schedules).
- Lines inside the territory: voltage, owner, typical capability by voltage class (marked as estimate).
  Line-by-line flows are protected (CEII) and not public.
- City loads: exact for city-owned utilities (EIA-861); estimates for SCE-served cities (NREL SLOPE),
  marked as estimates.

## Later: national rollout (~20-25 sessions)
Generalize page -> national data store on this PC -> automatic interties -> NREL solar/wind per utility
-> review states in batches. Start with data center states: VA, TX, GA, AZ, OH, OR, NV.

## Working notes
- The Claude workspace cannot reach eedgis.pnnl.gov, EIA or CAISO; fetch through the built-in browser
  or run gridatlas.py on this PC.
- Artifact pages cannot load outside map tiles; ship map data as the page's own files.

## Done (Dec 15, 2026, afternoon): national Level A
- atlas_national.py `download` ran on this PC (~1 min): 2,949 territories, EIA-861 2024, EIA-930 2025
  (53 BAs + 83 subregions), 4,162 Census cities, Natural Earth roads/states -> Grid Atlas/data.
- `packs` builds 51 state files (site/data/packs, 15 MB total, ~10 s). Run run_packs.bat to rebuild.
- Every utility now opens an automated page (#st-id), labeled "Automated, not yet reviewed".
  97% of in-state utility entries have a load shape (own RTO zone where EIA-930 has one, e.g. PJM:PEP, NYIS:ZONJ;
  otherwise the whole balancing authority).
- Known gaps: Texas delivery utilities have no EIA-861 sales (retail providers report instead);
  HIFLD boundaries put a few utilities in states they barely touch; HIFLD peak values are 2020.

## Next
- Level B review, data center states first (VA, TX, GA, AZ, OH, OR, NV): interties + ratings, data center requests,
  NREL solar/wind and the firming calculator on automated pages.
- Data session for SCE: path flows (EIA-930 interchange), city load estimates.

## Level B reviews: 5 states per session (started 2026-12-15)

How a review works: one file per state in site/data/reviews/ST.json for the main utility (data center figures with dates and links,
rules and markets, NERC risk, neighbors, approximate solar/wind for the firming calculator, notes). The page shows a gold
"Reviewed" badge and replaces the "Coming in reviewed version" box. reviews/index.json lists what is done.

Also fixed this session: EIA-930 spike errors (8 areas, e.g. AVA 810,948 MW). atlas_national.py now drops any month that
peaks above 2x the median month (real summer peaks top out near 1.9x), so rebuilt packs stay clean.

Done
- Batch 1 (2026-12-15): VA Dominion, TX Oncor, GA Georgia Power, OH AEP Ohio, AZ APS
- Batch 2 (2026-12-15): PA PPL Electric, IN Indiana Michigan Power, LA Entergy Louisiana, WI We Energies, MS Entergy Mississippi
- Batch 3 (2026-12-15): IL ComEd, NC Duke Energy Carolinas, UT Rocky Mountain Power, WV Appalachian Power, NV NV Energy (both utilities)
- Batch 4 (2026-12-15): OR Portland General, WA Puget Sound Energy, IA MidAmerican, MO Ameren Missouri, MI DTE Electric
  (Also fixed: a review can now override a utility's load area, e.g. Utah PacifiCorp shows PACE, not PACW.)

Audit of batches 1-4 (2026-12-19): see docs/REVIEW_AUDIT.md. Seven utilities moved from whole-RTO load shapes to
their MISO/ERCOT zones (IA, MO, WI, MI, LA, MS, TX); Oncor gets customers and deliveries from Oncor's own data;
7 data center rows got sources. Rebuilt packs keep review-chosen zones (atlas_national.py _review_loads).

- Batch 5 (2026-12-19): SC Dominion SC, KY Kentucky Utilities, TN Memphis (MLGW, for TVA), OK PSO, NM PNM
  (SC pipeline is confidential in the 2026 IRP; PSO publishes no single pipeline figure.)

Water and land (2026-12-19): new "Water and land" card on every reviewed page (review keys `water`, `land`; template in
docs/REVIEW_TEMPLATE.md). Oklahoma trial first, then all 25 states / 26 utilities. Estimator uses the firming load:
cooling water at WUE 0.1-0.36 L/kWh (EPRI 2025), campus land 20-110 ac per 100 MW (public projects), farmland values
from USDA NASS Land Values 2026. Paused here before the remaining states, as requested.

- Batch 6 (2026-12-19): AL Alabama Power, MN Xcel NSP (MISO Zone 1), CO Xcel PSCo, AR Entergy Arkansas (MISO 8-10), NE OPPD;
  first batch built on template v2 with water and land. CO NERC area rating left unconfirmed.

- Batch 7 (2026-12-19): CA PG&E, FL FPL, NY Con Edison, NJ PSE&G, MD BGE. CA and FL NERC area ratings left unconfirmed.
- Batch 8 (2026-12-19): WY Cheyenne Light, KS Evergy Kansas Central, ID Idaho Power, MA NSTAR (load ISNE NEMA), MT NorthWestern, ND Montana-Dakota (load MISO Zone 1), SD NSP (load MISO Zone 1), DE Delmarva, DC Pepco, CT CL&P, ME CMP, NH PSNH, RI Narragansett, VT GMP, HI Hawaiian Electric, AK Chugach. AK and HI have no EIA-930 load; land value notes replace USDA figures for AK, HI, DC. Page fix: global [hidden] rule (stale load charts showed for utilities with no load data); empty site tables and rule headings now hide.

Queue (ordered by data center pressure)
- Round 2 complete (2026-12-19, batches 14–16): every utility with 100k+ customers is reviewed (175 of 176; SCE has its own deep page). 300 MW cost-optimal renewable share map at #re300 (tools/re300.js + tools/re300_layout.py; rerun after review changes). Assumptions: solar $140/kWac-yr, wind $200/kW-yr unsubsidized; 4-h battery $21/kWh-yr + $17/kW-yr after 30% ITC; backup price $60–130/MWh, default $90 (Lazard 2026 CCGT).
- Round 2 (2026-12-19, batches 9–13): all 100k+ customer utilities in the original 20 states reviewed (67 more; 118 total). Screening table at #screen (build_screen.py). Remaining 100k+ utilities are in the other 31 states.
- All 50 states + DC now have one reviewed utility. Next: second utilities in big states, intertie ratings, NREL solar data, NERC ratings for CO/CA/FL/WY/New England.

Still open for every review
- Solar values are approximate typical-year figures; pull NREL site data (the NREL API was unreachable from the cloud
  workspace and the built-in browser on 2026-12-15; try from this PC).
- Intertie ratings: none of the 21 reviews has them yet. WECC ones (AZ, NV, OR, UT, WA) can come from the WECC 2026
  Path Rating Catalog; non-WECC utilities need an RTO transmission source.
- Review template: if EIA-861 lacks sales (Texas wires-only), add a "kpi" block (cust, sales, ba, labels, src).
  If the utility sits in MISO or ERCOT, set "load" to its zone (MISO:0001/0004/0006/0027/0035/8910, ERCO:<zone>).

## Transmission lines (2026-12-15)
- Source: HIFLD Open Transmission Lines, archived by SeerAI on Source Cooperative (CC BY 4.0); fetched by tlines.py on this PC.
- Kept 115 kV and up: about 51,000 line pieces, 523 owners; voltage and owner only (no substation names).
- Added to every state pack (atlas_national.py add_tlines) and drawn with a Transmission lines switch.
  At state view only 230 kV and up show; 115-161 kV appear when zoomed in. Highways restyled to grays.
- Federal substation locations are no longer public (DHS, 2023); not included.

## Client deliverables (standing note, 2026-12-15)
Every assessment prepared for a client gets:
1. An explanation page ("How to read this assessment") coaching best-practice interpretation of each chart and statistic
   (load and net load duration curves, top-100 hours, peak-shaving storage curve, ramps, ELCC, reserve margin, NERC risk, capacity prices).
2. A second, deeper analysis: how demand is met hour by hour from a real year's 8760 data (EIA-930 demand, generation by fuel,
   interchange), with the site load added, plus a projection for future years (contracted load ramps, generation additions and
   retirements, auction outcomes) with labeled assumptions and a low/base/high range.

## 8760 module (started 2026-12-15)
Plan: from data/raw EIA930 BALANCE 2025 files, compute per balancing area / zone: load duration curve, net load duration curve,
top-100 net-load hours (month x hour), peak-shaving storage curve with longest shortfall, max 1-h and 3-h net-load ramps,
and normalized hourly solar/wind shapes for an hourly firming mode. Store compact results in packs; raw stays local.
- 8760 module built (2026-12-15): 136 areas, 39 solar/wind shape files. Cleaning: negative, >2x median, and one-hour glitches
  (EIA column typo "Solar witho..." handled). Ramps reported at the 99.9th percentile. Shown on every utility page as
  "A real year, hour by hour (2025)". Next: hourly firming mode using site shapes; explanation page; projections.
