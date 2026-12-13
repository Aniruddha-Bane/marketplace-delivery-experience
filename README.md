# Marketplace Delivery Experience: why late deliveries cost stars, and where to fix them

**Stakeholder:** Head of Marketplace Operations · **Question:** How much does late delivery hurt customer satisfaction, and which routes, sellers and promises should operations fix first? · **Tools:** Python (pandas) · PostgreSQL · Excel · Power BI

![Delay vs review](reports/figures/02_delay_vs_review.png)

## 1. Business problem
Olist connects thousands of small Brazilian sellers to large marketplaces. The seller ships the parcel, a carrier delivers it, and the customer reviews the whole experience. Operations needs to know how much lateness damages reviews, which part of the chain causes it, and where a limited team should act first.

## 2. Key findings
Scope: 96,203 delivered orders, Jan 2017 – Aug 2018. On-time rate 93.2%; average review 4.16★.
1. **Lateness drives 1★ reviews, and the effect grows with the delay.** On time: 4.29★ (9% negative). 1–3 days late: 3.29★ (32%). 8+ days late: 1.70★ (79%). The gap holds inside all 17 states with enough data. [chart](reports/figures/02_delay_vs_review.png)
2. **72% of late orders are carrier-stage delays.** Late orders spend a median 26.2 days in transit, against 7.0 for on-time orders. When a seller misses the handover deadline, the order is 3.9× more likely to be late. [chart](reports/figures/04_stage_split.png)
3. **One route, SP → RJ, produces 17.6% of all late orders** (8,031 orders, 14.3% late). [chart](reports/figures/07_problem_routes.png)
4. **Late spikes are tied to peaks:** Black Friday 2017 (12.4%) and Feb–Mar 2018 (14–19%), which together hold 35% of all late orders. [chart](reports/figures/01_late_rate_and_reviews.png)
5. **Promises are shrinking faster than delivery times.** The safety buffer fell from ~13 days to 7 by Aug 2018. [chart](reports/figures/05_promised_vs_actual.png)
6. **20 sellers account for 39% of above-average excess late orders.** [scorecard](reports/seller_scorecard.xlsx)

All 7 insights: [findings.md](docs/findings.md)

## 3. Recommendations
1. Fix the SP → RJ lane with the carrier. *Illustration:* bringing it to the average rate would mean ~600 fewer late orders (~9% of all late orders).
2. Set delivery promises per route from historical transit times, instead of shrinking them nationally.
3. Add buffer and carrier capacity before peak periods.
4. Coach the top-20 priority sellers, using the "missed handover" flag to separate process problems from route problems.

Details, assumptions and what the data can't prove: [recommendations.md](docs/recommendations.md)

## 4. Dataset
| Item | Detail |
|---|---|
| Source | [Brazilian E-Commerce Public Dataset by Olist (Kaggle)](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) |
| Licence | CC BY-NC-SA 4.0 |
| Size | 9 tables; 99,441 orders, 112,650 items, 99,224 reviews, 3,095 sellers; Sep 2016 – Oct 2018 |
| Downloaded | 2026-12-09 (SHA-256 recorded in [data_dictionary.md](docs/data_dictionary.md)) |

Raw data is not stored in this repo; see *Reproduce* below.

## 5. Methodology
Explore 9 linked tables → clean and validate in Python (9 automated checks) → analyse (notebook 03) → the same questions in SQL (JOINs, CTEs, window functions) → Excel seller scorecard → Power BI star schema.
Definitions, cleaning log and thresholds: [methodology.md](docs/methodology.md).

| Deliverable | File |
|---|---|
| Notebooks | [01 exploration](notebooks/01_data_exploration.ipynb) · [02 cleaning](notebooks/02_data_cleaning.ipynb) · [03 analysis](notebooks/03_analysis.ipynb) |
| SQL | [schema](sql/schema.sql) · [views](sql/views.sql) · [data quality](sql/data_quality.sql) · [business analysis](sql/business_analysis.sql) |
| Excel | [seller_scorecard.xlsx](reports/seller_scorecard.xlsx): ranks, flags, SUMIFS state roll-up, INDEX/MATCH lookup |
| Power BI | [DeliveryExperience.pbip](reports/dashboard/powerbi/DeliveryExperience.pbip): 5-table star schema, 38 DAX measures, 5 pages · [guide](reports/dashboard/POWERBI_BUILD_GUIDE.md) |

## 6. Dashboard
Power BI Desktop, 5 pages. Every headline number was checked against the Python results by querying the model with DAX ([verification table](reports/dashboard/POWERBI_BUILD_GUIDE.md#verification)).

| | |
|---|---|
| ![Overview](reports/dashboard/screenshots/1_overview.png) | ![Delivery → Satisfaction](reports/dashboard/screenshots/2_satisfaction.png) |
| ![Where delays happen](reports/dashboard/screenshots/3_delays.png) | ![Seller priority](reports/dashboard/screenshots/4_sellers.png) |
| ![Categories](reports/dashboard/screenshots/5_categories.png) | |

## 7. Limitations
- No carrier identity, costs or margins, so impact is measured in late orders and stars, not money.
- Lateness and reviews are correlated. The within-state check rules out geography, but not every other factor.
- Only ~3% of customers repeat, so retention is out of scope.

## 8. Reproduce
```powershell
git clone https://github.com/Aniruddha-Bane/marketplace-delivery-experience.git
cd marketplace-delivery-experience
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
# 1. Download the Kaggle zip and extract its CSVs into data/raw/olist/
python -m src.cleaning.clean                 # → data/processed/
# 2. Run notebooks 01 → 03 (figures + reports/tables)
python -m src.visualization.build_excel      # → reports/seller_scorecard.xlsx
python -m src.data.build_powerbi_model       # → data/processed/powerbi/, then open reports/dashboard/powerbi/DeliveryExperience.pbip and Refresh
# 3. Optional SQL: copy .env.example to .env, then
python -m src.data.load_to_postgres          # then run sql/data_quality.sql and sql/business_analysis.sql
```

## 9. Project structure
```
data/        raw (ignored) · processed (regenerated; cleaning_log.csv kept)
notebooks/   01 exploration · 02 cleaning · 03 analysis
sql/         schema · views · data quality · business analysis
src/         config · cleaning · analysis · visualization (Excel, Power BI report generator) · data (loaders, Power BI model)
reports/     figures · tables · seller_scorecard.xlsx · dashboard (Power BI project + screenshots)
docs/        business problem · data dictionary · methodology · findings · recommendations
```

## Author
Aniruddha Bane · [GitHub](https://github.com/Aniruddha-Bane)
