"""Grid Atlas - national data store and state packs.

Run from the Grid Atlas folder (double-click run_atlas.bat, or):
    py atlas_national.py download     # ~20-40 min, resumable: skips files already downloaded
    py atlas_national.py packs        # builds site/data/packs/XX.json, one per state

Everything lands in ./data (raw downloads + Parquet) and ./site/data/packs (what the page loads).
Sources are all public: HIFLD territories (PNNL host), EIA-861 2024, EIA-930 2025,
Census 2020 places (TIGERweb), Natural Earth roads (GitHub).
"""
from __future__ import annotations

import io
import json
import math
import sys
import time
import zipfile
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw"
PQ = ROOT / "data"
PACKS = ROOT / "site" / "data" / "packs"
for p in (RAW, PACKS):
    p.mkdir(parents=True, exist_ok=True)

UA = {"User-Agent": "GridAtlas/1.0 (public-data research)"}
TERR = ("https://eedgis.pnnl.gov/arcgis/rest/services/Hosted/"
        "Electric_Service_Territories/FeatureServer/0/query")
TIGER = "https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/tigerWMS_Census2020/MapServer/"
NE = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/"
EIA930 = "https://www.eia.gov/electricity/gridmonitor/sixMonthFiles/EIA930_{kind}_2025_{half}.csv"


def log(msg: str) -> None:
    line = f'{time.strftime("%H:%M:%S")} {msg}'
    print(line, flush=True)
    with open(ROOT / "data" / "atlas_log.txt", "a", encoding="utf-8") as f:
        f.write(line + "\n")


def get(url, params=None, method="GET", data=None, tries=4, timeout=180):
    for i in range(tries):
        try:
            r = requests.request(method, url, params=params, data=data, headers=UA, timeout=timeout)
            r.raise_for_status()
            return r
        except Exception as e:  # noqa: BLE001
            if i == tries - 1:
                raise
            log(f"  retry {i + 1} after error: {e}")
            time.sleep(5 * (i + 1))


def fetch_file(url: str, dest: Path) -> Path:
    if dest.exists() and dest.stat().st_size > 0:
        log(f"have {dest.name}")
        return dest
    log(f"downloading {dest.name} ...")
    with requests.get(url, headers=UA, stream=True, timeout=600) as r:
        r.raise_for_status()
        tmp = dest.with_suffix(dest.suffix + ".part")
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
        tmp.replace(dest)
    log(f"  {dest.name}: {dest.stat().st_size / 1e6:.1f} MB")
    return dest


# --------------------------------------------------------------------------- #
# Downloads
# --------------------------------------------------------------------------- #
def dl_territories() -> None:
    out = PQ / "territories.parquet"
    if out.exists():
        log("have territories.parquet")
        return
    import geopandas as gpd
    feats, off = [], 0
    log("territories: paging PNNL/HIFLD (about 30 pages) ...")
    while True:
        r = get(TERR, params={
            "where": "1=1", "outFields": "id,name,state,type,cntrl_area,customers,summr_peak,retail_mwh,year",
            "returnGeometry": "true", "outSR": 4326, "maxAllowableOffset": 0.003, "geometryPrecision": 4,
            "resultOffset": off, "resultRecordCount": 100, "f": "geojson"})
        batch = r.json().get("features", [])
        feats += batch
        log(f"  {len(feats)} territories")
        if len(batch) < 100:
            break
        off += 100
    gdf = gpd.GeoDataFrame.from_features(feats, crs=4326)
    gdf["geometry"] = gdf.geometry.buffer(0)
    gdf = gdf.replace(-999999, None)
    gdf.to_parquet(out)
    log(f"territories: {len(gdf)} saved")


