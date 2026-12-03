"""ACS median household income vs. median home value.

Two versions (pick with a command-line argument):
  counties (default): Santa Barbara, Ventura, SLO counties + CA + US, ACS 1-year
  cities:             Santa Barbara, Ventura, San Luis Obispo cities + CA + US, ACS 5-year
                      (SLO city is under 65k people, so it has no 1-year estimates)
  B19013_001E  median household income (past 12 months, nominal dollars)
  B25077_001E  median value of owner-occupied housing units (nominal dollars)
Note: the Census did not release standard 2020 1-year estimates, so 2020 is a gap.

Usage:
  export CENSUS_API_KEY=...   # free at https://api.census.gov/data/key_signup.html
  uv run python acs_income_vs_home_value.py [counties|cities]
Data is cached to acs_data.csv / acs_data_cities.csv; delete to re-download.
"""
import os
import sys
import time
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import pandas as pd
import requests

HERE = Path(__file__).parent
MODE = sys.argv[1] if len(sys.argv) > 1 else "counties"
VARS = {"B19013_001E": "income", "B25077_001E": "home_value"}

# label: (API "for" clause, API "in" clause, summary-file GEO_ID)
GEO_SETS = {
    "counties": {
        "Santa Barbara County": ("county:083", "state:06", "0500000US06083"),
        "Ventura County": ("county:111", "state:06", "0500000US06111"),
        "San Luis Obispo County": ("county:079", "state:06", "0500000US06079"),
    },
    "cities": {
        "Santa Barbara (city)": ("place:69070", "state:06", "1600000US0669070"),
        "Ventura (city)": ("place:65042", "state:06", "1600000US0665042"),
        "San Luis Obispo (city)": ("place:68154", "state:06", "1600000US0668154"),
    },
}
BENCHMARKS = {"California": ("state:06", None, "0400000US06"),
              "United States": ("us:1", None, "0100000US")}
GEOS = {**GEO_SETS[MODE], **BENCHMARKS}
PLACES = [(label, f, i) for label, (f, i, _) in GEOS.items()]
GEO_IDS = {g: label for label, (_, _, g) in GEOS.items()}

if MODE == "cities":
    SURVEY, SF_DIR, SF_PREFIX = "acs5", "5YRData", "acsdt5y"
    SURVEY_LABEL = "ACS 5-year"
    YEAR_NOTE = "Each year is a 5-year average (e.g. 2024 = 2020-2024)."
    YEARS = list(range(2010, 2026))
    CACHE, SUFFIX = HERE / "acs_data_cities.csv", "_cities"
else:
    SURVEY, SF_DIR, SF_PREFIX = "acs1", "1YRData", "acsdt1y"
    SURVEY_LABEL = "ACS 1-year"
    YEAR_NOTE = "2020 1-year estimates not released."
    YEARS = [y for y in range(2010, 2026) if y != 2020]
    CACHE, SUFFIX = HERE / "acs_data.csv", "_counties"

PALETTE = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4"]
COLORS = dict(zip(GEOS, PALETTE))  # fixed categorical order, follows the place
INCOME_COLOR, VALUE_COLOR = "#2a78d6", "#eb6834"
INK, MUTED, GRID = "#1f1f1e", "#6b6a64", "#e4e3de"


def fetch(key: str) -> pd.DataFrame:
    rows = []
    for year in YEARS:
        url = f"https://api.census.gov/data/{year}/acs/{SURVEY}"
        for label, geo_for, geo_in in PLACES:
            params = {"get": ",".join(VARS), "for": geo_for, "key": key}
            if geo_in:
                params["in"] = geo_in
            # A new key can be rejected for a while as it reaches every Census
            # server, so retry "invalid key" redirects; skip years that don't exist.
            for attempt in range(10):
                r = requests.get(url, params=params, timeout=30, allow_redirects=False)
                if not (r.status_code == 302 and "invalid_key" in r.headers.get("Location", "")):
                    break
                time.sleep(15)
            if r.status_code != 200 or not r.text.startswith("["):
                print(f"  skip {year} {label}: HTTP {r.status_code}")
                continue
            header, values = r.json()[0], r.json()[1]
            rec = dict(zip(header, values))
            rows.append({"year": year, "place": label,
                         **{name: float(rec[v]) for v, name in VARS.items()}})
        print(f"{year}: done")
    df = pd.DataFrame(rows)
    df.to_csv(CACHE, index=False)
    return df


