"""
Delivery & customer-experience metrics. Each function answers one question in
docs/business_problem.md. Input: data/processed/orders_clean.csv and items_clean.csv.
"""
import pandas as pd

from src.config import settings as cfg

DATES = ["purchase_ts", "approved_ts", "carrier_ts", "delivered_ts", "estimated_date", "shipping_limit", "delivered_date"]


def load_orders() -> pd.DataFrame:
    o = pd.read_csv(cfg.DATA_PROCESSED / "orders_clean.csv", parse_dates=DATES)
    o["month"] = o.purchase_ts.dt.to_period("M")
    o["delay_bucket"] = pd.Categorical(o.delay_bucket, categories=cfg.DELAY_LABELS, ordered=True)
    return o


def load_items() -> pd.DataFrame:
    return pd.read_csv(cfg.DATA_PROCESSED / "items_clean.csv", parse_dates=["order_purchase_timestamp"])


def headline(o) -> pd.Series:
    r = o[o.has_review]
    return pd.Series({
        "Delivered orders": len(o),
        "On-time rate": 1 - o.is_late.mean(),
        "Late orders": int(o.is_late.sum()),
        "Avg days late (late orders)": o.loc[o.is_late, "days_vs_estimate"].mean(),
        "Median delivery days": o.delivery_days.median(),
        "Median promised days": o.promised_days.median(),
        "Avg review score": r.review_score.mean(),
        "Negative review rate (1–2★)": r.is_negative_review.mean(),
        "Sellers": o.seller_id.nunique(),
        "Order value (R$)": o.order_value.sum(),
    })


# Q1 ─ monthly trend
def monthly(o) -> pd.DataFrame:
    g = o.groupby("month")
    return pd.DataFrame({
        "orders": g.size(),
        "late_rate": g.is_late.mean(),
        "avg_review": g.review_score.mean(),
        "median_delivery_days": g.delivery_days.median(),
        "median_promised_days": g.promised_days.median(),
    })


# Q2 ─ lateness vs satisfaction (dose–response)
def delay_vs_review(o) -> pd.DataFrame:
    r = o[o.has_review]
    g = r.groupby("delay_bucket", observed=True)
    out = pd.DataFrame({
        "orders": g.size(),
        "avg_review": g.review_score.mean(),
        "negative_rate": g.is_negative_review.mean(),
        "five_star_rate": g.review_score.apply(lambda s: (s == 5).mean()),
    })
    out["share_of_orders"] = out.orders / out.orders.sum()
    return out


def late_effect_by_state(o, min_orders=500) -> pd.DataFrame:
    """Same comparison inside each customer state: rules out 'late orders are just in worse regions'."""
    r = o[o.has_review]
    g = r.groupby(["customer_state", "is_late"]).review_score.agg(["mean", "size"]).unstack()
    g = g[(g[("size", True)] >= 30) & (g[("size", False)] + g[("size", True)] >= min_orders)]
    out = pd.DataFrame({"on_time_avg": g[("mean", False)], "late_avg": g[("mean", True)],
                        "late_orders": g[("size", True)]})
    out["gap"] = out.on_time_avg - out.late_avg
    return out.sort_values("gap")


# Q3 ─ which stage causes delays?
def stage_split(o) -> pd.DataFrame:
    v = o[o.valid_stage_timestamps]
    return v.groupby("is_late").agg(
        orders=("order_id", "size"),
        median_handover_days=("handover_days", "median"),
        median_transit_days=("transit_days", "median"),
        missed_handover_rate=("missed_handover_deadline", "mean"),
    ).rename(index={False: "On time", True: "Late"})


def late_cause(o) -> pd.Series:
    """Late orders split by whether the seller missed the carrier-handover deadline."""
    late = o[o.is_late & o.valid_stage_timestamps]
    missed = late.missed_handover_deadline.astype(bool)
    return pd.Series({
        "late_orders_analysed": len(late),
        "seller_missed_handover": missed.mean(),
        "seller_on_time_so_carrier_stage": 1 - missed.mean(),
        "late_rate_if_seller_missed": o.loc[o.missed_handover_deadline == True, "is_late"].mean(),
        "late_rate_if_seller_on_time": o.loc[o.missed_handover_deadline == False, "is_late"].mean(),
    })


# Q4 ─ routes
def routes(o, min_orders=300) -> pd.DataFrame:
    s = o[o.route.notna()]
    g = s.groupby("route").agg(orders=("order_id", "size"), late_rate=("is_late", "mean"),
                               median_transit=("transit_days", "median"),
                               avg_review=("review_score", "mean"))
    g = g[g.orders >= min_orders]
    g["excess_late_orders"] = (g.late_rate - s.is_late.mean()) * g.orders
    return g.sort_values("late_rate", ascending=False)


def customer_states(o) -> pd.DataFrame:
    g = o.groupby("customer_state").agg(
        orders=("order_id", "size"), late_rate=("is_late", "mean"),
        median_delivery=("delivery_days", "median"), median_promised=("promised_days", "median"),
        median_buffer=("days_vs_estimate", lambda s: -s.median()), avg_review=("review_score", "mean"))
    return g.sort_values("orders", ascending=False)


# Q5 ─ seller priority list
def sellers(o, min_orders=cfg.MIN_SELLER_ORDERS) -> pd.DataFrame:
    s = o[o.seller_id.notna()]
    overall = s.is_late.mean()
    g = s.groupby(["seller_id", "seller_state"]).agg(
        orders=("order_id", "size"), late_orders=("is_late", "sum"), late_rate=("is_late", "mean"),
        missed_handover_rate=("missed_handover_deadline", "mean"),
        median_handover_days=("handover_days", "median"),
        avg_review=("review_score", "mean"), negative_rate=("is_negative_review", "mean"),
        revenue=("order_value", "sum")).reset_index()
    g = g[g.orders >= min_orders].copy()
    # Excess late orders = late orders above what the marketplace-average rate would give.
    # Combines volume AND rate: a big seller slightly above average can matter more than a tiny bad one.
    g["excess_late_orders"] = g.late_orders - overall * g.orders
    g["priority_rank"] = g.excess_late_orders.rank(ascending=False, method="first").astype(int)
    return g.sort_values("priority_rank")


# Q7 ─ categories
def categories(items, min_items=500) -> pd.DataFrame:
    g = items.groupby("category").agg(items=("order_id", "size"), avg_price=("price", "mean"),
                                      freight_ratio=("freight_ratio", "median"),
                                      late_rate=("is_late", "mean"), avg_review=("review_score", "mean"))
    return g[g["items"] >= min_items].sort_values("freight_ratio", ascending=False)