def dl_eia861() -> None:
    out = PQ / "eia861_2024.parquet"
    if out.exists():
        log("have eia861_2024.parquet")
        return
    import pandas as pd
    z = zipfile.ZipFile(fetch_file("https://www.eia.gov/electricity/data/eia861/zip/f8612024.zip",
                                   RAW / "f8612024.zip"))
    df = pd.read_excel(z.open("Sales_Ult_Cust_2024.xlsx"), header=[0, 1, 2])
    df.columns = ["|".join(str(x) for x in c if "Unnamed" not in str(x)) for c in df.columns]
    ren = {}
    for c in df.columns:
        lc = c.lower()
        if "utility number" in lc: ren[c] = "uid"
        elif "service type" in lc: ren[c] = "service"
        elif lc.endswith("|state"): ren[c] = "st"
        elif "ba code" in lc: ren[c] = "ba"
        for cls in ("RESIDENTIAL", "COMMERCIAL", "INDUSTRIAL", "TRANSPORTATION", "TOTAL"):
            if c.startswith(cls + "|Sales"): ren[c] = cls[:3].lower() + "_mwh"
            if c.startswith(cls + "|Customers"): ren[c] = cls[:3].lower() + "_cust"
    df = df.rename(columns=ren)[list(dict.fromkeys(ren.values()))]
    df = df[df["uid"].notna()]
    for c in df.columns:
        if c.endswith("_mwh") or c.endswith("_cust"):
            df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0)
    df = df[df["service"].astype(str).isin(["Bundled", "Delivery"])]   # wires customers, no double count
    df["uid"] = df["uid"].astype(int).astype(str)
    df.to_parquet(out)
    log(f"EIA-861: {len(df)} rows")


def dl_eia930() -> None:
    out = PQ / "eia930_profiles_2025.json"
    if out.exists():
        log("have eia930_profiles_2025.json")
        return
    import pandas as pd
    prof = {}
    for kind, key in (("BALANCE", "ba"), ("SUBREGION", "sub")):
        frames = []
        for half in ("Jan_Jun", "Jul_Dec"):
            f = fetch_file(EIA930.format(kind=kind, half=half), RAW / f"EIA930_{kind}_2025_{half}.csv")
            usecols = lambda c: c in ("Balancing Authority", "Data Date", "Hour Number", "Sub-Region", "Demand (MW)")
            frames.append(pd.read_csv(f, usecols=usecols, thousands=",", low_memory=False))
        d = pd.concat(frames)
        d["Demand (MW)"] = pd.to_numeric(d["Demand (MW)"], errors="coerce")
        d = d[d["Demand (MW)"] > 0]
        dt = pd.to_datetime(d["Data Date"], format="%m/%d/%Y")
        d["m"], d["h"], d["date"] = dt.dt.month - 1, d["Hour Number"].astype(int).clip(1, 24) - 1, d["Data Date"]
        code = d["Balancing Authority"] if key == "ba" else d["Balancing Authority"] + ":" + d["Sub-Region"].astype(str)
        d["code"] = code
        for c, g in d.groupby("code"):
            mp = g.groupby(["m", "h"])["Demand (MW)"].mean().unstack().reindex(index=range(12), columns=range(24))
            pk = g.groupby("m")["Demand (MW)"].max().reindex(range(12))
            imax = g["Demand (MW)"].idxmax() if g.index.is_unique else None
            top = g.loc[g["Demand (MW)"] == g["Demand (MW)"].max()].iloc[0]
            prof[c] = {
                "monthly_profile": [[None if math.isnan(v) else round(v) for v in row] for row in mp.values.tolist()],
                "monthly_peak": [None if math.isnan(v) else round(v) for v in pk.tolist()],
                "annual_peak": round(float(top["Demand (MW)"])), "annual_peak_when": f'{top["date"]} h{int(top["h"]) + 1}',
                "energy_gwh": round(float(g["Demand (MW)"].sum()) / 1000), "hours": int(len(g)),
            }
        log(f"EIA-930 {kind}: {sum(1 for k in prof if (':' in k) == (key == 'sub'))} areas")
    out.write_text(json.dumps(prof, separators=(",", ":")))


def dl_cities() -> None:
    out = PQ / "cities.json"
    if out.exists():
        log("have cities.json")
        return
    rows = []
    for layer in (26, 28):     # incorporated places, census designated places
        off = 0
        while True:
            r = get(TIGER + f"{layer}/query", params={
                "where": "POP100>=10000", "outFields": "BASENAME,STATE,POP100,INTPTLAT,INTPTLON",
                "returnGeometry": "false", "resultOffset": off, "resultRecordCount": 2000, "f": "json"})
            j = r.json()
            fs = j.get("features", [])
            for f in fs:
                a = f["attributes"]
                rows.append([a["BASENAME"], a["STATE"], a["POP100"], round(float(a["INTPTLAT"]), 3), round(float(a["INTPTLON"]), 3)])
            if not fs or not j.get("exceededTransferLimit"):
                break
            off += len(fs)
    out.write_text(json.dumps(rows))
    log(f"cities: {len(rows)}")


