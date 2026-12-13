"""
Cleaning pipeline for the Olist marketplace dataset.

    python -m src.cleaning.clean        (run from the project root)

Builds two analysis tables (data/processed/):
    orders_clean.csv   one row per order: timestamps, delivery metrics, review, seller (if single)
    items_clean.csv    one row per order item: price, freight, product category, seller
plus cleaning_log.csv.

Key decisions (full reasoning in docs/methodology.md)
- Delivery KPIs use DELIVERED orders only; other statuses are counted, not dropped silently.
- 'Late' compares the delivery DATE with the promised DATE (estimate has no time of day).
- Orders with impossible timestamps keep their late/review data but are excluded from the
  seller-handover / carrier-transit split.
- An order's review = its most recently answered review (547 orders have 2+).
- Seller-level metrics use single-seller orders (98.7%), so a review is never blamed on
  the wrong seller.
"""
import pandas as pd

from src.config import settings as cfg

TS_COLS = ["order_purchase_timestamp", "order_approved_at", "order_delivered_carrier_date",
           "order_delivered_customer_date", "order_estimated_delivery_date"]


def load_raw() -> dict:
    read = lambda name: pd.read_csv(cfg.DATA_RAW / f"{name}.csv")
    t = {
        "orders": read("olist_orders_dataset"),
        "items": read("olist_order_items_dataset"),
        "reviews": read("olist_order_reviews_dataset"),
        "customers": read("olist_customers_dataset"),
        "sellers": read("olist_sellers_dataset"),
        "products": read("olist_products_dataset"),
        "translation": read("product_category_name_translation"),
    }
    for c in TS_COLS:
        t["orders"][c] = pd.to_datetime(t["orders"][c])
    t["items"]["shipping_limit_date"] = pd.to_datetime(t["items"]["shipping_limit_date"])
    t["reviews"]["review_answer_timestamp"] = pd.to_datetime(t["reviews"]["review_answer_timestamp"])
    return t


