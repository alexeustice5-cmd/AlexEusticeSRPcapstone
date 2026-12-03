"""Write the data files the website's interactive charts read.

Run after the other scripts whenever the CSVs change:
  uv run python build_site_data.py
Writes data/places.json.
"""
import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
OUT = HERE / "data" / "places.json"


def rows(df, cols):
    return [[int(r[0])] + [None if pd.isna(v) else int(round(v)) for v in r[1:]]
            for r in df[["year"] + cols].itertuples(index=False)]


def main():
    counties = pd.read_csv(HERE / "acs_data.csv")          # ACS 1-year: counties, California, US
    cities = pd.read_csv(HERE / "acs_data_cities.csv")     # ACS 5-year: cities, California, US
    zillow = pd.read_csv(HERE / "zillow_zhvi_annual.csv")
    counties = counties.merge(zillow[["place", "year", "zhvi"]], on=["place", "year"], how="left")

    out = {"oneYear": {}, "fiveYear": {}}
    for place, g in counties.groupby("place"):
        out["oneYear"][place] = rows(g.sort_values("year"), ["income", "home_value", "zhvi"])
    for place, g in cities.groupby("place"):
        out["fiveYear"][place] = rows(g.sort_values("year"), ["income", "home_value"])
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(out, separators=(",", ":")))
    print("Wrote", OUT.relative_to(HERE), {k: sorted(v) for k, v in out.items()})


if __name__ == "__main__":
    main()