def dl_states() -> None:
    for f in ("ne_10m_roads", "ne_10m_admin_1_states_provinces_lakes"):
        fetch_file(NE + f + ".geojson", RAW / (f + ".geojson"))


def download() -> None:
    steps = [("Natural Earth roads and states", dl_states), ("Service territories", dl_territories),
             ("EIA-861 sales", dl_eia861), ("Census cities", dl_cities), ("EIA-930 hourly load", dl_eia930)]
    for i, (name, fn) in enumerate(steps, 1):
        log(f"[{i}/{len(steps)}] {name}")
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            log(f"  FAILED: {e}  (re-run later; finished steps are kept)")
    log("download done")


# --------------------------------------------------------------------------- #
# State packs
# --------------------------------------------------------------------------- #
FIPS = {"01": "AL", "02": "AK", "04": "AZ", "05": "AR", "06": "CA", "08": "CO", "09": "CT", "10": "DE", "11": "DC",
        "12": "FL", "13": "GA", "15": "HI", "16": "ID", "17": "IL", "18": "IN", "19": "IA", "20": "KS", "21": "KY",
        "22": "LA", "23": "ME", "24": "MD", "25": "MA", "26": "MI", "27": "MN", "28": "MS", "29": "MO", "30": "MT",
        "31": "NE", "32": "NV", "33": "NH", "34": "NJ", "35": "NM", "36": "NY", "37": "NC", "38": "ND", "39": "OH",
        "40": "OK", "41": "OR", "42": "PA", "44": "RI", "45": "SC", "46": "SD", "47": "TN", "48": "TX", "49": "UT",
        "50": "VT", "51": "VA", "53": "WA", "54": "WV", "55": "WI", "56": "WY", "72": "PR"}
# Utility -> EIA-930 subregion where one exists (more specific than the whole balancing authority).
SUBREGION = {"17609": "CISO:SCE", "14328": "CISO:PGAE", "16609": "CISO:SDGE", "19840": "CISO:VEA"}
ZONE_BY_NAME = [  # (name fragment, EIA-930 subregion) - utility-level load zones inside RTOs
    ("POTOMAC ELECTRIC", "PJM:PEP"), ("BALTIMORE GAS", "PJM:BC"), ("DELMARVA", "PJM:DPL"),
    ("POTOMAC EDISON", "PJM:AP"), ("WEST PENN", "PJM:AP"), ("MONONGAHELA", "PJM:AP"),
    ("VIRGINIA ELECTRIC", "PJM:DOM"), ("COMMONWEALTH EDISON", "PJM:CE"), ("PUBLIC SERVICE ELEC", "PJM:PS"),
    ("JERSEY CENTRAL", "PJM:JC"), ("ATLANTIC CITY", "PJM:AE"), ("PECO", "PJM:PE"), ("PPL ELECTRIC", "PJM:PL"),
    ("METROPOLITAN EDISON", "PJM:ME"), ("PENNSYLVANIA ELECTRIC", "PJM:PN"), ("DUQUESNE", "PJM:DUQ"),
    ("DAYTON POWER", "PJM:DAY"), ("AES OHIO", "PJM:DAY"), ("DUKE ENERGY OHIO", "PJM:DEOK"),
    ("DUKE ENERGY KENTUCKY", "PJM:DEOK"), ("ROCKLAND ELECTRIC", "PJM:RECO"), ("EAST KENTUCKY", "PJM:EKPC"),
    ("OHIO EDISON", "PJM:ATSI"), ("CLEVELAND ELECTRIC", "PJM:ATSI"), ("TOLEDO EDISON", "PJM:ATSI"),
    ("PENNSYLVANIA POWER", "PJM:ATSI"), ("APPALACHIAN POWER", "PJM:AEP"), ("OHIO POWER", "PJM:AEP"),
    ("INDIANA MICHIGAN", "PJM:AEP"), ("KENTUCKY POWER", "PJM:AEP"), ("WHEELING POWER", "PJM:AEP"),
    ("KINGSPORT", "PJM:AEP"), ("CONSOLIDATED EDISON", "NYIS:ZONJ"), ("LONG ISLAND", "NYIS:ZONK"),
    ("CENTRAL MAINE", "ISNE:4001"), ("VERSANT", "ISNE:4001"), ("PUBLIC SERVICE CO OF NH", "ISNE:4002"),
    ("GREEN MOUNTAIN", "ISNE:4003"), ("CONNECTICUT LIGHT", "ISNE:4004"), ("UNITED ILLUMINATING", "ISNE:4004"),
    ("NARRAGANSETT", "ISNE:4005"), ("RHODE ISLAND ENERGY", "ISNE:4005"), ("OKLAHOMA GAS", "SWPP:OKGE"),
    ("SOUTHWESTERN PUBLIC SERVICE", "SWPP:SPS"), ("EMPIRE DISTRICT", "SWPP:EDE"), ("KANSAS CITY POWER", "SWPP:KCPL"),
    ("EVERGY METRO", "SWPP:KCPL"), ("WESTAR", "SWPP:WR"), ("EVERGY KANSAS", "SWPP:WR"), ("OMAHA PUBLIC", "SWPP:OPPD"),
    ("NEBRASKA PUBLIC POWER", "SWPP:NPPD"), ("LINCOLN ELECTRIC", "SWPP:LES"), ("GRAND RIVER DAM", "SWPP:GRDA"),
    ("PUBLIC SERVICE CO OF OKLA", "SWPP:CSWS"), ("SOUTHWESTERN ELECTRIC POWER", "SWPP:CSWS"),
    ("WESTERN FARMERS", "SWPP:WFEC"), ("SUNFLOWER", "SWPP:SECI"), ("CITY UTILITIES OF SPRINGFIELD", "SWPP:SPRM"),
    ("ONCOR", "ERCO"), ("CENTERPOINT ENERGY", "ERCO"), ("AEP TEXAS", "ERCO"), ("TEXAS-NEW MEXICO POWER", "ERCO"),
    ("AUSTIN ENERGY", "ERCO"), ("CPS ENERGY", "ERCO"), ("PUBLIC SERVICE CO OF NM", "PNM:PNM"), ("PUBLIC SERVICE CO OF NEW MEXICO", "PNM:PNM"),
]


