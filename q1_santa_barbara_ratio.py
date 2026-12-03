"""Research question 1:
How has the ratio of median house value to median income changed in Santa Barbara
from 2015 to 2025, and how affordable is Santa Barbara compared with the rest of California?

Makes two graphs:
  q1_ratio_trend_2015_2025.png        Santa Barbara County vs California and US, plus growth since 2015
  q1_california_county_ranking.png    all 58 California counties ranked by price-to-income ratio

Inputs: acs_data.csv (made by `acs_income_vs_home_value.py counties`), and ACS 5-year
2020-2024 county data downloaded here (cached in ca_counties_2024_5yr.csv).
Run: uv run python q1_santa_barbara_ratio.py
"""
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import pandas as pd
import requests

HERE = Path(__file__).parent
SF = "https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF"
COUNTY_CACHE = HERE / "ca_counties_2024_5yr.csv"

SB, CA, US = "Santa Barbara County", "California", "United States"
BLUE, ORANGE, AQUA, YELLOW, PINK = "#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4"
INK, MUTED, GRID, BAR = "#1f1f1e", "#6b6a64", "#e4e3de", "#c9ccd1"


def style(ax):
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ax.spines.values():
        s.set_color(GRID)
    ax.tick_params(colors=MUTED, labelsize=9)


def trend_chart(df: pd.DataFrame, out: Path):
    df = df.assign(ratio=df.home_value / df.income)
    years = range(int(df.year.min()), int(df.year.max()) + 1)
    by = {p: df[df.place == p].set_index("year").reindex(years) for p in (SB, CA, US)}
    first, last = int(df.year.min()), int(df.year.max())

    fig, (a, b) = plt.subplots(1, 2, figsize=(14, 5.6), gridspec_kw={"wspace": 0.42})

    # Left: the ratio itself
    for p, color, lw in ((SB, BLUE, 2.6), (CA, YELLOW, 2), (US, PINK, 2)):
        d = by[p]
        a.plot(d.index, d.ratio, color=color, lw=lw, marker="o", ms=4, label=p)
        a.annotate(f"{d.ratio[last]:.1f}×", (last, d.ratio[last]), xytext=(7, 0),
                   textcoords="offset points", va="center", fontsize=9, color=INK)
        a.annotate(f"{d.ratio[first]:.1f}×", (first, d.ratio[first]), xytext=(-7, 0),
                   textcoords="offset points", va="center", ha="right", fontsize=9, color=INK)
    style(a)
    a.set_ylim(0, df.ratio.max() * 1.15)
    a.set_xlim(first - 1, last + 1)
    a.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x:.0f}×"))
    a.xaxis.set_major_locator(mticker.MultipleLocator(2))
    a.set_title("Median home value ÷ median household income", loc="left", fontsize=11, color=INK)
    a.legend(frameon=False, fontsize=9, loc="lower right")
    a.axvspan(2019.6, 2020.4, color=GRID, alpha=0.5, lw=0)
    a.text(2020, a.get_ylim()[1] * 0.04, "no 2020\nestimate", ha="center", fontsize=7.5, color=MUTED)

    # Right: what moved - growth since the first year, 2015 = 100
    for p, ls, lw in ((SB, "-", 2.6), (CA, "--", 1.6)):
        d = by[p]
        for col, color, name in (("home_value", ORANGE, "home value"), ("income", BLUE, "income")):
            idx = d[col] / d[col][first] * 100
            short = "Santa Barbara" if p == SB else "California"
            b.plot(d.index, idx, color=color, ls=ls, lw=lw, marker="o" if p == SB else None, ms=4,
                   label=f"{short} {name}")
            if p == SB:
                b.annotate(f"{idx[last]:.0f}", (last, idx[last]), xytext=(7, 0),
                           textcoords="offset points", va="center", fontsize=9, color=INK)
    style(b)
    b.axhline(100, color=MUTED, lw=0.8)
    b.set_xlim(first - 0.5, last + 1)
    b.xaxis.set_major_locator(mticker.MultipleLocator(2))
    b.set_title(f"Growth since {first} ({first} = 100)", loc="left", fontsize=11, color=INK)
    b.legend(frameon=False, fontsize=8.5, loc="upper left")
    b.axvspan(2019.6, 2020.4, color=GRID, alpha=0.5, lw=0)

    fig.suptitle(f"Santa Barbara County price-to-income ratio, {first}–{last}",
                 x=0.01, ha="left", fontsize=14, color=INK)
    fig.text(0.01, 0.01, "Source: U.S. Census Bureau, ACS 1-year estimates, B25077 (median value of "
             "owner-occupied homes) and B19013 (median household income). Nominal dollars. "
             "No standard 1-year estimates were released for 2020.", fontsize=8, color=MUTED)
    fig.subplots_adjust(left=0.06, right=0.97, top=0.85, bottom=0.12)
    fig.savefig(out, dpi=160)
    plt.close(fig)


