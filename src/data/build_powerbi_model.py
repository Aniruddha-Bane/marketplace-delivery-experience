"""
Star schema for Power BI (data/processed/powerbi/, git-ignored).

    python -m src.data.build_powerbi_model

fact_orders   one row per delivered order (delivery + review metrics)
fact_items    one row per order item (price, freight, category)  → for category pages
dim_seller    one row per seller + 'MULTI' row for multi-seller orders
dim_date      continuous calendar (purchase date)
dim_state     27 Brazilian states with region (used for customer state)
"""
import pandas as pd

from src.analysis import metrics as m
from src.config import settings as cfg

OUT = cfg.DATA_PROCESSED / "powerbi"
REGION = {  # IBGE macro-regions
    "North": ["AC", "AP", "AM", "PA", "RO", "RR", "TO"],
    "Northeast": ["AL", "BA", "CE", "MA", "PB", "PE", "PI", "RN", "SE"],
    "Center-West": ["DF", "GO", "MT", "MS"],
    "Southeast": ["ES", "MG", "RJ", "SP"],
    "South": ["PR", "RS", "SC"],
}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    o, items = m.load_orders(), m.load_items()

    fact = o[["order_id", "customer_state", "seller_id", "route", "purchase_ts", "is_late", "days_vs_estimate",
              "delay_bucket", "delivery_days", "promised_days", "handover_days", "transit_days",
              "missed_handover_deadline", "n_items", "n_sellers", "order_value", "freight_value",
              "review_score", "has_review", "is_negative_review"]].copy()
    fact["seller_key"] = fact.pop("seller_id").fillna("MULTI")
    fact["date"] = fact.purchase_ts.dt.date
    fact["delay_bucket_order"] = fact.delay_bucket.cat.codes + 1
    fact["delivery_status"] = fact.is_late.map({True: "Late", False: "On time"})
    # Nullable types, so the CSV says "4" not "4.0" and blanks stay blank (Power BI whole numbers reject "4.0")
    fact["review_score"] = fact.review_score.astype("Int64")
    for c in ["missed_handover_deadline", "is_negative_review"]:
        fact[c] = fact[c].astype("boolean")
    fact.to_csv(OUT / "fact_orders.csv", index=False)

    it = items[["order_id", "order_item_id", "seller_id", "category", "price", "freight_value", "freight_ratio"]]
    it.to_csv(OUT / "fact_items.csv", index=False)

    sc = m.sellers(o).set_index("seller_id")[["priority_rank", "excess_late_orders"]]
    ds = (o[o.seller_id.notna()].groupby("seller_id").seller_state.first().to_frame()
          .join(sc).reset_index().rename(columns={"seller_id": "seller_key"}))
    ds["in_scorecard"] = ds.priority_rank.notna()
    ds = pd.concat([ds, pd.DataFrame([{"seller_key": "MULTI", "seller_state": "Multiple", "in_scorecard": False}])])
    ds["priority_rank"] = ds.priority_rank.astype("Int64")
    ds["seller_short"] = ds.seller_key.str[:8]  # readable label for tables and charts
    ds.to_csv(OUT / "dim_seller.csv", index=False)

    days = pd.date_range(o.purchase_ts.min().normalize(), o.purchase_ts.max().normalize(), freq="D")
    dd = pd.DataFrame({"date": days})
    dd["year"], dd["month_num"] = dd.date.dt.year, dd.date.dt.month
    dd["year_month"] = dd.date.dt.strftime("%Y-%m")
    dd["month_name"] = dd.date.dt.strftime("%b")
    dd["quarter"] = dd.date.dt.year.astype(str) + "-Q" + dd.date.dt.quarter.astype(str)
    dd.to_csv(OUT / "dim_date.csv", index=False, date_format="%Y-%m-%d")

    st = pd.DataFrame([(s, r) for r, ss in REGION.items() for s in ss], columns=["state", "region"])
    st.to_csv(OUT / "dim_state.csv", index=False)

    for f in sorted(OUT.glob("*.csv")):
        print(f"{f.name:18s} {sum(1 for _ in open(f, encoding='utf-8')) - 1:>9,} rows")


if __name__ == "__main__":
    main()