SF_ROOT = "https://www2.census.gov/programs-surveys/acs/summary_file"


def get_zip(url: str, tries: int = 3) -> bytes | None:
    """Download a zip, retrying a few times; None if the server keeps refusing it."""
    import time
    for i in range(tries):
        r = requests.get(url, timeout=600)
        if r.content[:2] == b"PK":
            return r.content
        time.sleep(5 * (i + 1))
    return None


_WHOLE_STATE = {}


def seq_efile(year: int, folder: str, st: str, seq: str):
    """Open the estimate file for one sequence. If the small per-sequence zip is
    refused (the Census firewall blocks a few), use the whole-state zip instead."""
    import io, zipfile
    url = f"{SF_ROOT}/{year}/data/1_year_seq_by_state/{folder}/{year}1{st}{seq}000.zip"
    content = get_zip(url)
    if content is None:
        key = (year, folder)
        if key not in _WHOLE_STATE:
            print(f"  {year} {folder}: small file refused, downloading whole-state file")
            whole = f"{SF_ROOT}/{year}/data/1_year_by_state/{folder}_All_Geographies.zip"
            _WHOLE_STATE[key] = get_zip(whole)
            if _WHOLE_STATE[key] is None:
                raise RuntimeError(f"Census server refused {url} and {whole}; try again later")
        content = _WHOLE_STATE[key]
    z = zipfile.ZipFile(io.BytesIO(content))
    name = next(n for n in z.namelist() if n.split("/")[-1] == f"e{year}1{st}{seq}000.txt")
    return z.open(name)


def fetch_seq_year(year: int) -> pd.DataFrame:
    """1-year data for 2015-2019 from the older 'sequence' summary files (no key needed).

    Each table lives in a numbered sequence file at a fixed column; a lookup file
    says where, and a geography file maps each place to a row number (LOGRECNO).
    """
    import io, zipfile
    lookup = pd.read_csv(f"{SF_ROOT}/{year}/documentation/user_tools/ACS_1yr_Seq_Table_Number_Lookup.txt",
                         dtype=str, encoding="latin-1")
    lookup.columns = [c.strip() for c in lookup.columns]
    where = {}
    for table, name in (("B19013", "income"), ("B25077", "home_value")):
        row = lookup[(lookup["Table ID"] == table) & lookup["Start Position"].notna()].iloc[0]
        where[name] = (row["Sequence Number"].zfill(4), int(row["Start Position"]) - 1)

    rows = []
    for folder, st in (("California", "ca"), ("UnitedStates", "us")):
        url = f"{SF_ROOT}/{year}/data/1_year_seq_by_state/{folder}"
        geo = pd.read_csv(f"{url}/g{year}1{st}.csv", header=None, dtype=str, encoding="latin-1")
        old_ids = {g[:5] + g[7:]: label for g, label in GEO_IDS.items()}  # 0500000US06083 -> 05000US06083
        geo_col = next(c for c in geo.columns if geo[c].isin(old_ids).any())
        geo = geo[geo[geo_col].isin(old_ids)]
        logrec = dict(zip(geo[4].astype(int), geo[geo_col].map(old_ids)))
        values = {}
        for name, (seq, col) in where.items():
            e = pd.read_csv(seq_efile(year, folder, st, seq), header=None, dtype=str, encoding="latin-1")
            e = e[e[5].astype(int).isin(logrec)]
            for _, r in e.iterrows():
                values.setdefault(logrec[int(r[5])], {})[name] = float(r[col])
        rows += [{"year": year, "place": p, **v} for p, v in values.items()]
    return pd.DataFrame(rows)


