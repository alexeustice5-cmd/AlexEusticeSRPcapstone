"""Write the data file the website's interactive charts read.

Run after the other scripts whenever the CSVs change:
  uv run python build_site_data.py
Writes data/places.json:
  oneYear / fiveYear: {place: [{y, inc, val, z, rent, p95, hh}]}
      inc  median household income        val  Census median home value
      z    Zillow typical home value (yearly average, counties/CA/US only)
      rent median gross rent (monthly)    p95  95th-percentile household income
      hh   households by income bracket: [total, <10k, 10-15k, ... 150-200k, 200k+]
  rates:   {year: average 30-year fixed mortgage rate, %}
  cpi:     {year: CPI-U yearly average}
  monthly: {place: {start: "YYYY-MM", v: [Zillow value per month]}}
(data/ca_map.json is written by fetch_extra_data.py.)
"""
import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
OUT = HERE / "data" / "places.json"
BRACKETS = [f"B19001_{i:03d}E" for i in range(1, 18)]


def num(v):
    return None if pd.isna(v) else int(round(v))


def main():
    counties = pd.read_csv(HERE / "acs_data.csv")          # ACS 1-year: counties, California, US
    cities = pd.read_csv(HERE / "acs_data_cities.csv")     # ACS 5-year: cities, California, US
    zillow = pd.read_csv(HERE / "zillow_zhvi_annual.csv")
    extra = pd.read_csv(HERE / "extra_acs.csv")
    counties = counties.merge(zillow[["place", "year", "zhvi"]], on=["place", "year"], how="left")

    out = {}
    for key, df, survey in (("oneYear", counties, "acs1"), ("fiveYear", cities, "acs5")):
        df = df.merge(extra[extra.survey == survey].drop(columns="survey"), on=["place", "year"], how="left")
        out[key] = {}
        for place, g in df.groupby("place"):
            out[key][place] = [{
                "y": int(r.year), "inc": num(r.income), "val": num(r.home_value),
                **({"z": num(r.zhvi)} if "zhvi" in df else {}),
                "rent": num(r.rent), "p95": num(r.p95),
                "hh": [num(getattr(r, b)) for b in BRACKETS],
            } for r in g.sort_values("year").itertuples(index=False)]

    rc = pd.read_csv(HERE / "rates_cpi.csv")
    rc = rc[rc.year >= 2000]
    out["rates"] = {int(r.year): float(r.rate) for r in rc.itertuples()}
    out["cpi"] = {int(r.year): float(r.cpi) for r in rc.itertuples()}

    # The current year, before the Census has released it: Zillow's average so far.
    last_acs = int(counties.year.max())
    later = zillow[zillow.year > last_acs]
    if len(later):
        y = int(later.year.max())
        cur = later[later.year == y]
        out["partial"] = {"year": y, "months": int(cur.months.max()), "zhvi": {r.place: num(r.zhvi) for r in cur.itertuples()}}

    m = pd.read_csv(HERE / "zillow_zhvi_monthly.csv").sort_values("month")
    out["monthly"] = {p: {"start": g.month.iloc[0], "v": [int(v) for v in g.zhvi]} for p, g in m.groupby("place")}

    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(out, separators=(",", ":")))
    print("Wrote", OUT.relative_to(HERE), f"{OUT.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
