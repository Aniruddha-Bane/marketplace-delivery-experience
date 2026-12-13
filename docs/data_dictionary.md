# Data Dictionary

## Source
| Item | Detail |
|---|---|
| Dataset | Brazilian E-Commerce Public Dataset by Olist |
| Publisher | Olist, via Kaggle: https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce |
| Licence | CC BY-NC-SA 4.0 (attribution, non-commercial, share-alike). ⚠️ **Confirm on the Kaggle page** |
| Downloaded | 2026-12-09 by Aniruddha (Kaggle `archive.zip`, 42.6 MB) |
| SHA-256 (zip) | `967E41E04FC306FE604E2A693F488995A8B41E5047418F8A5C8E4ABD6DECA784` |
| Local copy | `data/raw/archive.zip` → `data/raw/olist/*.csv` (git-ignored) |
| Period | Purchases 2016-09-04 → 2018-10-17. Analysis window Jan 2017 – Aug 2018 |

## Source tables
| Table | Rows | One row = | Key columns |
|---|---|---|---|
| olist_orders_dataset | 99,441 | order | order_id, customer_id, order_status, 5 timestamps |
| olist_order_items_dataset | 112,650 | item in an order | order_id + order_item_id, product_id, seller_id, shipping_limit_date, price, freight_value |
| olist_order_reviews_dataset | 99,224 | review | review_id, order_id, review_score (1–5), comment, dates |
| olist_customers_dataset | 99,441 | customer per order | customer_id, customer_unique_id (the person), zip, city, state |
| olist_sellers_dataset | 3,095 | seller | seller_id, zip, city, state |
| olist_products_dataset | 32,951 | product | product_id, category (Portuguese), dimensions, weight |
| product_category_name_translation | 71 | category | Portuguese → English |
| olist_order_payments_dataset | 103,886 | payment | *not used: order value comes from items* |
| olist_geolocation_dataset | 1,000,163 | zip-prefix coordinate | *not used: state-level routes are enough* |

## Key timestamps (orders)
| Column | Meaning |
|---|---|
| order_purchase_timestamp | Customer placed the order |
| order_approved_at | Payment approved |
| order_delivered_carrier_date | Seller handed the parcel to the carrier |
| order_delivered_customer_date | Parcel delivered to the customer |
| order_estimated_delivery_date | Date promised to the customer at purchase (no time of day) |
| shipping_limit_date (items) | Deadline for the seller to hand the item to the carrier |

## Cleaned table: `orders_clean.csv` (one row per delivered order)
| Column | Definition |
|---|---|
| days_vs_estimate | delivered date − promised date (days). Positive = late |
| is_late | days_vs_estimate > 0 |
| delay_bucket | On time / early · 1–3 · 4–7 · 8+ days late |
| delivery_days | purchase → delivery, in days (decimal) |
| promised_days | purchase date → promised date, in days |
| handover_days | purchase → carrier pickup (blank if the timestamps are impossible) |
| transit_days | carrier pickup → delivery (blank if the timestamps are impossible) |
| missed_handover_deadline | carrier pickup later than the latest item `shipping_limit_date` |
| seller_id / seller_state | only for single-seller orders (blank for multi-seller orders) |
| route | seller_state → customer_state |
| order_value / freight_value | sum of item price / freight (R$) |
| review_score | latest answered review for the order (blank if none) |
| is_negative_review | review_score ≤ 2 |