CTRL_TO_BA = [("RELIABILITY COUNCIL OF TEXAS", "ERCO"), ("PJM", "PJM"), ("MIDCONTINENT", "MISO"),
    ("SOUTHWEST POWER POOL", "SWPP"), ("NEW YORK INDEPENDENT", "NYIS"), ("ISO NEW ENGLAND", "ISNE"),
    ("CALIFORNIA INDEPENDENT", "CISO"), ("TENNESSEE VALLEY", "TVA"), ("SOUTHERN COMPANY", "SOCO"),
    ("DUKE ENERGY CAROLINAS", "DUK"), ("PROGRESS ENERGY - EAST", "CPLE"), ("PROGRESS EAST", "CPLE"),
    ("PROGRESS ENERGY - WEST", "CPLW"), ("PROGRESS WEST", "CPLW"), ("FLORIDA POWER & LIGHT", "FPL"),
    ("DUKE ENERGY FLORIDA", "FPC"), ("FLORIDA POWER CORP", "FPC"), ("BONNEVILLE", "BPAT"), ("PACIFICORP - EAST", "PACE"),
    ("PACIFICORP - WEST", "PACW"), ("ARIZONA PUBLIC SERVICE", "AZPS"), ("SALT RIVER", "SRP"), ("NEVADA POWER", "NEVP"),
    ("IDAHO POWER", "IPCO"), ("PUBLIC SERVICE COMPANY OF COLORADO", "PSCO"), ("PUGET SOUND", "PSEI"), ("AVISTA", "AVA"),
    ("PORTLAND GENERAL", "PGE"), ("LOUISVILLE GAS", "LGEE"), ("ASSOCIATED ELECTRIC", "AECI"), ("TUCSON ELECTRIC", "TEPC"),
    ("EL PASO ELECTRIC", "EPE"), ("PUBLIC SERVICE COMPANY OF NEW MEXICO", "PNM"), ("LOS ANGELES", "LDWP"),
    ("IMPERIAL IRRIGATION", "IID"), ("BALANCING AUTHORITY OF NORTHERN CALIFORNIA", "BANC"), ("TURLOCK", "TIDC"),
    ("SEATTLE CITY", "SCL"), ("TACOMA", "TPWR"), ("NORTHWESTERN", "NWMT"), ("ROCKY MOUNTAIN", "WACM"),
    ("DESERT SOUTHWEST", "WALC"), ("UPPER GREAT PLAINS WEST", "WAUW"), ("SOUTH CAROLINA ELECTRIC", "SCEG"),
    ("SOUTH CAROLINA PUBLIC SERVICE", "SC"), ("JEA", "JEA"), ("TAMPA ELECTRIC", "TEC"), ("SEMINOLE", "SEC"),
    ("FLORIDA MUNICIPAL", "FMPP"), ("TALLAHASSEE", "TAL"), ("GAINESVILLE", "GVL"), ("HOMESTEAD", "HST"),
    ("SOUTHWESTERN POWER ADMIN", "SPA"), ("CHELAN", "CHPD"), ("DOUGLAS", "DOPD"), ("GRANT COUNTY", "GCPD")]