def fetch_keyless() -> pd.DataFrame:
    """No-key fallback: table-based summary files (2021+) plus, for counties,
    the older sequence files (2015-2019)."""
    base = ("https://www2.census.gov/programs-surveys/acs/summary_file/{y}/table-based-SF/data/"
            f"{SF_DIR}/{SF_PREFIX}" "{y}-{t}.dat")
    frames = []
    if MODE == "counties":
        for year in [y for y in YEARS if 2015 <= y <= 2019]:
            frames.append(fetch_seq_year(year))
            print(f"{year}: done")
    for year in [y for y in YEARS if y >= 2021]:
        parts = []
        for table, name in (("b19013", "income"), ("b25077", "home_value")):
            r = requests.get(base.format(y=year, t=table), timeout=180)
            if r.status_code != 200:
                print(f"  skip {year} {table}: HTTP {r.status_code}")
                break
            lines = [l.split("|") for l in r.text.splitlines()]
            cols = lines[0]
            t = pd.DataFrame(lines[1:], columns=cols)
            t = t[t.GEO_ID.isin(GEO_IDS)]
            parts.append(t.set_index("GEO_ID")[cols[1]].astype(float).rename(name))
        else:
            d = pd.concat(parts, axis=1).reset_index()
            d["place"] = d.GEO_ID.map(GEO_IDS)
            d["year"] = year
            frames.append(d[["year", "place", "income", "home_value"]])
            print(f"{year}: done")
    df = pd.concat(frames, ignore_index=True)
    df.to_csv(CACHE, index=False)
    return df


def load() -> pd.DataFrame:
    if CACHE.exists():
        return pd.read_csv(CACHE)
    key = os.environ.get("CENSUS_API_KEY")
    key_file = HERE / ".census_api_key"
    if not key and key_file.exists():
        key = key_file.read_text().strip()
    if not key:
        print("No CENSUS_API_KEY set: using keyless summary files (2021+ only).")
        return fetch_keyless()
    return fetch(key)


def style(ax):
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for s in ("top",):
        ax.spines[s].set_visible(False)
    for s in ax.spines.values():
        s.set_color(GRID)
    ax.tick_params(colors=MUTED, labelsize=8)


def dollars_k(x, _):
    return f"${x/1000:,.0f}k" if x < 1e6 else f"${x/1e6:,.1f}M"


