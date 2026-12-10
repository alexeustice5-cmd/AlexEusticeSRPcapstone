# Central Coast Housing Affordability

Home values and household incomes in Santa Barbara, Ventura and San Luis Obispo, compared with California and the United States. Built for SRP 2.

**Website:** https://alexeustice5-cmd.github.io/AlexEusticeSRPcapstone/

**Mobile app:** https://alexeustice5-cmd.github.io/AlexEusticeSRPcapstone/app.html (open it on a phone and choose Add to Home Screen to install). It reads the same data files as the website, so it updates automatically too.

## Updating the website

Every change saved on GitHub updates the website automatically, usually within a minute or two.

- **Answers:** edit `content/q1.md`, `content/q2.md` and `content/q3.md`. Each question on the website also has an **Edit answer** button that opens its file.
  - Start a line with `- ` for a bullet, put `**double asterisks**` around bold words, and leave a blank line between paragraphs.
- **Questions, status, graphs and captions:** edit `content/page.json`. Put your name in `"author"` to show it under the title and in the suggested citation. Status can be `not-started`, `draft` or `done`.
- **Sources and methods:** edit `content/notes.md`.

To edit on github.com, open the file, click the pencil icon, make your changes, then click **Commit changes**.

## Updating the data and graphs

**Automatic:** on the 1st and 15th of every month, GitHub runs `update_data.py` (see `.github/workflows/update-data.yml`). It adds any newly released Census years, refreshes Zillow, mortgage rates and inflation, redraws every graph and commits the result, which republishes the website. To run it right away, open the repository's **Actions** tab, choose **Update data**, then **Run workflow**.

It runs on its own: if one data source fails, the rest still update, the website keeps the last good numbers for the broken source, and GitHub opens an issue titled *Automatic data update needs attention* (which emails you). The issue closes itself once an update succeeds. `data/status.json` records what each run did, and the website shows its date.

In `content/page.json`, write `{census_year}`, `{city_year}`, `{map_years}` or `{zillow_month}` in any caption or text and the website fills in the newest year, so captions never go out of date.

**On your computer:** `uv run python update_data.py` does the same thing; then commit and push.

To rebuild everything from scratch instead, run these from this folder, then commit and push the changed files:

```bash
export UV_PROJECT_ENVIRONMENT=.venv.nosync
uv run python acs_income_vs_home_value.py counties
uv run python acs_income_vs_home_value.py cities
uv run python affordability_donuts.py counties
uv run python affordability_donuts.py cities
uv run python q1_santa_barbara_ratio.py
uv run python fetch_extra_data.py
uv run python update_data.py
```

To start over, delete `acs_data.csv`, `acs_data_cities.csv`, `zillow_zhvi_annual.csv`, `extra_acs.csv`, `rates_cpi.csv` or `zillow_zhvi_monthly.csv` first to download fresh data. The scripts read a Census API key from `.census_api_key`, which is never uploaded.

## Data

- U.S. Census Bureau, American Community Survey: B19013 (median household income) and B25077 (median home value).
- Census ACS B25064 (median gross rent) and B19001 (households by income bracket).
- Zillow Research: Zillow Home Value Index, yearly and monthly.
- FRED: Freddie Mac 30-year mortgage rate (MORTGAGE30US) and CPI-U (CPIAUCSL).
- Census cartographic boundary files for the California county map.

## Website sections

Overview with key findings, Compare places (stacked income, home value, price-to-income and mortgage rate), Home values by month, California county map, Rent or buy, Who can afford, Year by year (slider), Affordability calculator, the three research questions, supporting graphs, and Sources and methods. Every chart has PNG and CSV download buttons, the top bar switches between nominal and inflation-adjusted dollars, and **Print / PDF** gives a clean printable version.