def _ba_from_ctrl(ctrl) -> str | None:
    up = str(ctrl or "").upper()
    for frag, code in CTRL_TO_BA:
        if frag in up:
            return code
    return None


def _zone(uid: str, name: str, ba: str | None, prof: dict) -> str | None:
    if uid in SUBREGION:
        return SUBREGION[uid]
    up = str(name).upper()
    for frag, z in ZONE_BY_NAME:
        if frag in up and z in prof:
            return z
    return ba if ba in prof else None


def _nz(v):
    try:
        return None if v is None or (isinstance(v, float) and math.isnan(v)) else (int(v) if float(v).is_integer() else float(v))
    except (TypeError, ValueError):
        return v


def _rings(geom, tol):
    """Polygon/MultiPolygon -> list of rings [[lon,lat],...] rounded, simplified."""
    g = geom.simplify(tol, preserve_topology=True)
    polys = getattr(g, "geoms", [g])
    out = []
    for p in polys:
        if p.geom_type != "Polygon" or p.area < tol * tol:
            continue
        for ring in [p.exterior, *p.interiors]:
            cs = [[round(x, 3), round(y, 3)] for x, y in ring.coords]
            if len(cs) > 3:
                out.append(cs)
    return out


def _lines(geom, tol):
    g = geom.simplify(tol)
    parts = getattr(g, "geoms", [g])
    return [[[round(x, 3), round(y, 3)] for x, y in p.coords] for p in parts
            if p.geom_type == "LineString" and len(p.coords) > 1]


SPIKE_RATIO = 2.0  # a month peaking above 2x the median month is a data error, not weather (real summer peaks top out near 1.9x)
_MON = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec']
_DAYS = [31,28,31,30,31,30,31,31,30,31,30,31]


