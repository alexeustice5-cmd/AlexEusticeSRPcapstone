# Central Coast Housing Affordability

Home values and household incomes in Santa Barbara, Ventura and San Luis Obispo, compared with California and the United States. Built for SRP 2.

**Website:** https://alexeustice5-cmd.github.io/central-coast-housing/

## Updating the website

Every change saved on GitHub updates the website automatically, usually within a minute or two.

- **Answers:** edit `content/q1.md`, `content/q2.md` and `content/q3.md`. Each question on the website also has an **Edit answer** button that opens its file.
  - Start a line with `- ` for a bullet, put `**double asterisks**` around bold words, and leave a blank line between paragraphs.
- **Questions, status, graphs and captions:** edit `content/page.json`. Status can be `not-started`, `draft` or `done`.
- **Sources and assumptions:** edit `content/notes.md`.

To edit on github.com, open the file, click the pencil icon, make your changes, then click **Commit changes**.

## Updating the data and graphs

Run these on your computer from this folder, then commit and push the changed files:

```bash
export UV_PROJECT_ENVIRONMENT=.venv.nosync
uv run python acs_income_vs_home_value.py counties
uv run python acs_income_vs_home_value.py cities
uv run python affordability_donuts.py counties
uv run python affordability_donuts.py cities
uv run python q1_santa_barbara_ratio.py
uv run python build_site_data.py
```

Delete `acs_data.csv`, `acs_data_cities.csv` or `zillow_zhvi_annual.csv` first to download fresh data. The scripts read a Census API key from `.census_api_key`, which is never uploaded.

## Data

- U.S. Census Bureau, American Community Survey: B19013 (median household income) and B25077 (median home value).
- Zillow Research: Zillow Home Value Index.
