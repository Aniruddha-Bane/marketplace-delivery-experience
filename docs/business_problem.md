# Business Problem: Marketplace Delivery & Customer Experience

> Lifecycle Stages 1–3. Status: **draft v1 (2026-12-09)**. Items marked 🔎 get confirmed once the data has been explored. No threshold is fixed before looking at the data.

## 1. Business context
**Olist** is a Brazilian marketplace integrator. It connects small and medium sellers to large online sales channels and handles the storefront, contracts and logistics on their behalf. Customers order from a seller, the seller hands the parcel to a carrier, and the carrier delivers it. After delivery the customer gets a satisfaction survey with a 1–5 star rating and an optional comment.

The public dataset covers **~100,000 orders placed between 2016 and 2018**. It's split across linked tables: orders, order items, payments, reviews, customers, sellers, products, geolocation, and a category-name translation.

In e-commerce, **delivery experience is one of the biggest drivers of customer satisfaction**, and low review scores hurt both repeat purchases and seller rankings. Brazil is a vast country with uneven logistics infrastructure, so delivery performance varies a lot by route.

## 2. Stakeholder
**Primary:** Head of Marketplace Operations, who decides which sellers to coach or restrict, which routes and carriers to renegotiate, and what delivery dates to promise.
**Secondary:** the Seller Success team, which coaches individual sellers, and Customer Experience, which owns review scores.

## 3. Problem statement
Operations suspects that **late deliveries are dragging review scores down**, but it doesn't know:
- **how much** lateness costs in satisfaction
- **where** delays happen (which routes and regions)
- **who** causes them: slow seller handover or slow carrier transit
- **which sellers** to focus on first

Without this, improvement effort gets spread across every seller and region instead of the few that matter most.

## 4. Business objective
1. Quantify the **relationship between delivery delay and review score**.
2. Find **where** delays concentrate (routes and states) and **which stage** causes them (seller vs carrier).
3. Produce a **prioritised list of sellers** for operational coaching.
4. Check whether **promised delivery dates are realistic**, since over-promising may cause "late" orders by itself.

## 5. Analytical questions
| # | Question | Main method |
|---|---|---|
| Q1 | What % of delivered orders arrive after the promised date, and how has that changed month by month? | SQL date functions, GROUP BY; Python trend |
| Q2 | **How much does lateness lower the review score?** Compare on-time, 1–3 days late, 4–7 days and 8+ days late: average score and % of 1–2★ reviews. | SQL CASE bucketing + JOIN to reviews; Python chart |
| Q3 | **Which stage causes delays:** the seller's handover to the carrier (purchase → carrier pickup), or the carrier's transit (pickup → customer)? Is it the same everywhere? | Timestamp arithmetic; CTEs |
| Q4 | Which **seller-state → customer-state routes** have the worst late rates and longest transit, and which have enough volume to matter? | Multi-table JOIN, HAVING on volume |
| Q5 | **Which sellers combine high order volume with high late rates?** Build a seller priority score. 🔎 The volume threshold is set from the data. | Window functions (RANK, NTILE), CTEs |
| Q6 | Are promised delivery dates realistic? How big is the gap between the estimated and actual delivery time, by region? | Date differences; distribution analysis |
| Q7 | Which product categories have the **highest freight share of price** and the **lowest satisfaction**? | JOIN products + translation; ratios |

## 6. KPIs (definitions locked in `methodology.md` after cleaning)
| KPI | Draft definition |
|---|---|
| On-time delivery rate | Delivered orders with delivered date ≤ estimated date ÷ delivered orders |
| Average delay | Mean of (delivered − estimated) days for late orders |
| Seller handover time | Carrier pickup date − purchase (or approval) date, in days 🔎 |
| Carrier transit time | Customer delivery date − carrier pickup date, in days |
| Average review score | Mean of review_score (1–5) |
| Negative review rate | % of reviews with a score of 1–2 |
| Freight ratio | Freight value ÷ item price |
| Seller late rate | Late delivered orders ÷ delivered orders, per seller (only sellers above a minimum volume 🔎) |

## 7. Expected outcome
- A cleaned, documented relational dataset (**star schema**) in PostgreSQL.
- About 15 SQL queries focused on **JOINs across 5–7 tables**, CTEs and window functions.
- Python notebooks: delay vs satisfaction, delay decomposition, route analysis, seller scoring.
- An Excel seller scorecard.
- A Power BI dashboard with Overview, Delivery & Satisfaction, Routes and Seller Priority pages.
- Findings and recommendations for the operations team.

## 8. Research notes (Stage 3)
**Dataset**
- **Source:** *Brazilian E-Commerce Public Dataset by Olist*, Kaggle (`olistbr/brazilian-ecommerce`), released by Olist.
- **Licence:** CC BY-NC-SA 4.0 per secondary sources. **This must be confirmed on the Kaggle page at download** (Stage 4). Non-commercial portfolio use fits the licence, and the README will credit Olist and use the same licence for derived data.
- **Contents:** anonymised real orders, with company and partner names in review text replaced by names of Game of Thrones houses.

**Known challenges (to confirm in Stage 5)**
- Orders that were never delivered (cancelled, unavailable, still shipped) must be excluded from delivery KPIs but counted separately.
- Missing timestamps (e.g. a delivered order with no delivery date).
- One order can have **several items from several sellers**. Seller-level analysis therefore works at the order-item level, while review scores sit at the order level. This attribution decision needs care.
- Some orders have multiple reviews, or none.
- Geolocation has many rows per zip prefix. It's optional for this analysis; state-level routes may be enough.
- Category names are in Portuguese, and a translation table is provided.

**Originality: how this differs from typical public notebooks.** Most Olist notebooks are broad EDA tours or ML review-score prediction. This project is **decision-focused**:
1. It measures the cost of lateness in review score, as a **dose–response** curve (more days late, lower score).
2. It **splits delays into seller handover vs carrier transit**, which identifies who to fix.
3. It builds a **prioritised seller list**, with volume and impact together.
4. It tests whether **promised dates are the problem**, not only delivery speed.

**Limitations known up front**
- 2016–2018 data from one marketplace, so it shows patterns, not current benchmarks.
- No carrier identity, so "carrier transit" means the carrier stage in general, not a named carrier.
- No cost data for operations, so impact is expressed in satisfaction and volume, not money saved.
- Correlation is not causation: late orders may also differ in product type or region. Q2 compares within regions and categories where the volume allows.