def clean_load(lp: dict) -> dict:
    """Drop EIA-930 spike errors (e.g. AVA 810,948 MW) from a load profile; recompute peak and energy."""
    mp = lp.get("monthly_peak") or []
    vals = sorted(v for v in mp if v is not None)
    if len(vals) < 6:
        return lp
    lim = SPIKE_RATIO * vals[len(vals) // 2]
    prof = lp.get("monthly_profile") or []
    if not any(v is not None and v > lim for v in mp) and not any(v is not None and v > lim for r in prof for v in r):
        return lp
    lp = dict(lp)
    lp["monthly_peak"] = [None if (v is not None and v > lim) else v for v in mp]
    lp["monthly_profile"] = [[None if (v is not None and v > lim) else v for v in r] for r in prof]
    pv, pi = max((v, i) for i, v in enumerate(lp["monthly_peak"]) if v is not None)
    lp["annual_peak_raw"], lp["annual_peak"] = lp["annual_peak"], pv
    lp["annual_peak_when"] = f"{_MON[pi]} 2025 (hour dropped in cleaning)"
    e = 0.0
    for m, r in enumerate(lp["monthly_profile"]):
        r = [v for v in r if v is not None]
        if r:
            e += sum(r) / len(r) * 24 * _DAYS[m]
    lp["energy_gwh"], lp["hours"], lp["cleaned"] = round(e / 1000), 8760, True
    return lp



def add_tlines(pack: dict) -> dict:
    """Attach transmission lines (>= 115 kV) that touch this pack's map box. Needs data/tlines115.json (tlines.py)."""
    src = DATA / "tlines115.json" if "DATA" in globals() else Path(__file__).resolve().parent / "data" / "tlines115.json"
    if not src.exists():
        return pack
    global _TL
    try:
        _TL
    except NameError:
        _TL = json.loads(src.read_text())
    x0, y0, x1, y1 = pack["bbox"]
    owners, oidx, rows = [], {}, []
    for kv, oi, cs in _TL["lines"]:
        if not any(x0 <= x <= x1 and y0 <= y <= y1 for x, y in cs):
            continue
        o = _TL["owners"][oi]
        if o not in oidx:
            oidx[o] = len(owners); owners.append(o)
        rows.append([kv, oidx[o], cs])
    pack["tlines"], pack["towners"], pack["tsource"] = rows, owners, _TL.get("source", "")
    return pack


def add_h8760(pack: dict) -> dict:
    """Attach 2025 hour-by-hour statistics (build8760.py) for the load areas used in this pack."""
    src = Path(__file__).resolve().parent / "data" / "h8760_stats.json"
    if not src.exists():
        return pack
    global _H8
    try:
        _H8
    except NameError:
        _H8 = json.loads(src.read_text())
    keys = set((pack.get("loads") or {}).keys())
    pack["h8760"] = {k: _H8["areas"][k] for k in keys if k in _H8["areas"]}
    pack["h8760_src"] = _H8.get("source", "") + ", 2025"
    return pack

def _review_loads(st: str) -> set:
    """Load areas that a hand review assigns to its utilities (site/data/reviews/ST.json, key 'load')."""
    f = ROOT / "site" / "data" / "reviews" / f"{st}.json"
    if not f.exists():
        return set()
    rv = json.loads(f.read_text())
    return {u["load"] for u in rv.get("utilities", {}).values() if u.get("load")}


def packs(only: list[str] | None = None) -> None:
    import geopandas as gpd
    import pandas as pd
    from shapely.geometry import box, shape

    terr = gpd.read_parquet(PQ / "territories.parquet")
    terr = terr[terr.geometry.notna() & ~terr.geometry.is_empty]
    sales = pd.read_parquet(PQ / "eia861_2024.parquet") if (PQ / "eia861_2024.parquet").exists() else None
    prof = json.loads((PQ / "eia930_profiles_2025.json").read_text()) if (PQ / "eia930_profiles_2025.json").exists() else {}
    cities = json.loads((PQ / "cities.json").read_text()) if (PQ / "cities.json").exists() else []
    adm = json.loads((RAW / "ne_10m_admin_1_states_provinces_lakes.geojson").read_text())
    states = {f["properties"]["postal"]: shape(f["geometry"]).buffer(0) for f in adm["features"]
              if f["properties"].get("adm0_a3") == "USA"}
    land_all = [shape(f["geometry"]).buffer(0) for f in adm["features"]
                if f["properties"].get("adm0_a3") in ("USA", "CAN", "MEX")]
    land_tree = gpd.GeoSeries(land_all, crs=4326)
    roads = json.loads((RAW / "ne_10m_roads.geojson").read_text())
    road_feats = []
    for f in roads["features"]:
        p = f["properties"]
        if p.get("sov_a3") != "USA" or p.get("type") == "Ferry Route":
            continue
        lvl = p.get("level")
        t = "i" if lvl == "Interstate" else ("us" if lvl == "Federal" else "st")
        lab = (p.get("label") or p.get("name") or "").strip()
        lab = (("I-" if t == "i" else "US " if t == "us" else "SR ") + lab) if lab else ""
        road_feats.append((t, lab, shape(f["geometry"])))
    rtree = gpd.GeoSeries([g for _, _, g in road_feats], crs=4326)

    by_uid = {}
    if sales is not None:
        agg = sales.groupby("uid").agg({c: "sum" for c in sales.columns if c.endswith(("_mwh", "_cust"))})
        bas = sales.groupby("uid")["ba"].agg(lambda s: s.dropna().astype(str).mode().iat[0] if s.dropna().size else None)
        for uid, row in agg.iterrows():
            by_uid[uid] = {k: round(float(v)) for k, v in row.items() if v}
            by_uid[uid]["ba"] = bas.get(uid)

    terr = terr.reset_index(drop=True)
    sindex = terr.sindex
    todo = [s for s in states if not only or s in only]
    log(f"building {len(todo)} state packs ...")
    for st in sorted(todo, key=lambda s: (s == "AK", s)):   # Alaska last: biggest and slowest
        sg = states[st]
        if st == "AK":                     # Aleutians cross 180 deg: keep the western-hemisphere part
            sg = sg.intersection(box(-180, 50, -129, 72))
        area = box(*sg.bounds).buffer(0.6 if st not in ("AK", "HI") else 0.3)
        cand = terr.iloc[list(sindex.query(area, predicate="intersects"))]
        if cand.empty:
            continue
        tol = max(0.002, min(0.02, (sg.bounds[2] - sg.bounds[0]) / 1500))
        clip = area.envelope
        utils = []
        for _, r in cand.iterrows():
            g = r.geometry.intersection(clip)
            if g.is_empty:
                continue
            inner = r.geometry.intersection(sg)
            frac = inner.area / max(r.geometry.area, 1e-12)
            serves = frac >= 0.05 or inner.area >= 0.05 or sg.contains(r.geometry.representative_point())
            uid = str(r["id"])
            s = by_uid.get(uid, {})
            ba = s.get("ba") or _ba_from_ctrl(r.get("cntrl_area"))
            pkey = _zone(uid, r["name"], ba, prof)
            utils.append({
                "id": uid, "name": r["name"], "type": _nz(r.get("type")), "ctrl": _nz(r.get("cntrl_area")),
                "serves": bool(serves), "cust": _nz(s.get("tot_cust") or r.get("customers")),
                "peak": _nz(r.get("summr_peak")), "ba": _nz(ba), "load": pkey,
                "sales": {k: s[k] for k in ("res_mwh", "com_mwh", "ind_mwh", "tra_mwh", "tot_mwh") if k in s},
                "custs": {k: s[k] for k in ("res_cust", "com_cust", "ind_cust") if k in s},
                "rings": _rings(g, tol if serves else tol * 2),
            })
        # roads + labels
        idx = list(rtree.sindex.query(area, predicate="intersects"))
        rd = {"i": [], "us": [], "st": []}
        labels = []
        for i in idx:
            t, lab, g = road_feats[i]
            gi = g.intersection(clip)
            if gi.is_empty:
                continue
            rd[t] += _lines(gi, tol)
            if lab and gi.length > 0.25:
                c = gi.interpolate(0.5, normalized=True)
                labels.append([lab, t, round(c.x, 3), round(c.y, 3)])
        cs = [c for c in cities if area.contains(shape({"type": "Point", "coordinates": [c[4], c[3]]}))]
        cs = [[c[0], FIPS.get(c[1], c[1]), c[2], c[3], c[4]] for c in sorted(cs, key=lambda c: -c[2])]
        loads = {u["load"]: prof[u["load"]] for u in utils if u["load"] and u["load"] in prof}
        for k in _review_loads(st):  # zones chosen in hand reviews (e.g. MISO:0035, ERCO:NCEN)
            if k in prof:
                loads[k] = prof[k]
        land = []
        for i in land_tree.sindex.query(area, predicate="intersects"):
            land += _rings(land_all[i].intersection(clip), tol * 2)
        pack = {"state": st, "bbox": [round(v, 3) for v in area.bounds], "state_rings": _rings(sg, tol), "land": land,
                "utilities": utils, "roads": rd, "roadlabels": labels, "cities": cs, "loads": loads,
                "built": time.strftime("%Y-%m-%d"), "note": "Automated from public data; not yet reviewed."}
        out = PACKS / f"{st}.json"
        if pack.get("loads"):
            pack["loads"] = {k: clean_load(v) for k, v in pack["loads"].items()}
        pack = add_tlines(pack)
        pack = add_h8760(pack)
        out.write_text(json.dumps(pack, separators=(",", ":"), allow_nan=False))
        log(f"{st}: {sum(u['serves'] for u in utils)} utilities, {len(cs)} cities -> {out.stat().st_size / 1e6:.2f} MB")
    built = sorted(p.stem for p in PACKS.glob("??.json"))
    (PACKS / "index.json").write_text(json.dumps(built))
    log(f"packs done: {len(built)} states")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    if cmd in ("download", "all"):
        download()
    if cmd in ("packs", "all"):
        packs(sys.argv[2:] or None)