def fetch_ca_counties() -> pd.DataFrame:
    if COUNTY_CACHE.exists():
        return pd.read_csv(COUNTY_CACHE)

    def table(t):
        text = requests.get(f"{SF}/data/5YRData/acsdt5y2024-{t}.dat", timeout=600).text
        rows = [l.split("|") for l in text.splitlines()]
        d = pd.DataFrame(rows[1:], columns=rows[0])
        d = d[d.GEO_ID.str.startswith("0500000US06") | (d.GEO_ID == "0400000US06")]
        return d.set_index("GEO_ID")[rows[0][1]].astype(float)

    geos = pd.read_csv(f"{SF}/documentation/Geos20245YR.txt", sep="|", dtype=str,
                       usecols=["GEO_ID", "NAME"], encoding="latin-1")
    names = geos.set_index("GEO_ID").NAME.str.replace(", California", "")
    df = pd.DataFrame({"income": table("b19013"), "home_value": table("b25077")})
    df["place"] = names.reindex(df.index)
    df = df.reset_index()
    df.to_csv(COUNTY_CACHE, index=False)
    return df


def ranking_chart(df: pd.DataFrame, out: Path):
    df = df.assign(ratio=df.home_value / df.income)
    state = df[df.GEO_ID == "0400000US06"].ratio.iloc[0]
    c = df[df.GEO_ID != "0400000US06"].sort_values("ratio", ascending=True).reset_index(drop=True)
    n = len(c)
    rank = {p: n - i for i, p in enumerate(c.place)}  # 1 = least affordable
    highlight = {SB: BLUE, "Ventura County": ORANGE, "San Luis Obispo County": AQUA}

    fig, ax = plt.subplots(figsize=(9, 13))
    colors = [highlight.get(p, BAR) for p in c.place]
    ax.barh(range(n), c.ratio, color=colors, height=0.72)
    ax.set_yticks(range(n))
    ax.set_yticklabels([p.replace(" County", "") for p in c.place], fontsize=8)
    ax.tick_params(colors=MUTED, labelsize=8, length=0)
    for t, p in zip(ax.get_yticklabels(), c.place):
        if p in highlight:
            t.set_fontweight("bold")
            t.set_color(INK)
    for i, (p, r) in enumerate(zip(c.place, c.ratio)):
        if p in highlight:
            ax.text(r + 0.15, i, f"{r:.1f}×  (#{rank[p]} of {n})", va="center", fontsize=8.5,
                    color=INK, fontweight="bold")
    ax.axvline(state, color=INK, lw=1, ls="--")
    ax.text(state + 0.1, n - 0.3, f"California overall {state:.1f}×", fontsize=8.5, color=INK, va="bottom")
    ax.set_ylim(-0.8, n + 0.6)
    ax.set_xlim(0, c.ratio.max() * 1.22)
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x:.0f}×"))
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.set_xlabel("Median home value ÷ median household income", fontsize=9, color=MUTED)
    fig.suptitle(f"California counties by price-to-income ratio (ACS 2020–2024)",
                 x=0.02, ha="left", fontsize=13, color=INK)
    fig.text(0.02, 0.955, f"#1 is the least affordable. Santa Barbara ranks #{rank[SB]} of {n}.",
             fontsize=9.5, color=MUTED)
    fig.text(0.02, 0.008, "Source: U.S. Census Bureau, ACS 5-year estimates 2020–2024, B25077 ÷ B19013. "
             "5-year data covers all 58 counties.", fontsize=7.5, color=MUTED)
    fig.subplots_adjust(left=0.2, right=0.97, top=0.94, bottom=0.05)
    fig.savefig(out, dpi=160)
    plt.close(fig)
    return c, rank, state


ZILLOW = "https://files.zillowstatic.com/research/public_csvs/zhvi/{}_zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month.csv"
ZILLOW_CACHE = HERE / "zillow_zhvi_annual.csv"


def fetch_zillow() -> pd.DataFrame:
    """Zillow Home Value Index (typical home value, all homes, smoothed, seasonally
    adjusted), averaged over each calendar year. Free from Zillow Research."""
    if ZILLOW_CACHE.exists():
        return pd.read_csv(ZILLOW_CACHE)
    county = pd.read_csv(ZILLOW.format("County"))
    county = county[(county.State == "CA") & county.RegionName.isin(
        [SB, "Ventura County", "San Luis Obispo County"])]
    state = pd.read_csv(ZILLOW.format("State"))
    state = state[state.RegionName == CA]
    metro = pd.read_csv(ZILLOW.format("Metro"))
    us = metro[metro.RegionName == US]
    rows = []
    for d in (county, state, us):
        months = [c for c in d.columns if c[:2] in ("19", "20")]
        long = d.melt(id_vars="RegionName", value_vars=months, var_name="month", value_name="zhvi")
        long["year"] = long.month.str[:4].astype(int)
        g = long.groupby(["RegionName", "year"]).agg(zhvi=("zhvi", "mean"), months=("zhvi", "count"))
        rows.append(g.reset_index().rename(columns={"RegionName": "place"}))
    df = pd.concat(rows, ignore_index=True)
    df.to_csv(ZILLOW_CACHE, index=False)
    return df


