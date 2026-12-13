# Findings (Stage 11)

Audience: Head of Marketplace Operations. Scope: 96,203 delivered orders, Jan 2017 – Aug 2018.
Numbers come from `notebooks/03_analysis.ipynb`, and the same questions are written in `sql/business_analysis.sql`.

| Headline KPI | Value |
|---|---|
| On-time delivery rate | 93.2% (6,531 late orders) |
| Average lateness (late orders) | 10.6 days |
| Median delivery time vs promise | 10.2 days delivered vs 24 days promised |
| Average review score | 4.16★ · 12.8% of reviews are 1–2★ |

---

### Insight 1: Every extra day late costs stars, and the effect is steep
- **What happened:** on-time orders average **4.29★** (9% negative). Orders 1–3 days late average **3.29★** (32% negative), 4–7 days late **2.10★** (68%), and 8+ days late **1.70★** (79%).
- **What it indicates:** a clear dose–response relationship, where more delay means a lower score.
- **Not a regional artefact:** within **all 17** states with enough data, late orders score **1.6–2.3★ lower** than on-time orders in the *same* state.
- **Why it matters:** 6.8% of orders are late, but they produce a large share of the negative reviews. Delivery reliability is the main satisfaction lever operations controls.
- **Evidence:** `02_delay_vs_review.png`, `03_late_effect_by_state.png`; SQL Q2a, Q2b.

### Insight 2: Most late orders are lost in carrier transit, not at the seller
- **What happened:** late orders spend a median **26.2 days** in carrier transit, against **7.0 days** for on-time orders. Seller handover rises only from 2.1 to 3.5 days.
- **72%** of late orders had a seller who handed over **before the deadline**, so the delay happened in the carrier stage.
- **But sellers still matter:** when a seller misses the handover deadline, the order is late **21.1%** of the time, against **5.4%** when they don't (**3.9× more likely**).
- **Why it matters:** fixing seller behaviour addresses about 28% of late orders. Most of the problem needs carrier and route action.
- **Evidence:** `04_stage_split.png`; SQL Q3a, Q3b.

### Insight 3: One route, SP → RJ, is the single biggest source of late orders
- **What happened:** São Paulo sellers to Rio de Janeiro customers is **8,031 orders, 14.3% late**. That's **17.6% of all late orders**, and about 596 more late orders than the marketplace average rate would produce, which is more than the next 9 routes combined.
- RJ customers place 12.8% of orders but receive **22.9% of late deliveries**.
- **Why it matters:** one carrier-lane improvement would move the national late rate noticeably.
- **Evidence:** `07_problem_routes.png`; SQL Q4.

### Insight 4: Late spikes are event-driven: Black Friday 2017 and Feb–Mar 2018
- **What happened:** the late rate is usually 3–7%. It jumped to **12.4% in Nov 2017** (17.6% for orders placed in Black Friday week) and to **14.1% / 19.0% in Feb / Mar 2018**. Feb–Mar 2018 alone holds **35% of all late orders** in the 20 months.
- Monthly average review score moves in step with the late rate.
- **What it indicates:** capacity and promise-setting break down under peaks. The data doesn't say what caused Feb–Mar 2018 (it has no carrier or event information); that needs investigating with the logistics team.
- **Evidence:** `01_late_rate_and_reviews.png`; SQL Q1.

### Insight 5: Delivery promises are shrinking faster than delivery times
- **What happened:** the gap between the promised and actual median delivery time was about **13 days** in mid-2017. By **Aug 2018** it was **7 days** (promise 14 days, actual 7.0). Deliveries got faster, but promises were cut even more.
- Across states, thinner buffers tend to go with higher late rates (r = −0.48). AL and MA have the thinnest buffers (10 days) and the highest late rates (21% and 18%). SP is the exception: short local deliveries are reliable even with a small buffer.
- **Why it matters:** the late rate in Aug 2018 (6.2%) was already rising as the buffer shrank. Promising too aggressively turns on-time-ish deliveries into "late" ones, and lateness is what drives 1★ reviews.
- **Evidence:** `05_promised_vs_actual.png`, `06_buffer_vs_late_by_state.png`; SQL Q6a, Q6b.

### Insight 6: A short list of sellers drives a large share of excess late orders
- **What happened:** 614 sellers with at least 30 orders cover 83% of single-seller orders. Ranked by **excess late orders** (late orders above what the average rate would produce), the **top 20 sellers account for 465 of the 1,201 excess late orders** (39%) among above-average sellers.
- The list mixes **big sellers slightly above average** (e.g. #1: 1,673 orders, 10.0% late) with **smaller sellers far above average** (#2: 19.1% late, missing the handover deadline on 32% of orders).
- **Why it matters:** coaching 20 sellers is feasible and targets the most volume. The "missed handover" flag shows which sellers need *process* help and which are victims of their routes.
- **Evidence:** `08_seller_priority.png`; `reports/seller_scorecard.xlsx`; SQL Q5.

### Insight 7: Bulky and low-value categories carry the worst experience
- **What happened:** **office_furniture** has the lowest rating (**3.52★**, 8.0% late), followed by bed_bath_table (3.92★) and furniture_decor (3.96★). For cheap electronics, freight is a median **63%** of the item price.
- **What it indicates:** large or heavy items suffer more in delivery, and high freight relative to price may hurt perceived value. The data can't separate the two effects.
- **Evidence:** `09_low_rated_categories.png`; SQL Q7.

---
**Context note:** only ~3% of customers ordered twice in this period, so retention can't be analysed meaningfully. This project deliberately focuses on delivery operations, the lever with clear evidence.
