"""Monthly cost of buying the median home, as a donut per place
(styled after a home-affordability calculator's payment-breakdown chart).

Reads acs_data.csv (made by acs_income_vs_home_value.py) and uses the latest year.
All loan/tax/insurance numbers below are ASSUMPTIONS - edit them here.
"""
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

HERE = Path(__file__).parent

# ---- Assumptions (edit these) -------------------------------------------
RATE = 0.065          # 30-year fixed mortgage rate
YEARS = 30
DOWN = 0.20           # down payment share (20% -> no PMI)
MAX_HOUSING_SHARE = 0.28   # lender rule of thumb: housing <= 28% of gross income
INSURANCE_RATE = 0.0035    # annual homeowners insurance, share of home value
CA_TAX, US_TAX = 0.011, 0.009   # effective annual property tax rate
# --------------------------------------------------------------------------

MODE = sys.argv[1] if len(sys.argv) > 1 else "counties"
if MODE == "cities":
    PLACES = ["Santa Barbara (city)", "Ventura (city)", "San Luis Obispo (city)",
              "California", "United States"]
    DATA, SUFFIX, SURVEY_LABEL = "acs_data_cities.csv", "_cities", "ACS 5-year"
else:
    PLACES = ["Santa Barbara County", "Ventura County", "San Luis Obispo County",
              "California", "United States"]
    DATA, SUFFIX, SURVEY_LABEL = "acs_data.csv", "_counties", "ACS 1-year"
PROPERTY_TAX = {p: (US_TAX if p == "United States" else CA_TAX) for p in PLACES}
PARTS = [("Principal & interest", "#2a78d6"),
         ("Property tax", "#eb6834"),
         ("Insurance", "#1baf7a")]
INK, MUTED, SURFACE = "#1f1f1e", "#6b6a64", "#ffffff"


def pi_factor(rate=RATE, years=YEARS):
    """Monthly principal & interest per $1 borrowed."""
    r, n = rate / 12, years * 12
    return r / (1 - (1 + r) ** -n)


def breakdown(value, place):
    loan = value * (1 - DOWN)
    return [loan * pi_factor(),
            value * PROPERTY_TAX[place] / 12,
            value * INSURANCE_RATE / 12]


def affordable_price(income, place):
    """Highest home price whose monthly cost fits in MAX_HOUSING_SHARE of income."""
    budget = income * MAX_HOUSING_SHARE / 12
    cost_per_dollar = (1 - DOWN) * pi_factor() + (PROPERTY_TAX[place] + INSURANCE_RATE) / 12
    return budget / cost_per_dollar


def main():
    df = pd.read_csv(HERE / DATA)
    year = int(df.year.max())
    df = df[df.year == year].set_index("place")

    fig, axes = plt.subplots(1, len(PLACES), figsize=(17, 6.2))
    fig.patch.set_facecolor(SURFACE)
    for ax, place in zip(axes, PLACES):
        value, income = df.loc[place, "home_value"], df.loc[place, "income"]
        parts = breakdown(value, place)
        total = sum(parts)
        share = total / (income / 12)

        ax.pie(parts, colors=[c for _, c in PARTS], startangle=90, counterclock=False,
               wedgeprops=dict(width=0.32, edgecolor=SURFACE, linewidth=2))
        ax.text(0, 0.08, f"${total:,.0f}", ha="center", va="center",
                fontsize=17, color=INK, weight="bold")
        ax.text(0, -0.16, "/ month", ha="center", va="center", fontsize=10, color=MUTED)
        ax.set_title(place, fontsize=11, color=INK, pad=6)

        afford = affordable_price(income, place)
        lines = [
            ("Median home value", f"${value:,.0f}"),
            ("Down payment (20%)", f"${value * DOWN:,.0f}"),
            ("Median household income", f"${income:,.0f}"),
            ("Payment as % of income", f"{share:.0%}"),
            ("Affordable price at 28%", f"${afford:,.0f}"),
        ]
        for i, (k, v) in enumerate(lines):
            y = -1.32 - i * 0.2
            bold = i in (3, 4)
            ax.text(-1.25, y, k, fontsize=8.5, color=MUTED, ha="left", va="center")
            ax.text(1.25, y, v, fontsize=8.5, color=INK, ha="right", va="center",
                    weight="bold" if bold else "normal")
        ax.set_xlim(-1.3, 1.3)
        ax.set_ylim(-2.35, 1.1)
        ax.set_aspect("equal")

    handles = [plt.Line2D([], [], color=c, lw=8, label=l) for l, c in PARTS]
    fig.legend(handles=handles, loc="upper right", ncol=3, frameon=False, fontsize=9.5,
               bbox_to_anchor=(0.99, 0.985))
    fig.suptitle(f"Monthly cost of buying the median home ({year})",
                 x=0.01, ha="left", fontsize=14, color=INK)
    fig.text(0.01, 0.015,
             f"Assumptions: {RATE:.1%} 30-yr fixed, {DOWN:.0%} down (no PMI), "
             f"property tax 1.1% CA / 0.9% US, insurance {INSURANCE_RATE:.2%} of value per year; "
             "no HOA. Affordable price = highest price whose payment is 28% of median income. "
             f"Source: {SURVEY_LABEL} {year}, B25077 & B19013.",
             fontsize=8, color=MUTED)
    fig.tight_layout(rect=(0, 0.04, 1, 0.93))
    out = HERE / f"monthly_cost_of_median_home{SUFFIX}.png"
    fig.savefig(out, dpi=160, facecolor=SURFACE)
    print("Saved", out.name)


if __name__ == "__main__":
    main()
