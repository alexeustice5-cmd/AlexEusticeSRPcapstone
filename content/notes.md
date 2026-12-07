### Data sources

- **Median household income:** U.S. Census Bureau, American Community Survey (ACS), table B19013. [data.census.gov](https://data.census.gov/table/ACSDT1Y2024.B19013)
- **Median home value:** ACS table B25077, the median value of owner-occupied homes as estimated by the owners themselves.
- **Median rent:** ACS table B25064, median gross rent (contract rent plus utilities) for renter-occupied homes.
- **Households by income:** ACS table B19001, the number of households in 16 income brackets, from under $10,000 to $200,000 and up.
- **Typical home value (Zillow):** the Zillow Home Value Index for all homes, middle price tier, smoothed and seasonally adjusted. [Zillow Research data](https://www.zillow.com/research/data/)
- **Mortgage rates:** Freddie Mac Primary Mortgage Market Survey, 30-year fixed rate, U.S. weekly average. [FRED series MORTGAGE30US](https://fred.stlouisfed.org/series/MORTGAGE30US)
- **Inflation:** Bureau of Labor Statistics Consumer Price Index for All Urban Consumers (CPI-U). [FRED series CPIAUCSL](https://fred.stlouisfed.org/series/CPIAUCSL)
- **County outlines:** Census Bureau cartographic boundary files, 2023, 1:20 million scale.

### Which survey for which place

- Counties, California and the United States use **ACS 1-year estimates for 2010–2025**. The Census released no standard 1-year estimates for 2020 because of the pandemic, so 2020 is a gap.
- The three cities use **ACS 5-year estimates for 2010–2024**, because San Luis Obispo city has fewer than 65,000 people. A 5-year “2024” value averages 2020–2024, so city lines move more slowly than county lines.
- The California map and county ranking use 2020–2024 5-year estimates, which cover all 58 counties.

### How the measures are calculated

- **Price-to-income ratio:** median home value ÷ median household income. The Zillow version divides Zillow’s yearly average value by the same Census income.
- **Monthly cost of owning:** principal and interest on a 30-year fixed loan with 20% down at that year’s average mortgage rate, plus property tax (1.1% of value per year in California, 0.9% nationally) and insurance (0.35% per year). No HOA fees or mortgage insurance.
- **Calculator maintenance and depreciation:** maintenance defaults to 1% of the price per year, a common rule of thumb. Depreciation defaults to 0.6% of the price per year: buildings lose roughly 2% of their value a year, and on the Central Coast the building is often only about 30% of the price, with the rest being land, which doesn't wear out. Both are added to the full cost of owning, but the 28% check uses only the payment (loan, tax, insurance, mortgage insurance, HOA), as lenders do. **Appreciation** (yearly home price growth) is subtracted to give a net cost of owning; the place buttons fill it in with that county's average Zillow growth over the last 10 years. It is a gain on paper only until the home is sold, and past growth doesn't guarantee future growth.
- **Who can afford the median home:** a household can afford it if the monthly cost is no more than 28% of its gross income, a common lender guideline. The share of households above that income is read from the income brackets, assuming incomes are spread evenly within each bracket. Above $200,000, the share is estimated with a Pareto curve fitted to the $150,000–$200,000 and $200,000+ brackets.
- **Inflation-adjusted dollars:** the “2025 $” switch multiplies each year’s dollars by the 2025 CPI-U average ÷ that year’s average. Ratios and shares don’t change. The 2025 average uses 11 months, because October 2025 CPI data was never published.
- **Monthly Zillow values** are shown as published. Yearly Zillow figures are the average of the 12 months.
- **The current year** (for example 2026) is shown only where data exists: Zillow's average for the months published so far, and the mortgage rate so far. Census figures for a year come out the following September (1-year) and December (5-year), so income-based measures end one year earlier.

### Limits to keep in mind

- Every ACS figure is a survey estimate with a margin of error. Single-county 1-year figures can move by several thousand dollars from sampling alone.
- Census home values are owners’ own estimates and lag the market; Zillow values follow sales more closely. In Santa Barbara County, Zillow ran 7–18% above the Census figure in 2021–2025, while before 2020 the two were usually within about 7%.
- San Luis Obispo city’s income likely understates working households, because Cal Poly students living off campus count as low-income households.
- The affordability share counts income only. It ignores savings for the down payment, debts and credit, so the true share of households who could buy is lower.
- Median rent covers all rented homes, which are often smaller than owned homes, so the rent-versus-own comparison is not like-for-like.

### Automatic updates

On the 1st and 15th of every month, an automatic job on GitHub runs `update_data.py`. It adds any new Census years, refreshes Zillow values, mortgage rates and inflation, redraws every graph and updates this website. New Census years appear within about two weeks of their release.

### Reproducing the numbers

All data downloads and calculations are Python scripts in the [project repository](https://github.com/alexeustice5-cmd/AlexEusticeSRPcapstone). The README lists the commands to refresh everything. Every chart on this page also has **PNG** and **CSV** buttons to download the image and the exact numbers behind it.