def clean(t: dict):
    log = []
    rec = lambda step, rows, note: log.append({"step": step, "rows": rows, "note": note})

    o = t["orders"].copy()
    rec("Raw orders", len(o), "All statuses, Sep 2016 – Oct 2018")

    # 1. Analysis window: drop thin launch months (2016) and the cut-off tail (Sep–Oct 2018)
    in_window = o.order_purchase_timestamp.between(cfg.WINDOW_START, cfg.WINDOW_END)
    rec("Outside Jan 2017 – Aug 2018 window (excluded)", int((~in_window).sum()), "Launch months + data cut-off")
    o = o[in_window]

    # 2. Non-delivered orders: excluded from delivery KPIs (status counts kept in the log)
    for status, n in o.loc[o.order_status != "delivered", "order_status"].value_counts().items():
        rec(f"Status '{status}' (excluded from delivery KPIs)", int(n), "Never reached the customer")
    o = o[o.order_status == "delivered"]

    # 3. Delivered but no delivery date: cannot measure lateness
    no_date = o.order_delivered_customer_date.isna()
    rec("Delivered but missing delivery date (excluded)", int(no_date.sum()), "Cannot compute delay")
    o = o[~no_date].copy()

    # ── delivery metrics ──
    o["delivered_date"] = o.order_delivered_customer_date.dt.normalize()
    o["days_vs_estimate"] = (o.delivered_date - o.order_estimated_delivery_date).dt.days   # >0 = late
    o["is_late"] = o.days_vs_estimate > 0
    o["delay_bucket"] = pd.cut(o.days_vs_estimate, cfg.DELAY_BINS, labels=cfg.DELAY_LABELS).astype(str)
    o["delivery_days"] = (o.order_delivered_customer_date - o.order_purchase_timestamp).dt.total_seconds() / 86400
    o["promised_days"] = (o.order_estimated_delivery_date - o.order_purchase_timestamp.dt.normalize()).dt.days
    o["handover_days"] = (o.order_delivered_carrier_date - o.order_purchase_timestamp).dt.total_seconds() / 86400
    o["transit_days"] = (o.order_delivered_customer_date - o.order_delivered_carrier_date).dt.total_seconds() / 86400

    # 4. Impossible timestamp order -> exclude from the handover/transit split only
    bad_ts = (o.handover_days < 0) | (o.transit_days < 0) | o.order_delivered_carrier_date.isna()
    o["valid_stage_timestamps"] = ~bad_ts
    o.loc[bad_ts, ["handover_days", "transit_days"]] = pd.NA
    rec("Impossible / missing stage timestamps (flagged)", int(bad_ts.sum()),
        "Kept for late & review KPIs; excluded from seller-vs-carrier split")

    # ── items: seller, deadline, value ──
    it = t["items"].merge(o[["order_id"]], on="order_id")       # items of kept orders only
    per_order = it.groupby("order_id").agg(
        n_items=("order_item_id", "size"),
        n_sellers=("seller_id", "nunique"),
        seller_id=("seller_id", "first"),
        order_value=("price", "sum"),
        freight_value=("freight_value", "sum"),
        shipping_limit=("shipping_limit_date", "max"),
    )
    o = o.merge(per_order, left_on="order_id", right_index=True, how="left")
    no_items = o.n_items.isna()
    rec("Delivered orders with no items (excluded)", int(no_items.sum()), "No seller/value to attribute")
    o = o[~no_items].copy()
    o.loc[o.n_sellers > 1, "seller_id"] = pd.NA       # multi-seller: no single seller to attribute
    rec("Multi-seller orders (kept; no single seller)", int((o.n_sellers > 1).sum()),
        "Excluded from seller-level metrics only")
    # Seller missed the deadline to hand the parcel to the carrier
    o["missed_handover_deadline"] = (o.order_delivered_carrier_date > o.shipping_limit).where(o.valid_stage_timestamps)

    # ── geography ──
    o = o.merge(t["customers"][["customer_id", "customer_unique_id", "customer_state", "customer_city"]],
                on="customer_id", how="left")
    o = o.merge(t["sellers"][["seller_id", "seller_state"]], on="seller_id", how="left")
    o["route"] = o.seller_state + " → " + o.customer_state

    # ── reviews: latest answered review per order ──
    rv = (t["reviews"].sort_values("review_answer_timestamp")
          .drop_duplicates("order_id", keep="last")[["order_id", "review_score", "review_comment_message"]])
    rec("Orders with 2+ reviews (kept latest)", int((t["reviews"].order_id.value_counts() > 1).sum()), "One score per order")
    o = o.merge(rv, on="order_id", how="left")
    o["has_review"] = o.review_score.notna()
    o["has_comment"] = o.review_comment_message.notna()
    o = o.drop(columns="review_comment_message")
    o["is_negative_review"] = (o.review_score <= 2).where(o.has_review)
    rec("Delivered orders without review (kept)", int((~o.has_review).sum()), "Excluded from review averages only")
    rec("Final delivered orders", len(o), "orders_clean.csv")

    # ── items_clean ──
    tr = pd.concat([t["translation"],
                    pd.DataFrame(cfg.EXTRA_TRANSLATIONS.items(), columns=t["translation"].columns)])
    prod = t["products"].merge(tr, on="product_category_name", how="left")
    prod["category"] = prod.product_category_name_english.fillna("unknown")
    items = (it.merge(prod[["product_id", "category", "product_weight_g"]], on="product_id", how="left")
               .merge(t["sellers"][["seller_id", "seller_state"]], on="seller_id", how="left")
               .merge(o[["order_id", "customer_state", "is_late", "days_vs_estimate", "review_score",
                         "order_purchase_timestamp"]], on="order_id", how="inner"))
    items["freight_ratio"] = items.freight_value / items.price

    o = o.rename(columns={"order_purchase_timestamp": "purchase_ts", "order_approved_at": "approved_ts",
                          "order_delivered_carrier_date": "carrier_ts", "order_delivered_customer_date": "delivered_ts",
                          "order_estimated_delivery_date": "estimated_date"})
    return o, items, pd.DataFrame(log)


def main():
    cfg.DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    o, items, log = clean(load_raw())
    o.to_csv(cfg.DATA_PROCESSED / "orders_clean.csv", index=False)
    items.to_csv(cfg.DATA_PROCESSED / "items_clean.csv", index=False)
    log.to_csv(cfg.DATA_PROCESSED / "cleaning_log.csv", index=False)
    print(log.to_string(index=False))
    print(f"\norders_clean: {len(o):,} | items_clean: {len(items):,} | late rate {o.is_late.mean():.2%}")


if __name__ == "__main__":
    main()
