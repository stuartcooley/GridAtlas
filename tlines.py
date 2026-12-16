"""Grid Atlas: transmission lines (115 kV and up), from the archived HIFLD Open layer.

Source: HIFLD Open "Transmission Lines" (DHS / ORNL, 69-765 kV), archived after HIFLD Open
shut down (Aug 2025) by SeerAI on Source Cooperative, CC BY 4.0
(bucket us-west-2.opendata.source.coop, prefix seerai/hifld/transmission-lines/).
This script lists the archive to find the real file name, downloads it to data/raw/
(git-ignored), keeps >= 115 kV, simplifies, and writes data/tlines115.json (committed).
Kept fields: voltage (kV) and owner only. Substation names are deliberately dropped.
"""
import json, re, sys
from pathlib import Path
import requests

HERE = Path(__file__).resolve().parent
RAWDIR = HERE / "data" / "raw"
OUT = HERE / "data" / "tlines115.json"
BUCKET = "https://s3.us-west-2.amazonaws.com/us-west-2.opendata.source.coop"
PREFIX = "seerai/hifld/transmission-lines/"
MIN_KV = 115
SIMPLIFY_DEG = 0.003   # about 300 m
CLASS_KV = {"100-161": 138, "220-287": 230, "345": 345, "500": 500, "735 AND ABOVE": 765, "DC": 500}


def list_keys():
    keys, token = [], None
    while True:
        params = {"list-type": "2", "prefix": PREFIX}
        if token:
            params["continuation-token"] = token
        r = requests.get(BUCKET, params=params, timeout=60)
        print("Listing archive:", r.status_code)
        r.raise_for_status()
        x = r.text
        keys += [(k, int(s)) for k, s in re.findall(r"<Key>([^<]+)</Key>.*?<Size>(\d+)</Size>", x, re.S)]
        m = re.search(r"<NextContinuationToken>([^<]+)</NextContinuationToken>", x)
        if not m:
            break
        token = m.group(1)
    for k, s in keys:
        print(f"  {k}  ({s/1e6:.1f} MB)")
    return keys


def download():
    RAWDIR.mkdir(parents=True, exist_ok=True)
    have = sorted(RAWDIR.glob("transmission-lines*.parquet"))
    if have and have[0].stat().st_size > 1_000_000:
        print("Already downloaded:", have[0].name)
        return have
    keys = [k for k, s in list_keys() if k.endswith(".parquet")]
    if not keys:
        sys.exit("No Parquet files found in the archive listing above. Copy these lines to Claude.")
    paths = []
    for k in keys:
        dest = RAWDIR / ("transmission-lines" + ("" if len(keys) == 1 else "-" + str(len(paths))) + ".parquet")
        print("Downloading", k)
        with requests.get(f"{BUCKET}/{k}", stream=True, timeout=300) as r:
            r.raise_for_status()
            tmp = dest.with_suffix(".part")
            with open(tmp, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
            tmp.replace(dest)
        print(f"  saved {dest.name} ({dest.stat().st_size/1e6:.0f} MB)")
        paths.append(dest)
    return paths


def read_any(path):
    import geopandas as gpd
    try:
        return gpd.read_parquet(path)
    except Exception as e:
        import pandas as pd
        from shapely import wkb
        print(f"Not GeoParquet ({e}); reading WKB geometry")
        df = pd.read_parquet(path)
        gc = next(c for c in df.columns if c.lower() in ("geometry", "geom", "shape", "wkb_geometry"))
        return gpd.GeoDataFrame(df.drop(columns=[gc]), geometry=df[gc].apply(lambda b: wkb.loads(bytes(b)) if b is not None else None), crs=4326)


def build(paths):
    import pandas as pd
    g = pd.concat([read_any(p) for p in paths], ignore_index=True)
    import geopandas as gpd
    g = gpd.GeoDataFrame(g, geometry="geometry", crs=g.crs if hasattr(g, "crs") else None)
    print(f"{len(g):,} lines; columns: {list(g.columns)}")
    cols = {c.upper(): c for c in g.columns}
    V, C, O = cols.get("VOLTAGE"), cols.get("VOLT_CLASS"), cols.get("OWNER")
    v = pd.to_numeric(g[V], errors="coerce") if V else pd.Series(float("nan"), index=g.index)
    cls = g[C].astype(str).str.upper().str.strip() if C else pd.Series("", index=g.index)
    kv = v.where(v > 0, cls.map(CLASS_KV))
    g = g[kv >= MIN_KV].copy(); kv = kv[kv >= MIN_KV]
    if g.crs is None:
        g = g.set_crs(4326, allow_override=True)
    if g.crs.to_epsg() != 4326:
        g = g.to_crs(4326)
    g["geometry"] = g.geometry.simplify(SIMPLIFY_DEG, preserve_topology=False)
    owners, oidx, rows = [], {}, []
    for (i, r), k in zip(g.iterrows(), kv):
        geom = r.geometry
        if geom is None or geom.is_empty:
            continue
        o = str(r[O]).strip() if O and r[O] is not None else "NOT AVAILABLE"
        if o not in oidx:
            oidx[o] = len(owners); owners.append(o)
        parts = list(geom.geoms) if geom.geom_type.startswith("Multi") else [geom]
        for p in parts:
            cs = [[round(x, 3), round(y, 3)] for x, y in p.coords]
            cs = [c for j, c in enumerate(cs) if j == 0 or c != cs[j - 1]]
            if len(cs) >= 2:
                rows.append([int(round(k)), oidx[o], cs])
    OUT.write_text(json.dumps({"source": "HIFLD Open Transmission Lines (archived by SeerAI on Source Cooperative, CC BY 4.0)",
                               "min_kv": MIN_KV, "owners": owners, "lines": rows}, separators=(",", ":")))
    print(f"Wrote {OUT.name}: {len(rows):,} line pieces, {len(owners):,} owners, {OUT.stat().st_size/1e6:.1f} MB")


if __name__ == "__main__":
    build(download())
