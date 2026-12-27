# What a devaluation costs an importer

**Built by Fahmy Waleed** · [LinkedIn](https://www.linkedin.com/in/fahmy-waleed/) · [GitHub](https://github.com/Fahm12)

An importer does not ask what the exchange rate is. They ask what next month's purchases will cost in pounds. Those are different questions, because the dollar bill does not sit still when the pound falls: volumes drop, orders are deferred, the mix shifts. This measures the gap between the two on Egypt's own monthly trade.

Data: 48 months, July 2021 to June 2025, during which the official rate went from **15.7 to 50.0 EGP per dollar**.

## The number

Four months in that window saw the pound fall more than 8% against the dollar in a single month: April 2022, November 2022, January 2023, March 2024. Twelve months after those months, on average:

- the **dollar import bill fell 12%**
- the **pound import bill rose 32%**

And in the month-by-month regression, a 1% fall in the pound moves the dollar bill by **+0.105** (standard error 0.298), which is to say not measurably at all. Since the pound bill is the dollar bill times the rate, that leaves the pound bill rising **1.1% for every 1% the pound falls**. The baseline for comparison is the mechanical one: if the dollar bill never moved, the pound bill would rise exactly 1.0 for 1.0.

`python -m src.build` prints all of it, `reports/metrics.json` holds the numbers with their standard errors, and 8 tests cover the identity, the series, the estimator and the episode logic.

Demo: https://fahm12.github.io/egypt-import-bill/

## What this is not

**It is not a pass-through study of import prices.** That was the first plan and the data does not allow it:

- The World Bank's import price index for Egypt (NE.IMP.GNFS.XN) stops in 2011.
- UN Comtrade reports no net weight for Egypt's imports, monthly or annual, and none for China's exports to Egypt either, so value per tonne cannot be computed.
- The current-to-constant-price ratio in the national accounts is not a usable deflator here: it falls 38% in 2017 while the pound falls 57%, which is not a price movement.

So this measures the **bill**, not the unit price. Value in dollars, value in pounds, and the difference between how the two behave. That is the number an importer's budget actually depends on.

Three more limits, stated rather than buried:

- **Four events, and their windows overlap.** November 2022, January 2023 and March 2024 sit inside each other's twelve-month windows, so the average path is a summary of a messy period, not four independent experiments.
- **The official rate understates the pound.** In 2022 to 2024 a parallel market traded well above it. Using the official rate makes the pound bill look smaller than what importers actually paid.
- **Monthly totals, not a fixed basket.** The dollar bill falls partly because volumes fall, and this cannot separate "bought less" from "bought cheaper".

## Data

Not redistributed here; both sources are free and key-less, and `src/fetch.py` downloads them:

- EGP per USD, monthly period average: World Bank Global Economic Monitor, indicator `DPANUSLCU`, source 15.
- Egypt's monthly imports, total value in USD: UN Comtrade, reporter 818, HS, `cmdCode=TOTAL`, flow M, partner 0. Comtrade's public endpoint allows one period per request, so the fetch caches a file per month.

`data/egypt_imports_monthly.csv` is the derived table the analysis runs on.

## Reproduce

```bash
python -m src.fetch fx
python -m src.fetch trade 2021-07 2025-06   # about 8 seconds per month, cached
python -m src.build
```
