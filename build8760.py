"""Grid Atlas 8760 module: hourly 2025 statistics per balancing area and sub-region from EIA-930.
Inputs: data/raw/EIA930_BALANCE_2025_*.csv, EIA930_SUBREGION_2025_*.csv
Outputs: data/h8760_stats.json (compact stats, goes into packs) and data/shapes/<BA>.json (hourly solar/wind shapes).
Cleaning: hours that are negative or above 2x the median hour are treated as missing and filled by interpolation.
"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd

RAW = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/raw")
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("data")
YEAR_IDX = pd.date_range("2025-01-01 01:00", "2026-01-01 00:00", freq="h", tz="UTC")

def clean(s):
    s = s.reindex(YEAR_IDX).astype(float)
    med = s[s > 0].median()
    if not np.isfinite(med) or med <= 0:
        return None
    s[(s < 0) | (s > 2 * med)] = np.nan
    # one-hour glitches: an hour more than 25% away from both neighbours while the neighbours agree
    prev, nxt = s.shift(1), s.shift(-1)
    nb = (prev + nxt) / 2
    glitch = ((s - nb).abs() > 0.25 * nb) & ((prev - nxt).abs() < 0.10 * nb)
    s[glitch] = np.nan
    miss = s.isna().mean()
    if miss > 0.2:
        return None
    return s.interpolate(limit_direction="both"), miss

def stats(load, local_index, solar=None, wind=None):
    L = load.values
    pk = float(L.max()); n = len(L)
    out = {"peak": round(pk), "mean": round(float(L.mean())), "lf": round(float(L.mean() / pk), 3),
           "peak_when": local_index[int(L.argmax())].strftime("%m/%d %H:00")}
    q = np.linspace(0, 100, 101)
    out["ldc"] = [round(float(np.percentile(L, 100 - x))) for x in q]   # descending, 101 points
    def top_map(arr):
        idx = np.argsort(arr)[-100:]
        m = np.zeros((12, 24), dtype=int)
        for i in idx:
            t = local_index[i]; m[t.month - 1, t.hour] += 1
        return m.tolist()
    out["top100"] = top_map(L)
    net = None
    if solar is not None or wind is not None:
        vre = (solar.values if solar is not None else 0) + (wind.values if wind is not None else 0)
        net = L - vre
        out["net_ldc"] = [round(float(np.percentile(net, 100 - x))) for x in q]
        out["net_peak"] = round(float(net.max())); out["net_peak_when"] = local_index[int(net.argmax())].strftime("%m/%d %H:00")
        out["net_top100"] = top_map(net)
        top = np.argsort(L)[-100:]
        out["vre_at_top100_mean"] = round(float(np.mean(vre[top])))
        out["vre_mean"] = round(float(np.mean(vre)))
    base = net if net is not None else L
    d1 = np.diff(base); d3 = base[3:] - base[:-3]
    # ramps: 99.9th percentile (exceeded ~9 h/yr) is robust to residual one-hour data glitches; max kept for reference
    out["ramp1"] = round(float(np.percentile(d1, 99.9))); out["ramp3"] = round(float(np.percentile(d3, 99.9)))
    out["ramp1_max"] = round(float(d1.max())); out["ramp3_max"] = round(float(d3.max()))
    # peak-shaving storage: for a cut of c% of peak, energy above threshold; battery recharges between episodes
    shave = []
    bpk = float(base.max())
    for c in (2, 5, 10, 15, 20):
        thr = bpk * (1 - c / 100)
        ex = np.clip(base - thr, 0, None)
        hrs = int((ex > 0).sum())
        # episode energy and longest run of consecutive hours above threshold
        best_e = run_e = 0.0; best_r = run_r = 0
        for v in ex:
            if v > 0:
                run_e += v; run_r += 1
            else:
                best_e = max(best_e, run_e); best_r = max(best_r, run_r); run_e = 0; run_r = 0
        best_e = max(best_e, run_e); best_r = max(best_r, run_r)
        shave.append([c, round(bpk * c / 100), round(best_e), best_r, hrs])
    out["shave"] = shave   # [cut %, MW cut, MWh largest episode, longest hours, hours/yr above]
    return out

def localize(df):
    t = pd.to_datetime(df["UTC Time at End of Hour"], format="%m/%d/%Y %I:%M:%S %p", utc=True)
    lt = pd.to_datetime(df["Local Time at End of Hour"], format="%m/%d/%Y %I:%M:%S %p")
    return t, lt

bal = pd.concat([pd.read_csv(RAW / f"EIA930_BALANCE_2025_{h}.csv", low_memory=False, thousands=",") for h in ("Jan_Jun", "Jul_Dec")])
bal["t"], bal["lt"] = localize(bal)
dcol = "Demand (MW) (Adjusted)" if "Demand (MW) (Adjusted)" in bal.columns else "Demand (MW)"
def col(name):
    for c in (f"{name} (Adjusted)", name):
        if c in bal.columns: return c
# match by pattern: EIA's own header has a typo ("Solar witho Integrated ...")
ADJ = [c for c in bal.columns if c.endswith("(Adjusted)")]
SOL = [c for c in ADJ if "from Solar" in c] or [c for c in bal.columns if "from Solar" in c and "(" not in c.split("Storage")[-1]]
WND = [c for c in ADJ if "from Wind" in c] or [c for c in bal.columns if "from Wind" in c and "(" not in c.split("Storage")[-1]]
print("solar cols:", SOL); print("wind cols:", WND)
res, shapes_dir = {}, OUT / "shapes"; shapes_dir.mkdir(parents=True, exist_ok=True)
for ba, g in bal.groupby("Balancing Authority"):
    g = g.drop_duplicates("t").set_index("t").sort_index()
    c = clean(pd.to_numeric(g[dcol], errors="coerce"))
    if c is None: continue
    load, miss = c
    lt = (g["lt"].reindex(YEAR_IDX)).ffill().bfill()
    lt_idx = pd.DatetimeIndex(lt)
    sol = pd.to_numeric(g[SOL].sum(axis=1, min_count=1), errors="coerce").reindex(YEAR_IDX).clip(lower=0).fillna(0)
    wnd = pd.to_numeric(g[WND].sum(axis=1, min_count=1), errors="coerce").reindex(YEAR_IDX).clip(lower=0).fillna(0)
    for s in (sol, wnd):   # drop spikes in generation too
        if s.max() > 0:
            m = s[s > 0].quantile(0.999); s[s > 1.5 * m] = m
    vre_all = sol + wnd
    nb = (vre_all.shift(1) + vre_all.shift(-1)) / 2
    bad = ((vre_all - nb).abs() > 0.4 * nb + 0.05 * load) & ((vre_all.shift(1) - vre_all.shift(-1)).abs() < 0.1 * nb + 0.02 * load)
    for s in (sol, wnd):
        s[bad] = np.nan; s.interpolate(limit_direction="both", inplace=True)
    has_s, has_w = sol.sum() > 0.005 * load.sum(), wnd.sum() > 0.005 * load.sum()
    st = stats(load, lt_idx, sol if has_s else None, wnd if has_w else None)
    st["missing_pct"] = round(100 * miss, 1)
    st["solar_share"] = round(float(sol.sum() / load.sum()), 3); st["wind_share"] = round(float(wnd.sum() / load.sum()), 3)
    res[ba] = st
    sh = {}
    if has_s: sh["solar"] = [round(float(v), 3) for v in (sol / sol.max()).values]
    if has_w: sh["wind"] = [round(float(v), 3) for v in (wnd / wnd.max()).values]
    if sh:
        sh.update({"ba": ba, "year": 2025, "note": "Hourly output divided by the year's highest hour (EIA-930). Local hour index: UTC end-of-hour from 2025-01-01 01:00."})
        (shapes_dir / f"{ba}.json").write_text(json.dumps(sh, separators=(",", ":")))
sub = pd.concat([pd.read_csv(RAW / f"EIA930_SUBREGION_2025_{h}.csv", low_memory=False, thousands=",") for h in ("Jan_Jun", "Jul_Dec")])
sub["t"], sub["lt"] = localize(sub)
for (ba, z), g in sub.groupby(["Balancing Authority", "Sub-Region"]):
    g = g.drop_duplicates("t").set_index("t").sort_index()
    c = clean(pd.to_numeric(g["Demand (MW)"], errors="coerce"))
    if c is None: continue
    load, miss = c
    lt_idx = pd.DatetimeIndex(g["lt"].reindex(YEAR_IDX).ffill().bfill())
    st = stats(load, lt_idx); st["missing_pct"] = round(100 * miss, 1)
    res[f"{ba}:{z}"] = st
(OUT / "h8760_stats.json").write_text(json.dumps({"year": 2025, "source": "EIA-930 hourly (BALANCE and SUBREGION files), cleaned", "areas": res}, separators=(",", ":")))
print(len(res), "areas;", len(list(shapes_dir.glob("*.json"))), "shape files")
