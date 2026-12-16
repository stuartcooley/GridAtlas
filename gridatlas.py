"""Grid Atlas - local data store and map-pack builder.

Pulls public utility, transmission and resource data into a local DuckDB /
GeoParquet store for fast access, and exports small "map packs" (simplified
GeoJSON + stats) that the HTML interface embeds.

Usage
-----
    pip install requests pandas geopandas shapely pyarrow duckdb pyyaml
    python gridatlas.py territories --bbox -121.3 32.5 -113.8 37.6
    python gridatlas.py eia861 --year 2024
    python gridatlas.py nsrdb --lat 34.9 --lon -117.0          # needs NREL_API_KEY
    python gridatlas.py pack --utility "SOUTHERN CALIFORNIA EDISON CO"
    python gridatlas.py firm --load 300 --solar 900 --wind 200

Data lands in ./data (GeoParquet + atlas.duckdb). Nothing here needs a paid
service; NREL and EIA keys are free.
"""
from __future__ import annotations

import argparse
import io
import json
import math
import os
import zipfile
from pathlib import Path

import requests

DATA = Path(__file__).with_name("data")
DATA.mkdir(exist_ok=True)

TERRITORIES = ("https://eedgis.pnnl.gov/arcgis/rest/services/Hosted/"
               "Electric_Service_Territories/FeatureServer/0/query")
FIELDS = ("id,name,state,type,cntrl_area,plan_area,holding_co,customers,"
          "summr_peak,wintr_peak,summer_cap,net_gen,purchased,retail_mwh,year")


# --------------------------------------------------------------------------- #
# Service territories (ArcGIS REST, paged)
# --------------------------------------------------------------------------- #
def fetch_territories(bbox: list[float], offset_deg: float = 0.0) -> Path:
    """Download every territory touching bbox (lon/lat) to GeoParquet."""
    import geopandas as gpd

    feats, start = [], 0
    while True:
        params = {
            "where": "1=1",
            "geometry": ",".join(map(str, bbox)),
            "geometryType": "esriGeometryEnvelope",
            "inSR": 4326, "outSR": 4326,
            "spatialRel": "esriSpatialRelIntersects",
            "outFields": FIELDS,
            "returnGeometry": "true",
            "resultOffset": start, "resultRecordCount": 200,
            "f": "geojson",
        }
        if offset_deg:
            params["maxAllowableOffset"] = offset_deg
        r = requests.get(TERRITORIES, params=params, timeout=120)
        r.raise_for_status()
        batch = r.json().get("features", [])
        feats += batch
        if len(batch) < 200:
            break
        start += 200
    gdf = gpd.GeoDataFrame.from_features(feats, crs=4326)
    gdf = gdf.replace(-999999, None)
    out = DATA / "territories.parquet"
    gdf.to_parquet(out)
    _register("territories", out)
    print(f"{len(gdf)} territories -> {out}")
    return out


# --------------------------------------------------------------------------- #
# EIA-861 (customers, sales, revenue by utility)
# --------------------------------------------------------------------------- #
def fetch_eia861(year: int) -> Path:
    import pandas as pd

    url = f"https://www.eia.gov/electricity/data/eia861/zip/f861{year}.zip"
    z = zipfile.ZipFile(io.BytesIO(requests.get(url, timeout=300).content))
    name = next(n for n in z.namelist() if n.lower().startswith("sales_ult_cust_")
                and n.lower().endswith(".xlsx") and "_cs" not in n.lower())
    df = pd.read_excel(z.open(name), header=[0, 1, 2])
    df.columns = ["_".join(str(c) for c in col if "Unnamed" not in str(c)).strip("_")
                  for col in df.columns]
    out = DATA / f"eia861_sales_{year}.parquet"
    df.to_parquet(out)
    _register(f"eia861_{year}", out)
    print(f"EIA-861 {year}: {len(df)} rows -> {out}")
    return out


# --------------------------------------------------------------------------- #
# NREL NSRDB point time series (GHI/DNI hourly) - free API key
# --------------------------------------------------------------------------- #
def fetch_nsrdb(lat: float, lon: float, year: str = "tmy") -> Path:
    import pandas as pd

    key = os.environ["NREL_API_KEY"]
    email = os.environ.get("NREL_EMAIL", "you@example.com")
    url = "https://developer.nrel.gov/api/nsrdb/v2/solar/psm3-2-2-tmy-download.csv"
    params = {"api_key": key, "email": email, "wkt": f"POINT({lon} {lat})",
              "names": year, "attributes": "ghi,dni,dhi,air_temperature,wind_speed",
              "interval": 60, "utc": "false"}
    r = requests.get(url, params=params, timeout=300)
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text), skiprows=2)
    out = DATA / f"nsrdb_{lat:.2f}_{lon:.2f}_{year}.parquet"
    df.to_parquet(out)
    _register(out.stem, out)
    print(f"NSRDB {lat},{lon}: annual GHI {df['GHI'].sum()/365/1000:.2f} kWh/m2/day -> {out}")
    return out


# --------------------------------------------------------------------------- #
# Map pack: one utility + neighbours, simplified, as JSON for the HTML UI
# --------------------------------------------------------------------------- #
def build_pack(utility: str, buffer_deg: float = 1.5, tol: float = 0.005) -> Path:
    import geopandas as gpd

    gdf = gpd.read_parquet(DATA / "territories.parquet")
    me = gdf[gdf["name"].str.upper() == utility.upper()]
    if me.empty:
        raise SystemExit(f"{utility!r} not found; try: {sorted(gdf['name'])[:20]} ...")
    area = me.geometry.union_all().buffer(buffer_deg)
    near = gdf[gdf.intersects(area)].copy()
    near["geometry"] = near.geometry.intersection(area.envelope).simplify(tol)
    pack = {"utility": utility, "features": json.loads(near.to_json())}
    out = DATA / f"pack_{_slug(utility)}.json"
    out.write_text(json.dumps(pack, separators=(",", ":")))
    print(f"{len(near)} features -> {out} ({out.stat().st_size/1e3:.0f} KB)")
    return out


