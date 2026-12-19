# Level B review audit — batches 1–4 (2026-12-19)

Scope: the 20 reviewed states (21 utilities) in site/data/reviews. Each review and its state pack were checked for
missing EIA-861 sales or customers, load area present in the pack, 8760 statistics present, load shape at zone level
rather than a whole RTO, data center rows without a date or link, neighbors, policy, interties, and solar/wind values.

## Fixed

| State | Utility | Gap | Fix |
|---|---|---|---|
| IA | MidAmerican | Load shape was all of MISO (120 GW peak) | MISO:0035, Zones 3 and 5 (Iowa, Missouri), peak 16,976 MW |
| MO | Ameren Missouri | same | MISO:0035 |
| WI | We Energies | same | MISO:0027, Zones 2 and 7 (Wisconsin, Michigan), peak 32,115 MW |
| MI | DTE Electric | same | MISO:0027 |
| LA | Entergy Louisiana | same | MISO:8910, Zones 8–10 (Arkansas, Louisiana, Mississippi), peak 32,436 MW |
| MS | Entergy Mississippi | same | MISO:8910 |
| TX | Oncor | Load shape was all of ERCOT; no customers, sales or BA (wires-only, not in EIA-861 sales) | ERCOT North Central zone (peak 27,927 MW, Feb 19 2025, winter); review `kpi` adds 4.1 million premises and 162.2 TWh 2024 deliveries from Oncor |
| AZ | APS | System peak row had no link; 2025 value preliminary | 8,648 MW (Aug 7 2025), 9,164 MW record (Aug 2 2026), APS newsroom |
| IA, LA, NC, TX | — | Rows citing "same" source had no link | Links filled from the source already cited |
| MS | Entergy Mississippi | "Not disclosed" row had no date or source | Dated Sep 2025; CEO declined to give the load (Mississippi Today) |
| WA | Puget Sound Energy | Pipeline "not published" | 2025 requests over 20 MW ≈ 50% of peak (~2.5 GW), PSE Apr 2026 |
| WV | Appalachian Power | Pipeline "not published", no source | 540 MW contracted in VA, WV more than double; 36 prospects ≈ 25 GW (VA), via Cardinal News Jul 2026 |

Zone shapes are gross load only: EIA-930 reports wind and solar for the whole balancing area, so the 8760 panel
drops the net-load view for these seven. That is the right trade for a utility page; the whole-RTO net load is
still available on any utility mapped to the RTO itself.

## Code changes
- atlas_national.py: `_review_loads()` — rebuilt packs now include any load area a review assigns, so these
  fixes survive `run_packs.bat`.
- site/index.html: review `kpi` fallback (customers, sales, BA, labels) for utilities EIA-861 doesn't cover;
  readable names for MISO and ERCOT zones in the 8760 panel.

## Still open (all 21)
- Intertie ratings: none of the reviews has them. WECC states (AZ, NV ×2, OR, UT, WA) can come from the WECC
  2026 Path Rating Catalog already used for SCE; eastern states need RTO sources (PJM, MISO, SERC).
- Solar values are approximate typical-year figures until NREL site data is pulled from this PC.
- Wind set to 0 in VA, GA, NC, LA, MS by design (weak onshore wind); each has a note.
- HIFLD summer peaks are 2020 values.
