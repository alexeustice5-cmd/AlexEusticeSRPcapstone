"""Bring every dataset up to date, then rebuild the graphs and the website data.

Adds only what is new:
  - ACS 1-year years (counties, California, US) the Census has released since the last run
  - ACS 5-year years (cities, California, US), and the newest 5-year county data for the map
  - the latest Zillow home values (monthly, and yearly averages; the current year is partial)
  - the latest mortgage rates and CPI from FRED
Then redraws every PNG graph and rewrites data/places.json and data/ca_map.json.

Run:  uv run python update_data.py
GitHub Actions runs this automatically every month (.github/workflows/update-data.yml)
and commits any changes, so the website updates itself when new data comes out.

A Census API key is optional: it is read from CENSUS_API_KEY or .census_api_key.
Without one the Census API still answers the handful of requests this makes.
"""
import datetime
import os
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd
import requests

HERE = Path(__file__).parent
KEY = os.environ.get("CENSUS_API_KEY") or ((HERE / ".census_api_key").read_text().strip() if (HERE / ".census_api_key").exists() else None)
THIS_YEAR = datetime.date.today().year
BENCH = {"California": ("state:06", None), "United States": ("us:1", None)}
COUNTIES = {"Santa Barbara County": ("county:083", "state:06"), "Ventura County": ("county:111", "state:06"),
            "San Luis Obispo County": ("county:079", "state:06"), **BENCH}
CITIES = {"Santa Barbara (city)": ("place:69070", "state:06"), "Ventura (city)": ("place:65042", "state:06"),
          "San Luis Obispo (city)": ("place:68154", "state:06"), **BENCH}
MAIN = {"B19013_001E": "income", "B25077_001E": "home_value"}


def get(year, survey, variables, geo_for, geo_in=None):
    """One ACS API call. Returns a list of records (dicts), or None if that year/survey isn't out."""
    url = f"https://api.census.gov/data/{year}/acs/{survey}"
    params = {"get": ",".join(variables), "for": geo_for}
    if geo_in:
        params["in"] = geo_in
    if KEY:
        params["key"] = KEY
    for _ in range(6):
        try:
            r = requests.get(url, params=params, timeout=60, allow_redirects=False)
        except requests.RequestException:
            time.sleep(10)
            continue
        if r.status_code == 302 and "invalid_key" in r.headers.get("Location", ""):
            time.sleep(15)  # a brand-new key can be rejected for a while
            continue
        break
    else:
        return None
    if r.status_code != 200 or not r.text.startswith("["):
        return None
    head, *rows = r.json()
    return [dict(zip(head, row)) for row in rows]


def released(year, survey):
    return get(year, survey, ["NAME"], "state:06") is not None


def missing_years(df, survey):
    have = set(df.year) if len(df) else set()
    return [y for y in range(2010, THIS_YEAR) if y not in have and not (survey == "acs1" and y == 2020)]


def update_main(cache, survey, places):
    """acs_data.csv / acs_data_cities.csv: median income and median home value."""
    path = HERE / cache
    df = pd.read_csv(path) if path.exists() else pd.DataFrame(columns=["year", "place", "income", "home_value"])
    rows = []
    for year in missing_years(df, survey):
        if not released(year, survey):
            continue
        for place, (f, i) in places.items():
            rec = get(year, survey, list(MAIN), f, i)
            if rec:
                rows.append({"year": year, "place": place, **{n: float(rec[0][v]) for v, n in MAIN.items()}})
    if rows:
        df = pd.concat([df, pd.DataFrame(rows)]).sort_values(["year", "place"])
        df.to_csv(path, index=False)
    added = sorted({r["year"] for r in rows})
    print(f"{cache}: {'added ' + ', '.join(map(str, added)) if added else 'up to date'}")
    return added


def update_extra():
    """extra_acs.csv: rent, 95th-percentile income and income brackets."""
    import fetch_extra_data as fx
    path = HERE / "extra_acs.csv"
    df = pd.read_csv(path)
    rows = []
    for survey, places in (("acs1", COUNTIES), ("acs5", CITIES)):
        for year in missing_years(df[df.survey == survey], survey):
            if not released(year, survey):
                continue
            for place, (f, i) in places.items():
                rec = get(year, survey, fx.VARS, f, i)
                if not rec:
                    continue
                rec = rec[0]
                row = {"survey": survey, "year": year, "place": place, "rent": rec["B25064_001E"], "p95": rec["B19080_005E"]}
                row.update({v: rec[v] for v in fx.BRACKETS})
                rows.append(row)
    if rows:
        new = pd.DataFrame(rows)
        for c in new.columns[3:]:
            new[c] = pd.to_numeric(new[c], errors="coerce")
            new.loc[new[c] < 0, c] = None
        df = pd.concat([df, new]).sort_values(["survey", "year", "place"])
        df.to_csv(path, index=False)
    print(f"extra_acs.csv: {'added ' + str(len(rows)) + ' rows' if rows else 'up to date'}")
    return bool(rows)