# --------------------------------------------------------------------------- #
# Firming model (same maths as the HTML calculator)
# --------------------------------------------------------------------------- #
GHI_MONTHLY = [2.83, 3.92, 5.39, 6.48, 7.50, 8.33, 7.76, 7.52, 6.32, 4.97, 3.78, 3.11]  # Barstow, NREL
DAYLEN = [10.0, 10.8, 11.9, 13.1, 14.0, 14.5, 14.3, 13.5, 12.4, 11.3, 10.3, 9.8]
WIND_SEASON = [0.80, 0.90, 1.10, 1.25, 1.30, 1.30, 1.25, 1.10, 0.90, 0.80, 0.70, 0.70]


def day_profile(month: int, solar_mw: float, wind_mw: float, wind_cf: float = 0.235,
                gain: float = 1.25, pr: float = 0.84, ilr: float = 1.3) -> list[float]:
    """Average-day hourly generation (MW) for month 1-12."""
    m = month - 1
    e_pv = GHI_MONTHLY[m] * gain * pr * ilr * solar_mw          # MWh/day per MWac
    dl = DAYLEN[m]
    shape = [max(0.0, math.sin(math.pi * (h + 0.5 - (12 - dl / 2)) / dl)) for h in range(24)]
    k = e_pv / sum(shape)
    pv = [min(solar_mw, k * s) for s in shape]                   # clip at inverter
    w = [wind_mw * wind_cf * WIND_SEASON[m] * (1 + 0.35 * math.cos(2 * math.pi * (h - 20) / 24))
         for h in range(24)]
    return [a + b for a, b in zip(pv, w)]


def _simulate(load, g, p_mw, e_mwh, rte):
    """Two-day cyclic battery run on an hourly profile; returns share of load served."""
    soc, served = e_mwh / 2, 0.0
    for _ in range(2):
        served = 0.0
        for x in g:
            if x >= load:
                soc += min(x - load, p_mw, (e_mwh - soc) / rte) * rte
                served += load
            else:
                d = min(load - x, p_mw, soc)
                soc -= d
                served += x + d
    return served / (24 * load)


def firm(load_mw: float, solar_mw: float, wind_mw: float, rte: float = 0.87, design: int = 0) -> dict:
    """Size a battery to carry the design day (0 = annual-average day, 1-12 = month)."""
    months = [day_profile(m, solar_mw, wind_mw) for m in range(1, 13)]
    g = [sum(p[h] for p in months) / 12 for h in range(24)] if design == 0 else months[design - 1]
    deficit = sum(max(load_mw - x, 0) for x in g)
    surplus = sum(max(x - load_mw, 0) for x in g) * rte
    e = min(deficit, surplus)
    p = max(max(load_mw - x, 0) for x in g)
    cap = lambda q: sum(min(max(x - load_mw, 0), q) for x in g)
    if cap(p) < e / rte:                      # charging must also fit in the sunny hours
        lo, hi = p, max(g)
        for _ in range(40):
            mid = (lo + hi) / 2
            lo, hi = (lo, mid) if cap(mid) >= e / rte else (mid, hi)
        p = hi
    served = [_simulate(load_mw, mp, p, e, rte) for mp in months]
    return {
        "bess_mw": round(p), "bess_mwh": round(e), "duration_h": round(e / p, 1) if p else 0,
        "bess_fraction_of_new_capacity": round(p / max(solar_mw + wind_mw, 1), 3),
        "design_day_shortfall_mwh": round(max(0, deficit - surplus)),
        "annual_share_served": round(sum(served) / 12, 3),
        "monthly_share_served": [round(x, 3) for x in served],
    }


# --------------------------------------------------------------------------- #
def _register(table: str, path: Path) -> None:
    """Expose a Parquet file as a view in data/atlas.duckdb for fast SQL."""
    import duckdb
    con = duckdb.connect(str(DATA / "atlas.duckdb"))
    con.execute(f"CREATE OR REPLACE VIEW {table} AS SELECT * FROM read_parquet('{path.as_posix()}')")
    con.close()


def _slug(s: str) -> str:
    return "".join(c.lower() if c.isalnum() else "_" for c in s).strip("_")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("territories"); t.add_argument("--bbox", nargs=4, type=float, required=True)
    t.add_argument("--simplify", type=float, default=0.0)
    e = sub.add_parser("eia861"); e.add_argument("--year", type=int, default=2024)
    n = sub.add_parser("nsrdb"); n.add_argument("--lat", type=float); n.add_argument("--lon", type=float)
    p = sub.add_parser("pack"); p.add_argument("--utility", required=True)
    f = sub.add_parser("firm")
    f.add_argument("--load", type=float, required=True)
    f.add_argument("--solar", type=float, default=0); f.add_argument("--wind", type=float, default=0)
    f.add_argument("--design", type=int, default=0, help="0 = annual-average day, 1-12 = month")
    a = ap.parse_args()
    if a.cmd == "territories":
        fetch_territories(a.bbox, a.simplify)
    elif a.cmd == "eia861":
        fetch_eia861(a.year)
    elif a.cmd == "nsrdb":
        fetch_nsrdb(a.lat, a.lon)
    elif a.cmd == "pack":
        build_pack(a.utility)
    elif a.cmd == "firm":
        print(json.dumps(firm(a.load, a.solar, a.wind, design=a.design), indent=2))


if __name__ == "__main__":
    main()