def chart_dual_axis(df: pd.DataFrame, out: Path):
    """Graph 1: income (left axis) and home value (right axis), one panel per place."""
    fig, axes = plt.subplots(1, len(PLACES), figsize=(17, 4.6), sharex=True)
    inc_max = df["income"].max() * 1.08
    val_max = df["home_value"].max() * 1.08
    for ax, (label, *_ ) in zip(axes, PLACES):
        d = df[df.place == label].set_index("year").reindex(range(int(df.year.min()), int(df.year.max()) + 1))
        ax2 = ax.twinx()
        ax.plot(d.index, d.income, color=INCOME_COLOR, lw=2, marker="o", ms=3)
        ax2.plot(d.index, d.home_value, color=VALUE_COLOR, lw=2, marker="o", ms=3)
        # Both axes get the same number of ticks so their gridlines coincide.
        inc_step, val_step = 25_000, 200_000
        n = int(max(-(-inc_max // inc_step), -(-val_max // val_step)))
        ax.set_ylim(0, n * inc_step)
        ax2.set_ylim(0, n * val_step)
        ax.yaxis.set_major_locator(mticker.MultipleLocator(inc_step))
        ax2.yaxis.set_major_locator(mticker.MultipleLocator(val_step))
        for a in (ax, ax2):
            style(a)
            a.yaxis.set_major_formatter(mticker.FuncFormatter(dollars_k))
        ax2.grid(False)
        ax.tick_params(axis="y", labelcolor=INCOME_COLOR)
        ax2.tick_params(axis="y", labelcolor=VALUE_COLOR)
        ax.set_title(label, fontsize=10, color=INK, loc="left")
        ax.xaxis.set_major_locator(mticker.MultipleLocator(4 if df.year.nunique() > 8 else 1))
    axes[0].set_ylabel("Median household income", color=INCOME_COLOR, fontsize=9)
    fig.text(0.995, 0.5, "Median home value", color=VALUE_COLOR, fontsize=9,
             rotation=270, va="center", ha="right")
    fig.suptitle(f"Median household income vs. median home value ({SURVEY_LABEL}, nominal $)",
                 x=0.01, ha="left", fontsize=13, color=INK)
    fig.text(0.01, 0.005, f"Source: U.S. Census Bureau, {SURVEY_LABEL}, B19013 & B25077. "
             f"{YEAR_NOTE} Same axis scales in every panel.",
             fontsize=8, color=MUTED)
    handles = [plt.Line2D([], [], color=INCOME_COLOR, lw=2, label="Median household income (left)"),
               plt.Line2D([], [], color=VALUE_COLOR, lw=2, label="Median home value (right)")]
    fig.legend(handles=handles, loc="upper right", ncol=2, frameon=False, fontsize=9,
               bbox_to_anchor=(0.99, 0.99))
    fig.tight_layout(rect=(0, 0.03, 0.985, 0.93))
    fig.savefig(out, dpi=160)
    plt.close(fig)


def chart_ratio(df: pd.DataFrame, out: Path):
    """Graph 2: median home value / median household income, one line per place."""
    df = df.assign(ratio=df.home_value / df.income)
    fig, ax = plt.subplots(figsize=(10, 5.8))
    full = range(int(df.year.min()), int(df.year.max()) + 1)
    ends = []
    for label, *_ in PLACES:
        d = df[df.place == label].set_index("year").reindex(full)
        ax.plot(d.index, d.ratio, color=COLORS[label], lw=2, marker="o", ms=3.5, label=label)
        last = d.ratio.dropna()
        ends.append([last.iloc[-1], last.index[-1], label])
    # End labels: push apart so none overlap (min gap in ratio units).
    ends.sort()
    gap = df.ratio.max() * 0.035
    ys = [e[0] for e in ends]
    for i in range(1, len(ys)):
        ys[i] = max(ys[i], ys[i - 1] + gap)
    for (val, yr, label), y in zip(ends, ys):
        ax.annotate(f"{label}  {val:.1f}×", (yr, val), xytext=(yr + 0.08, y),
                    va="center", fontsize=8.5, color=INK)
    style(ax)
    ax.set_ylim(0, df.ratio.max() * 1.1)
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x:.0f}×"))
    ax.set_ylabel("Median home value ÷ median household income", fontsize=9, color=MUTED)
    ax.set_xlim(df.year.min() - 0.3, df.year.max() + 1.6)
    yrs = sorted(df.year.unique())
    ax.xaxis.set_major_locator(mticker.FixedLocator(yrs) if len(yrs) <= 8 else mticker.MultipleLocator(2))
    ax.legend(frameon=False, fontsize=8.5, loc="lower right")
    ax.set_title(f"Home price-to-income ratio ({SURVEY_LABEL})", loc="left", fontsize=13, color=INK)
    fig.text(0.01, 0.01, f"Source: U.S. Census Bureau, {SURVEY_LABEL}, B25077 ÷ B19013. {YEAR_NOTE}", fontsize=8, color=MUTED)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(out, dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    data = load()
    print(data.pivot(index="year", columns="place", values="home_value").tail(3))
    chart_dual_axis(data, HERE / f"income_and_home_value_by_year{SUFFIX}.png")
    chart_ratio(data, HERE / f"price_to_income_ratio{SUFFIX}.png")
    print(f"Saved income_and_home_value_by_year{SUFFIX}.png and price_to_income_ratio{SUFFIX}.png")
