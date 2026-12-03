"""Extra data for the website's interactive sections.

Downloads (each cached; delete the file to re-download):
  extra_acs.csv            ACS median gross rent (B25064), household income brackets (B19001)
                           and the 95th-percentile household income (B19080_005E) for
                           every place: counties, California and US (1-year) and
                           cities, California and US (5-year).
  rates_cpi.csv            Freddie Mac 30-year fixed mortgage rate and the CPI-U,
                           averaged by calendar year (from FRED, St. Louis Fed).
  zillow_zhvi_monthly.csv  Zillow Home Value Index by month for the three counties,
                           California and the United States.
  data/ca_map.json         California county outlines (Census cartographic boundaries)
                           with each county's price-to-income ratio (newest ACS 5-year).

Run: uv run python fetch_extra_data.py
"""
import io
import json
import os
import time
import zipfile
from pathlib import Path

import pandas as pd
import requests
import shapefile  # pyshp

HERE = Path(__file__).parent
KEY = os.environ.get("CENSUS_API_KEY") or ((HERE / ".census_api_key").read_text().strip() if (HERE / ".census_api_key").exists() else None)
# Without a key the Census API still answers small numbers of requests.

BRACKETS = [f"B19001_{i:03d}E" for i in range(1, 18)]  # 001 = total, 002..017 = brackets
VARS = ["B25064_001E", "B19080_005E"] + BRACKETS
BENCH = {"California": ("state:06", None), "United States": ("us:1", None)}
SETS = {
    "acs1": ({"Santa Barbara County": ("county:083", "state:06"),
              "Ventura County": ("county:111", "state:06"),
              "San Luis Obispo County": ("county:079", "state:06"), **BENCH},
             [y for y in range(2010, 2026) if y != 2020]),
    "acs5": ({"Santa Barbara (city)": ("place:69070", "state:06"),
              "Ventura (city)": ("place:65042", "state:06"),
              "San Luis Obispo (city)": ("place:68154", "state:06"), **BENCH},
             list(range(2010, 2026))),
}


def census(year, survey, geo_for, geo_in):
    url = f"https://api.census.gov/data/{year}/acs/{survey}"
    params = {"get": ",".join(VARS), "for": geo_for}
    if KEY:
        params["key"] = KEY
    if geo_in:
        params["in"] = geo_in
    for _ in range(10):
        r = requests.get(url, params=params, timeout=30, allow_redirects=False)
        if not (r.status_code == 302 and "invalid_key" in r.headers.get("Location", "")):
            break
        time.sleep(15)
    if r.status_code != 200 or not r.text.startswith("["):
        return None
    head, vals = r.json()[0], r.json()[1]
    return dict(zip(head, vals))


def fetch_acs():
    out = HERE / "extra_acs.csv"
    if out.exists():
        return
    rows = []
    for survey, (places, years) in SETS.items():
        for year in years:
            for place, (f, i) in places.items():
                rec = census(year, survey, f, i)
                if rec is None:
                    print(f"  skip {survey} {year} {place}")
                    continue
                row = {"survey": survey, "year": year, "place": place,
                       "rent": rec["B25064_001E"], "p95": rec["B19080_005E"]}
                row.update({v: rec[v] for v in BRACKETS})
                rows.append(row)
            print(survey, year, "done")
    df = pd.DataFrame(rows)
    for c in df.columns[3:]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
        df.loc[df[c] < 0, c] = None  # Census uses negative codes for "not available"
    df.to_csv(out, index=False)


def fred(series):
    r = requests.get("https://fred.stlouisfed.org/graph/fredgraph.csv", params={"id": series}, timeout=60)
    r.raise_for_status()
    d = pd.read_csv(io.StringIO(r.text))
    d.columns = ["date", "v"]
    d["v"] = pd.to_numeric(d.v, errors="coerce")
    d["year"] = d.date.str[:4].astype(int)
    return d.groupby("year").v.agg(["mean", "count"])


def fetch_rates_cpi():
    out = HERE / "rates_cpi.csv"
    if out.exists():
        return
    rate, cpi = fred("MORTGAGE30US"), fred("CPIAUCSL")
    df = pd.DataFrame({"rate": rate["mean"].round(3), "rate_weeks": rate["count"],
                       "cpi": cpi["mean"].round(3), "cpi_months": cpi["count"]})
    df = df[(df.index >= 2000)].dropna(subset=["rate", "cpi"])
    df.index.name = "year"
    df.to_csv(out)