def zillow_chart(acs: pd.DataFrame, zillow: pd.DataFrame, out: Path):
    """Census ratio vs Zillow ratio, same Census income in the denominator."""
    df = acs.merge(zillow[["place", "year", "zhvi"]], on=["place", "year"], how="left")
    df["ratio_census"] = df.home_value / df.income
    df["ratio_zillow"] = df.zhvi / df.income
    years = range(int(df.year.min()), int(df.year.max()) + 1)
    first, last = years[0], years[-1]

    fig, ax = plt.subplots(figsize=(11, 6.2))
    ends = []
    for p, color, short in ((SB, BLUE, "Santa Barbara"), (CA, YELLOW, "California")):
        d = df[df.place == p].set_index("year").reindex(years)
        ax.plot(d.index, d.ratio_zillow, color=color, lw=2.6, ls="--", marker="o", ms=4)
        ax.plot(d.index, d.ratio_census, color=color, lw=2.2, ls="-", marker="o", ms=4)
        ends += [(d.ratio_zillow[last], f"{short}, Zillow  {d.ratio_zillow[last]:.1f}×"),
                 (d.ratio_census[last], f"{short}, Census  {d.ratio_census[last]:.1f}×")]
        for col in ("ratio_zillow", "ratio_census"):
            ax.annotate(f"{d[col][first]:.1f}×", (first, d[col][first]), xytext=(-7, 0),
                        textcoords="offset points", va="center", ha="right", fontsize=9, color=INK)
    # end labels, pushed apart so they don't overlap
    ends.sort()
    gap = df[["ratio_census", "ratio_zillow"]].max().max() * 0.04
    ys = [e[0] for e in ends]
    for i in range(1, len(ys)):
        ys[i] = max(ys[i], ys[i - 1] + gap)
    for (val, text), y in zip(ends, ys):
        ax.annotate(text, (last, val), xytext=(last + 0.25, y), va="center", fontsize=9, color=INK)

    style(ax)
    ax.set_ylim(0, df[["ratio_census", "ratio_zillow"]].max().max() * 1.15)
    ax.set_xlim(first - 1, last + 3.2)
    ax.set_xticks(list(range(first, last + 1, 2)))
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x:.0f}×"))
    ax.set_ylabel("Home value ÷ median household income", fontsize=9, color=MUTED)
    ax.axvspan(2019.6, 2020.4, color=GRID, alpha=0.5, lw=0)
    ax.text(2020, ax.get_ylim()[1] * 0.03, "no 2020\nincome\nestimate", ha="center", fontsize=7.5, color=MUTED)
    handles = [plt.Line2D([], [], color=INK, lw=2, ls="--", label="Zillow typical home value (market price)"),
               plt.Line2D([], [], color=INK, lw=2, ls="-", label="Census median value (owners’ own estimate)"),
               plt.Line2D([], [], color=BLUE, lw=6, label="Santa Barbara County"),
               plt.Line2D([], [], color=YELLOW, lw=6, label="California")]
    ax.legend(handles=handles, frameon=False, fontsize=8.5, loc="lower right", ncol=2)
    fig.suptitle(f"Market prices vs. owners’ estimates: price-to-income ratio, {first}–{last}",
                 x=0.01, ha="left", fontsize=14, color=INK)
    fig.text(0.01, 0.01, "Sources: Zillow Home Value Index (all homes, mid-tier, smoothed, seasonally adjusted; "
             "yearly average of monthly values), Zillow Research.\nU.S. Census Bureau ACS 1-year, B25077 and B19013. "
             "Both ratios divide by the same Census median household income.", fontsize=7.5, color=MUTED)
    fig.subplots_adjust(left=0.07, right=0.98, top=0.9, bottom=0.12)
    fig.savefig(out, dpi=160)
    plt.close(fig)
    return df


if __name__ == "__main__":
    data = pd.read_csv(HERE / "acs_data.csv")
    data = data[data.year >= 2015]  # question 1 asks about 2015-2025
    z = zillow_chart(data, fetch_zillow(), HERE / "q1_zillow_vs_census.png")
    print(z[z.place.isin([SB, CA, US])][["year", "place", "home_value", "zhvi", "income",
                                         "ratio_census", "ratio_zillow"]].round(2).to_string(index=False))
    trend_chart(data, HERE / "q1_ratio_trend_2015_2025.png")
    counties, rank, state = ranking_chart(fetch_ca_counties(), HERE / "q1_california_county_ranking.png")
    print("Saved q1_ratio_trend_2015_2025.png and q1_california_county_ranking.png")
    print(f"California overall: {state:.2f}x;  counties: {len(counties)}")
    top = counties.sort_values("ratio", ascending=False).head(8)
    print(top[["place", "home_value", "income", "ratio"]].round(2).to_string(index=False))
    for p in (SB, "Ventura County", "San Luis Obispo County"):
        r = counties[counties.place == p].iloc[0]
        print(f"{p}: rank {rank[p]}, ratio {r.ratio:.2f}, value {r.home_value:,.0f}, income {r.income:,.0f}")
