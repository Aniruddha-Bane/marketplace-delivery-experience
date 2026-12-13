# Power BI Dashboard

The dashboard is a **Power BI Project** (`.pbip`), generated from code and checked against the Python results.

```
reports/dashboard/powerbi/
├── DeliveryExperience.pbip                ← open this in Power BI Desktop
├── DeliveryExperience.SemanticModel/      model: tables, relationships, 38 DAX measures (TMDL text files)
└── DeliveryExperience.Report/             5 report pages + theme (PBIR JSON files)
```

Screenshots of every page are in [`screenshots/`](screenshots/).

## Open it
1. Build the model data (once, or after re-cleaning). From the project root:
   ```powershell
   python -m src.data.build_powerbi_model
   ```
   This writes 5 CSVs to `data/processed/powerbi/`.
2. Open `reports/dashboard/powerbi/DeliveryExperience.pbip` in Power BI Desktop (free).
3. Click **Refresh** (Home → Refresh) to load the CSVs.

The project points to the data through a parameter called **DataFolder**. If you clone the repo into a different folder, change it in **Transform data → Edit parameters**, or regenerate the project (next section) so it picks up your path.

## Regenerate it
```powershell
python -m src.visualization.build_powerbi_report
```
[`src/visualization/build_powerbi_report.py`](../../src/visualization/build_powerbi_report.py) writes the whole project: Power Query loads, column types, relationships, measures, theme, and every visual's position and formatting. It leaves Power BI's local `.pbi` cache alone. Close Power BI Desktop before regenerating.

## Model (star schema)
| Table | Rows | Role |
|---|---|---|
| fact_orders | 96,203 | one row per delivered order: delivery timings, lateness, review |
| fact_items | 109,872 | one row per order item: category, price, freight |
| dim_seller | 2,926 | seller state, scorecard flag, short ID; plus a `MULTI` row for orders with several sellers |
| dim_date | 602 | continuous purchase-date calendar, marked as the date table |
| dim_state | 27 | Brazilian states with their region |

Relationships are many-to-one and single-direction: `fact_orders` → `dim_seller`, → `dim_date`, → `dim_state` (customer state), and `fact_items` → `fact_orders` (order_id). Date and state filters therefore reach the items too.

## Measures
All measures live in the `_Measures` table ([TMDL source](powerbi/DeliveryExperience.SemanticModel/definition/tables/_Measures.tmdl)). The main ones:

| Measure | Definition |
|---|---|
| Delivered Orders, Late Orders, Late Rate | orders; orders delivered after the estimate; their share |
| Avg Review, Negative Review Rate | mean score of reviewed orders; share of 1–2 star reviews |
| Median Delivery / Promised / Handover / Transit Days | medians of the delivery timings |
| Missed Handover Rate | share of orders where the seller missed the carrier-handover deadline |
| Late With On-time Handover | share of late orders whose seller handed over in time, so the delay was in transit |
| Marketplace Late Rate | late rate of all single-seller orders: a fixed benchmark that ignores filters |
| Excess Late Orders | late orders − orders × benchmark rate |
| Route … / Category … | the same measures, blank for routes under 300 orders and categories under 500 items |
| Review Gap (Late vs On Time) | on-time minus late average review in a state (states with 500+ reviewed and 30+ late reviewed orders) |
| Item Avg Review, Item Late Rate | item-weighted, via `RELATED` to the order |

The handover measures compare with `== FALSE ()`, not `= FALSE ()`. In DAX, `BLANK() = FALSE()` is true, so the looser form counted 185 orders with no handover timestamps as "seller on time" (testing caught this).

## Pages
| Page | What it shows |
|---|---|
| Overview | KPI cards, late rate and average review by month, quarter and region slicers |
| Delivery → Satisfaction | average review and negative-review share by delay bucket; review gap by state |
| Where delays happen | handover vs transit split, routes by excess late orders, promised vs actual delivery time |
| Seller priority | sellers with 30+ orders ranked by excess late orders, plus volume vs late rate |
| Categories | lowest-rated categories, freight ratio vs review, category summary |

## Verification
Checked by querying the model in Power BI Desktop with DAX (no slicers applied) and comparing with `src/analysis/metrics.py`:

| Check | Power BI = Python |
|---|---|
| Delivered orders · late orders | 96,203 · 6,531 |
| On-time rate · average review · negative reviews | 93.2% · 4.16 · 12.8% |
| Median delivery vs promised days · average days late | 10.2 vs 24 · 10.6 |
| Average review by delay bucket | 4.29 · 3.29 · 2.10 · 1.70 |
| Median handover / transit days (on time vs late) | 2.1 / 7.0 vs 3.5 / 26.2 |
| Late orders with on-time handover · late rate if seller missed / on time | 72.3% · 21.1% / 5.4% |
| SP → RJ route | 8,031 orders · 14.3% late · 596 excess late orders |
| Scorecard sellers · excess late orders (above-average / top 20) | 614 · 1,201 / 465 |
| Top seller (4a3ca931) | 1,673 orders · 10.0% late · 53 excess |
| office_furniture | 1,662 items · 3.52 average review · 8.0% late |
| States with a review gap · gap range | 17 · 1.63–2.33 stars |
| Late rate Nov 2017 · Feb 2018 · Mar 2018 · Aug 2018 | 12.4% · 14.1% · 19.0% · 6.2% |

## Note on how this was built
The project files were generated by a Python script rather than built by clicking through Power BI Desktop. Before presenting the dashboard, rebuild one page by hand (load the CSVs, create the relationships, write `Late Rate`, `Excess Late Orders` and `Marketplace Late Rate`, and build the seller table) so you can explain every step in an interview.