ZILLOW = "https://files.zillowstatic.com/research/public_csvs/zhvi/{}_zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month.csv"


def fetch_zillow_monthly():
    out = HERE / "zillow_zhvi_monthly.csv"
    if out.exists():
        return
    county = pd.read_csv(ZILLOW.format("County"))
    county = county[(county.State == "CA") & county.RegionName.isin(
        ["Santa Barbara County", "Ventura County", "San Luis Obispo County"])]
    state = pd.read_csv(ZILLOW.format("State"))
    state = state[state.RegionName == "California"]
    metro = pd.read_csv(ZILLOW.format("Metro"))
    us = metro[metro.RegionName == "United States"]
    parts = []
    for d in (county, state, us):
        months = [c for c in d.columns if c[:2] in ("19", "20")]
        long = d.melt(id_vars="RegionName", value_vars=months, var_name="month", value_name="zhvi")
        parts.append(long.rename(columns={"RegionName": "place"}))
    df = pd.concat(parts).dropna()
    df["month"] = df.month.str[:7]
    df["zhvi"] = df.zhvi.round(0).astype(int)
    df.to_csv(out, index=False)


def build_map():
    out = HERE / "data" / "ca_map.json"
    url = "https://www2.census.gov/geo/tiger/GENZ2023/shp/cb_2023_us_county_20m.zip"
    z = zipfile.ZipFile(io.BytesIO(requests.get(url, timeout=120).content))
    name = "cb_2023_us_county_20m"
    sf = shapefile.Reader(shp=io.BytesIO(z.read(name + ".shp")), dbf=io.BytesIO(z.read(name + ".dbf")))
    fields = [f[0] for f in sf.fields[1:]]
    ratios = pd.read_csv(HERE / "ca_counties_5yr.csv")
    y = int(ratios.year.iloc[0])
    ratios["geoid"] = ratios.GEO_ID.str[-5:]
    ratios = ratios.set_index("geoid")

    shapes = []
    for sr in sf.iterShapeRecords():
        rec = dict(zip(fields, sr.record))
        if rec["STATEFP"] != "06":
            continue
        pts, parts = sr.shape.points, list(sr.shape.parts) + [len(sr.shape.points)]
        rings = [pts[parts[k]:parts[k + 1]] for k in range(len(parts) - 1)]
        shapes.append((rec["GEOID"], rec["NAME"], rings))

    # Equirectangular projection scaled for California's latitude, fitted to 600 px wide.
    import math
    k = math.cos(math.radians(37.2))
    xs = [x * k for _, _, rs in shapes for r in rs for x, _ in r]
    ys = [-y for _, _, rs in shapes for r in rs for _, y in r]
    x0, y0 = min(xs), min(ys)
    scale = 600 / (max(xs) - x0)
    height = round((max(ys) - y0) * scale)
    counties = []
    for geoid, nm, rings in shapes:
        d = ""
        for ring in rings:
            pts = [((x * k - x0) * scale, (-y - y0) * scale) for x, y in ring]
            d += "M" + "L".join(f"{px:.1f} {py:.1f}" for px, py in pts) + "Z"
        r = ratios.loc[geoid] if geoid in ratios.index else None
        counties.append({"id": geoid, "name": nm + " County", "d": d,
                         "income": None if r is None else int(r.income),
                         "value": None if r is None else int(r.home_value)})
    state = ratios.loc[ratios.place == "California"].iloc[0] if (ratios.place == "California").any() else None
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"width": 600, "height": height, "years": f"{y - 4}–{y}",
                               "state": None if state is None else {"income": int(state.income), "value": int(state.home_value)},
                               "counties": sorted(counties, key=lambda c: c["name"])}, separators=(",", ":")))
    print("map:", len(counties), "counties")


if __name__ == "__main__":
    fetch_rates_cpi(); print("rates + CPI done")
    fetch_zillow_monthly(); print("Zillow monthly done")
    build_map()
    fetch_acs(); print("ACS extra done")
