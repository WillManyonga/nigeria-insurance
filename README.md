# Nigeria insurance data

Nigeria's life and non-life insurance market by class, from the National Insurance Commission (NAICOM). Part of a set of country repositories that share one structure with the Kenya data.

**Explorer:** https://claude.ai/artifact/MdzfW5p4g9rtmzYh5rJU2L

**Country profile:** [COUNTRY_PROFILE.md](COUNTRY_PROFILE.md) has the main indicators, premium by class and every insurer's premium for the latest two years, in local currency and US dollars. The explorer's Country profile page shows the same for every year, and `data/processed/country_profile.csv` holds the table. Rebuild with `python tools/country_profile.py`.

**Registered companies:** the explorer lists insurers and reinsurers by year on one page, and brokers and other licensed firms on another, one type at a time. `reference/register.csv` holds the names as printed, with the source; `reference/register_counts.csv` holds the numbers the regulator (or insurers' federation) published; `data/processed/register.csv` is the joined table. The `basis` column says where a name comes from: `register` is a printed list for that year, `filings` or `returns` means the insurer reported figures for the year (used when no list is available, so a licensed company that did not report is missing), and `licence_date` means the year was worked out from the licence date on a later list (so companies that have since closed are missing). Individual agents are counted, not named. Rebuild with `python tools/register.py`.

**Filled gaps (asterisk):** for a year with no published list of a type of company, a company is added when it is on both the last list before the gap and the first list after it. These rows have the basis `filled` and carry an asterisk in the explorer. Gaps longer than two years are left empty; the limit is in `reference/register_options.csv`. A firm that joined or left inside the gap is missing, so the filled number is a minimum. An insurer left off a published list is also added if it reported figures for that year and is in the data before and after. Filled rows are never used to work out who joined or left. No year qualifies so far.

## What is here

NAICOM's ten-year statistical report (2011 to 2020), its 2013 report (used for 2009 and 2010), and its bulletins from 2021 to June 2026: gross and net premium, gross and net claims and total assets, by class of business. There are no figures by insurer.

729 values on standard lines, 0 insurers, 2009 to 2026.

| File | What it is |
|---|---|
| `reference/figures.csv` | Every figure taken from the reports, with file, page and table |
| `data/processed/life_consolidated.xlsx` | Everything for Excel |
| `data/processed/life_annual_by_company.csv` | Per insurer, year and line: premium, claims, ratios, share, rank |
| `data/processed/life_market_by_line.csv` | The market per year and line |
| `data/processed/life_standard.csv.gz` | Every value on standard lines, in local currency and US$ |
| `data/raw/` | The source reports, with links and checksums in `manifest.csv` |
| `validation/` | Checks and coverage |

File names keep the `life_` prefix used in the Kenya repository; the `line` column gives the segment (`nl_` = non-life).

## Read this before using the data

- Source: NAICOM's ten-year report (2011 to 2020), its 2013 report (for 2009 and 2010), year-end bulletins for 2021 to 2025 and half-year bulletins for June 2024, 2025 and 2026.
- NAICOM publishes the market by class of business. It does not publish figures by insurer, so there are no company pages, shares or rankings.
- Life is one figure to 2020. From 2021 it is split into individual life, group life and annuities: 2023 and 2024 as printed, 2021, 2022, 2025 and 2026 worked out from the printed percentage shares.
- 2021 and 2022: net premium is printed gross premium times the printed retention ratio. For 2021, 2022, 2024 and 2025, claims for life and non-life are the printed net loss ratio times net premium, which reproduces NAICOM's printed market total to within 2.1%. These rows say 'derived' in the table column of reference/figures.csv.
- From 2025 the bulletin's 'net premium' row no longer matches its own retention ratios (life: 53% against a printed 94%), but it is the base of the printed loss ratios. It is stored as net earned premium, and net premium is worked out from the retention ratios.
- Claims by class are printed for 2009 to 2020, 2023, June 2025 and June 2026. Net claims are net of reinsurance.
- In the June 2026 net claims table NAICOM prints 181.3bn under life; that is the sum of the non-life classes. Life is 97.8bn, which matches the printed settlement ratio of 94.4%.
- 2023 total assets split oddly: life falls and non-life jumps against 2022 (1,004bn against 1,207bn; 1,669bn against 1,122bn). They are shown as printed.
- The naira lost most of its value in 2023 and 2024, so growth in naira overstates growth in dollars. data/processed has US$ values.
- NAICOM's annual market report for 2021 could not be downloaded; the 2021 figures come from its fourth-quarter bulletin.

## Checks

| Check | Pass |
|---|---|
| Classes add up to the insurer's or market's total | 48 of 48 |

`tools/build_figures.py` also checks every table row against its printed total while reading. The splits check allows 1%.

## Rebuild

```bash
pip install -r requirements.txt
python tools/build_figures.py   # reads data/raw into reference/figures.csv (needs poppler-utils)
./run_all.sh                    # figures.csv to all outputs
python -m pytest -q tests
```

To add a report: put it in `data/raw/`, add its tables to `tools/build_figures.py`, and run the three commands. Figures are the regulator's; check them against the source page before relying on one.