def update_counties_5yr():
    """ca_counties_5yr.csv: every California county, newest ACS 5-year (for the map and ranking)."""
    path = HERE / "ca_counties_5yr.csv"
    have = int(pd.read_csv(path).year.iloc[0]) if path.exists() else 0
    for year in range(THIS_YEAR - 1, have, -1):
        counties = get(year, "acs5", ["NAME", "GEO_ID", *MAIN], "county:*", "state:06")
        if not counties:
            continue
        state = get(year, "acs5", ["NAME", "GEO_ID", *MAIN], "state:06")
        df = pd.DataFrame(counties + state)
        df = pd.DataFrame({"GEO_ID": df.GEO_ID, "income": df.B19013_001E.astype(float), "home_value": df.B25077_001E.astype(float),
                           "place": df.NAME.str.replace(", California", ""), "year": year})
        df.to_csv(path, index=False)
        print(f"ca_counties_5yr.csv: updated to {year - 4}-{year}")
        return True
    print("ca_counties_5yr.csv: up to date")
    return False


def update_market():
    """Zillow (monthly + yearly averages), mortgage rates and CPI: re-downloaded every run."""
    import fetch_extra_data as fx
    for name in ("zillow_zhvi_monthly.csv", "rates_cpi.csv"):
        (HERE / name).unlink(missing_ok=True)
    fx.fetch_zillow_monthly()
    fx.fetch_rates_cpi()
    m = pd.read_csv(HERE / "zillow_zhvi_monthly.csv")
    m["year"] = m.month.str[:4].astype(int)
    annual = m.groupby(["place", "year"]).agg(zhvi=("zhvi", "mean"), months=("zhvi", "count")).reset_index()
    annual.to_csv(HERE / "zillow_zhvi_annual.csv", index=False)
    print(f"Zillow: through {m.month.max()}; rates and CPI: refreshed")


def run(*args):
    print("$", " ".join(args))
    subprocess.run([sys.executable, *args], cwd=HERE, check=True)


def main():
    """Run every step; if one source fails, keep going with the others and record it in data/status.json."""
    import datetime as dt
    import json
    import traceback
    status = {}

    def step(name, fn, *args):
        try:
            result = fn(*args)
            status[name] = {"ok": True}
            return result
        except Exception as e:  # noqa: BLE001 - one broken source must not stop the rest
            traceback.print_exc()
            status[name] = {"ok": False, "error": f"{type(e).__name__}: {e}"[:300]}
            print(f"!! {name} failed; keeping the previous data for it")

    step("Census 1-year (counties, California, US)", update_main, "acs_data.csv", "acs1", COUNTIES)
    step("Census 5-year (cities)", update_main, "acs_data_cities.csv", "acs5", CITIES)
    step("Census rent and income brackets", update_extra)
    step("Census 5-year (all California counties)", update_counties_5yr)
    step("Zillow, mortgage rates and inflation", update_market)
    # Redraw the graphs and rebuild the website's data files.
    step("Graphs: income and home value (counties)", run, "acs_income_vs_home_value.py", "counties")
    step("Graphs: income and home value (cities)", run, "acs_income_vs_home_value.py", "cities")
    step("Graphs: monthly cost (counties)", run, "affordability_donuts.py", "counties")
    step("Graphs: monthly cost (cities)", run, "affordability_donuts.py", "cities")
    step("Graphs: research question 1", run, "q1_santa_barbara_ratio.py")
    step("California county map", run, "-c", "import fetch_extra_data as f; f.build_map()")
    step("Website data", run, "build_site_data.py")

    counties = pd.read_csv(HERE / "acs_data.csv")
    cities = pd.read_csv(HERE / "acs_data_cities.csv")
    zil = pd.read_csv(HERE / "zillow_zhvi_monthly.csv")
    ca5 = pd.read_csv(HERE / "ca_counties_5yr.csv")
    failed = [k for k, v in status.items() if not v["ok"]]
    out = {
        "updated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"),
        "census_year": int(counties.year.max()), "city_year": int(cities.year.max()),
        "map_years": f"{int(ca5.year.iloc[0]) - 4}–{int(ca5.year.iloc[0])}", "zillow_through": str(zil.month.max()),
        "ok": not failed, "failed": failed, "steps": status,
    }
    (HERE / "data" / "status.json").write_text(json.dumps(out, indent=1))
    print("\nStatus:", "all steps succeeded" if not failed else f"{len(failed)} step(s) failed: {', '.join(failed)}")


if __name__ == "__main__":
    main()
