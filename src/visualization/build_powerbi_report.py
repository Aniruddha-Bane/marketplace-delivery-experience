"""
Generate the Power BI project (PBIP: TMDL semantic model + PBIR report) for this repo.

    python -m src.visualization.build_powerbi_report      (after: python -m src.data.build_powerbi_model)

Writes reports/dashboard/powerbi/DeliveryExperience.pbip, which opens in Power BI Desktop.
It contains:
  - SemanticModel/  5 CSV tables loaded through Power Query (types set), star-schema relationships,
                    a marked date table, sort orders and all DAX measures (in _Measures)
  - Report/         a theme and 5 pages: Overview, Delivery → Satisfaction, Where delays happen,
                    Seller priority, Categories
The CSV folder is a Power Query parameter (DataFolder), so the project works on any machine:
change it under Transform data → Edit parameters.
"""
import json
import shutil
import uuid

from src.config import settings as cfg

NAME = "DeliveryExperience"
OUT = cfg.ROOT / "reports" / "dashboard" / "powerbi"
DATA_FOLDER = str(cfg.DATA_PROCESSED / "powerbi") + "\\"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"
V_REPORT, V_PAGE, V_VISUAL, V_PAGES, V_VERSION = "3.3.0", "2.1.0", "2.13.0", "1.1.0", "1.0.0"
# Palette validated with the dataviz checker (lightness, chroma, colour-blind separation, contrast)
PRIMARY, ACCENT, ALERT, NEUTRAL = "#1D4ED8", "#D97706", "#B91C1C", "#94A3B8"
INK, MUTED, PAGE_BG, BORDER = "#0F172A", "#64748B", "#F1F5F9", "#E2E8F0"
MIN_SELLER_ORDERS, MIN_ROUTE_ORDERS, MIN_CATEGORY_ITEMS = cfg.MIN_SELLER_ORDERS, 300, 500


def tag(name):  # stable lineage tags, so regenerating doesn't create spurious diffs
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"{NAME}/{name}"))


def write(path, text):  # UTF-8 without BOM: Power BI rejects project files that start with a BOM
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def write_json(path, obj):
    write(path, json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


# ════════════════════════════════════════════════════════════════════════
# Semantic model (TMDL)
# ════════════════════════════════════════════════════════════════════════
TXT, INT, NUM, MONEY, BOOL = ("type text", "string"), ("Int64.Type", "int64"), ("type number", "double"), \
    ("Currency.Type", "decimal"), ("type logical", "boolean")


def c(name, kind, **props):
    props.setdefault("summarizeBy", "none")
    return (name, kind[0], kind[1], props)


TABLES = {
    "fact_orders": [
        c("order_id", TXT),
        c("customer_state", TXT),
        c("route", TXT),
        c("purchase_ts", ("type datetime", "dateTime"), formatString="yyyy-mm-dd hh:nn"),
        c("is_late", BOOL),
        c("days_vs_estimate", INT, formatString="0"),
        c("delay_bucket", TXT, sortByColumn="delay_bucket_order"),
        c("delivery_days", NUM, formatString="0.0"),
        c("promised_days", INT, formatString="0"),
        c("handover_days", NUM, formatString="0.0"),
        c("transit_days", NUM, formatString="0.0"),
        c("missed_handover_deadline", BOOL),
        c("n_items", INT, formatString="0"),
        c("n_sellers", INT, formatString="0"),
        c("order_value", MONEY, formatString="R$ #,0.00", summarizeBy="sum"),
        c("freight_value", MONEY, formatString="R$ #,0.00", summarizeBy="sum"),
        c("review_score", INT, formatString="0"),
        c("has_review", BOOL),
        c("is_negative_review", BOOL),
        c("seller_key", TXT, isHidden=True),
        c("date", ("type date", "dateTime"), formatString="yyyy-mm-dd", isHidden=True),
        c("delay_bucket_order", INT, isHidden=True),
        c("delivery_status", TXT),
    ],
    "fact_items": [
        c("order_id", TXT, isHidden=True),
        c("order_item_id", INT, formatString="0"),
        c("seller_id", TXT),
        c("category", TXT),
        c("price", MONEY, formatString="R$ #,0.00", summarizeBy="sum"),
        c("freight_value", MONEY, formatString="R$ #,0.00", summarizeBy="sum"),
        c("freight_ratio", NUM, formatString="0%"),
    ],
    "dim_seller": [
        c("seller_key", TXT),
        c("seller_state", TXT),
        c("priority_rank", INT, formatString="0"),
        c("excess_late_orders", NUM, formatString="0.0"),
        c("in_scorecard", BOOL),
        c("seller_short", TXT),
    ],
    "dim_date": [
        c("date", ("type date", "dateTime"), formatString="yyyy-mm-dd", isKey=True),
        c("year", INT, formatString="0"),
        c("month_num", INT, isHidden=True),
        c("year_month", TXT),
        c("month_name", TXT, sortByColumn="month_num"),
        c("quarter", TXT),
    ],
    "dim_state": [
        c("state", TXT),
        c("region", TXT),
    ],
}

RELATIONSHIPS = [  # (from many, column, to one, column)
    ("fact_orders", "seller_key", "dim_seller", "seller_key"),
    ("fact_orders", "date", "dim_date", "date"),
    ("fact_orders", "customer_state", "dim_state", "state"),
    ("fact_items", "order_id", "fact_orders", "order_id"),  # order filters (date, state) flow down to items
]

SCORECARD = f"CALCULATETABLE ( VALUES ( dim_seller[seller_key] ), dim_seller[in_scorecard] = TRUE () )"

# (name, DAX, format, description)
MEASURES = [
    # ── headline ──
    ("Delivered Orders", "COUNTROWS ( fact_orders )", "#,0", "Delivered orders"),
    ("Late Orders", "CALCULATE ( [Delivered Orders], fact_orders[is_late] = TRUE () )", "#,0",
     "Orders delivered after the estimated date"),
    ("Late Rate", "DIVIDE ( [Late Orders], [Delivered Orders] )", "0.0%", "Late orders ÷ delivered orders"),
    ("On-time Rate", "IF ( NOT ISBLANK ( [Late Rate] ), 1 - [Late Rate] )", "0.0%", "Share delivered on or before the estimate"),
    ("Reviewed Orders", "CALCULATE ( [Delivered Orders], fact_orders[has_review] = TRUE () )", "#,0",
     "Delivered orders with a review"),
    ("Avg Review", "AVERAGE ( fact_orders[review_score] )", "0.00", "Average review score (1–5) of reviewed orders"),
    ("Negative Review Rate",
     "DIVIDE (\n    CALCULATE ( [Delivered Orders], fact_orders[is_negative_review] = TRUE () ),\n    [Reviewed Orders]\n)",
     "0.0%", "Share of reviews scoring 1–2"),
    ("Avg Days Late", "CALCULATE ( AVERAGE ( fact_orders[days_vs_estimate] ), fact_orders[is_late] = TRUE () )",
     "0.0", "Average days past the estimate, late orders only"),
    ("Median Delivery Days", "MEDIAN ( fact_orders[delivery_days] )", "0.0", "Median days from purchase to delivery"),
    ("Median Promised Days", "MEDIAN ( fact_orders[promised_days] )", "0.0", "Median days from purchase to the estimated date"),
    ("Median Handover Days", "MEDIAN ( fact_orders[handover_days] )", "0.0", "Median days from purchase to carrier handover"),
    ("Median Transit Days", "MEDIAN ( fact_orders[transit_days] )", "0.0", "Median days from carrier handover to delivery"),
    # ── delay cause ── ("==" is strict: in DAX, BLANK() = FALSE() is true, which would count orders with no handover data)
    ("Missed Handover Rate",
     "DIVIDE (\n    CALCULATE ( [Delivered Orders], fact_orders[missed_handover_deadline] = TRUE () ),\n"
     "    CALCULATE ( [Delivered Orders], NOT ISBLANK ( fact_orders[missed_handover_deadline] ) )\n)",
     "0.0%", "Share of orders where the seller missed the carrier-handover deadline"),
    ("Late With On-time Handover",
     "DIVIDE (\n    CALCULATE ( [Delivered Orders], fact_orders[is_late] = TRUE (), fact_orders[missed_handover_deadline] == FALSE () ),\n"
     "    CALCULATE ( [Delivered Orders], fact_orders[is_late] = TRUE (), NOT ISBLANK ( fact_orders[missed_handover_deadline] ) )\n)",
     "0%", "Share of late orders whose seller handed over in time (so the delay was in carrier transit)"),
    ("Late Rate If Seller Missed", "CALCULATE ( [Late Rate], fact_orders[missed_handover_deadline] = TRUE () )", "0.0%",
     "Late rate when the seller missed the handover deadline"),
    ("Late Rate If Seller On Time", "CALCULATE ( [Late Rate], fact_orders[missed_handover_deadline] == FALSE () )", "0.0%",
     "Late rate when the seller met the handover deadline"),
    # ── benchmark and excess ──
    ("Marketplace Late Rate",
     "CALCULATE ( [Late Rate], ALL ( fact_orders ), ALL ( dim_seller ), fact_orders[seller_key] <> \"MULTI\" )",
     "0.0%", "Late rate of all single-seller orders (the fixed benchmark)"),
    ("Excess Late Orders", "[Late Orders] - [Delivered Orders] * [Marketplace Late Rate]", "#,0",
     "Late orders above what the marketplace late rate would produce"),
    # ── sellers ──
    ("Scorecard Sellers", f"COUNTROWS ( {SCORECARD} )", "#,0", f"Sellers with at least {MIN_SELLER_ORDERS} orders"),
    ("Excess Late Orders (Above-average Sellers)",
     f"VAR Sellers = {SCORECARD}\nRETURN\n    SUMX ( FILTER ( Sellers, [Excess Late Orders] > 0 ), [Excess Late Orders] )",
     "#,0", "Total excess late orders of scorecard sellers above the benchmark"),
    ("Excess Late Orders (Top 20 Sellers)",
     f"VAR Sellers = {SCORECARD}\nRETURN\n    SUMX ( TOPN ( 20, Sellers, [Excess Late Orders], DESC ), [Excess Late Orders] )",
     "#,0", "Excess late orders of the 20 highest-priority sellers"),
    # ── routes (only routes with enough orders) ──
    ("Route Orders",
     f"VAR n = [Delivered Orders]\nRETURN\n    IF ( n >= {MIN_ROUTE_ORDERS} && NOT ISBLANK ( SELECTEDVALUE ( fact_orders[route] ) ), n )",
     "#,0", f"Orders on a route, for routes with at least {MIN_ROUTE_ORDERS} orders"),
    ("Route Late Rate", "IF ( NOT ISBLANK ( [Route Orders] ), [Late Rate] )", "0.0%", "Late rate, qualifying routes"),
    ("Route Median Transit Days", "IF ( NOT ISBLANK ( [Route Orders] ), [Median Transit Days] )", "0.0",
     "Median transit days, qualifying routes"),
    ("Route Excess Late Orders", "IF ( NOT ISBLANK ( [Route Orders] ), [Excess Late Orders] )", "#,0",
     "Excess late orders, qualifying routes"),
    # ── review gap by state ──
    ("Avg Review On Time", "CALCULATE ( [Avg Review], fact_orders[is_late] = FALSE () )", "0.00", "Average review, on-time orders"),
    ("Avg Review Late", "CALCULATE ( [Avg Review], fact_orders[is_late] = TRUE () )", "0.00", "Average review, late orders"),
    ("Review Gap (Late vs On Time)",
     "VAR LateReviewed = CALCULATE ( [Reviewed Orders], fact_orders[is_late] = TRUE () )\n"
     "RETURN\n    IF ( LateReviewed >= 30 && [Reviewed Orders] >= 500, [Avg Review On Time] - [Avg Review Late] )",
     "0.00", "On-time minus late average review; blank when a state has under 500 reviewed or 30 late reviewed orders"),
    # ── categories (item level) ──
    ("Items", "COUNTROWS ( fact_items )", "#,0", "Order items"),
    ("Item Avg Review", "AVERAGEX ( fact_items, RELATED ( fact_orders[review_score] ) )", "0.00",
     "Average review of the orders the items belong to (item-weighted)"),
    ("Item Late Rate", "AVERAGEX ( fact_items, IF ( RELATED ( fact_orders[is_late] ), 1, 0 ) )", "0.0%",
     "Share of items in late orders"),
    ("Median Freight Ratio", "MEDIAN ( fact_items[freight_ratio] )", "0%", "Median freight cost ÷ item price"),
    ("Avg Item Price", "AVERAGE ( fact_items[price] )", "R$ #,0", "Average item price"),
    ("Category Items", f"VAR n = [Items]\nRETURN\n    IF ( n >= {MIN_CATEGORY_ITEMS}, n )", "#,0",
     f"Items, categories with at least {MIN_CATEGORY_ITEMS} items"),
    ("Category Avg Review", "IF ( NOT ISBLANK ( [Category Items] ), [Item Avg Review] )", "0.00", "Item avg review, qualifying categories"),
    ("Category Late Rate", "IF ( NOT ISBLANK ( [Category Items] ), [Item Late Rate] )", "0.0%", "Item late rate, qualifying categories"),
    ("Category Freight Ratio", "IF ( NOT ISBLANK ( [Category Items] ), [Median Freight Ratio] )", "0%",
     "Median freight ratio, qualifying categories"),
    ("Category Avg Price", "IF ( NOT ISBLANK ( [Category Items] ), [Avg Item Price] )", "R$ #,0", "Avg item price, qualifying categories"),
]


def m_partition(table, cols):
    types = ", ".join(f'{{"{c}", {t}}}' for c, t, _, _ in cols)
    return (
        "let\n"
        f'    Source = Csv.Document(File.Contents(DataFolder & "{table}.csv"), '
        '[Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),\n'
        "    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),\n"
        '    Blanks = Table.TransformColumns(Promoted, {}, each if _ = "" then null else _),\n'
        f'    Typed = Table.TransformColumnTypes(Blanks, {{{types}}}, "en-US")\n'
        "in\n"
        "    Typed"
    )


def indent(text, tabs):
    return "\n".join("\t" * tabs + line if line else line for line in text.split("\n"))


def tmdl_table(table, cols):
    lines = [f"table {table}", f"\tlineageTag: {tag(table)}"]
    if table == "dim_date":
        lines.append("\tdataCategory: Time")
    lines.append("")
    for col, _, dtype, props in cols:
        lines.append(f"\tcolumn {col}")
        lines.append(f"\t\tdataType: {dtype}")
        if props.get("isKey"):
            lines.append("\t\tisKey")
        if props.get("isHidden"):
            lines.append("\t\tisHidden")
        if "formatString" in props:
            lines.append(f"\t\tformatString: {props['formatString']}")
        lines.append(f"\t\tlineageTag: {tag(table + '.' + col)}")
        lines.append(f"\t\tsummarizeBy: {props['summarizeBy']}")
        lines.append(f"\t\tsourceColumn: {col}")
        if "sortByColumn" in props:
            lines.append(f"\t\tsortByColumn: {props['sortByColumn']}")
        lines.append("")
        lines.append("\t\tannotation SummarizationSetBy = User")
        lines.append("")
    lines.append(f"\tpartition {table} = m")
    lines.append("\t\tmode: import")
    lines.append("\t\tsource =")
    lines.append(indent(m_partition(table, cols), 4))
    lines.append("")
    lines.append("\tannotation PBI_ResultType = Table")
    return "\n".join(lines) + "\n"


def tmdl_measures():
    lines = ["table _Measures", f"\tlineageTag: {tag('_Measures')}", ""]
    for name, dax, fmt, desc in MEASURES:
        lines.append(f"\t/// {desc}")
        lines.append(f"\tmeasure '{name}' =")
        lines.append(indent(dax, 3))
        lines.append(f"\t\tformatString: {fmt}")
        lines.append(f"\t\tlineageTag: {tag('measure.' + name)}")
        lines.append("")
    lines += [
        "\tcolumn Value",
        "\t\tdataType: double",
        "\t\tisHidden",
        f"\t\tlineageTag: {tag('_Measures.Value')}",
        "\t\tsummarizeBy: none",
        "\t\tsourceColumn: Value",
        "",
        "\t\tannotation SummarizationSetBy = User",
        "",
        "\tpartition _Measures = m",
        "\t\tmode: import",
        "\t\tsource =",
        "\t\t\t\tlet",
        "\t\t\t\t    Source = #table(type table [Value = number], {})",
        "\t\t\t\tin",
        "\t\t\t\t    Source",
        "",
        "\tannotation PBI_ResultType = Table",
    ]
    return "\n".join(lines) + "\n"


def build_model(root):
    d = root / f"{NAME}.SemanticModel"
    write_json(d / "definition.pbism", {"version": "4.2", "settings": {}})
    write(d / "definition" / "database.tmdl", "database\n\tcompatibilityLevel: 1600\n")
    order = ["DataFolder", *TABLES, "_Measures"]
    model = [
        "model Model",
        "\tculture: en-US",
        "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
        "\tsourceQueryCulture: en-US",
        "\tdataAccessOptions",
        "\t\tlegacyRedirects",
        "\t\treturnErrorValuesAsNull",
        "",
        f"annotation PBI_QueryOrder = {json.dumps(order)}",
        "",
        "annotation __PBI_TimeIntelligenceEnabled = 0",
        "",
        *[f"ref table {t}" for t in [*TABLES, "_Measures"]],
        "",
    ]
    write(d / "definition" / "model.tmdl", "\n".join(model))
    expr = (
        f'expression DataFolder = "{DATA_FOLDER}" meta [IsParameterQuery = true, Type = "Text", '
        "IsParameterQueryRequired = true]\n"
        f"\tlineageTag: {tag('DataFolder')}\n\n"
        "\tannotation PBI_ResultType = Text\n"
    )
    write(d / "definition" / "expressions.tmdl", expr)
    for t, cols in TABLES.items():
        write(d / "definition" / "tables" / f"{t}.tmdl", tmdl_table(t, cols))
    write(d / "definition" / "tables" / "_Measures.tmdl", tmdl_measures())
    rel = []
    for ft, fc, tt, tc in RELATIONSHIPS:
        rel += [f"relationship {tag(f'rel.{ft}.{fc}')}", f"\tfromColumn: {ft}.{fc}", f"\ttoColumn: {tt}.{tc}", ""]
    write(d / "definition" / "relationships.tmdl", "\n".join(rel))


# ════════════════════════════════════════════════════════════════════════
# Report (PBIR)
# ════════════════════════════════════════════════════════════════════════
def lit(v):
    """Power BI literal expression: strings in single quotes, numbers with D suffix, booleans plain."""
    if isinstance(v, bool):
        s = "true" if v else "false"
    elif isinstance(v, (int, float)):
        s = f"{v}D"
    else:
        s = "'" + str(v).replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": s}}}


def color(hex_):
    return {"solid": {"color": lit(hex_)}}


def col(entity, prop):
    return {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def meas(name):
    return {"Measure": {"Expression": {"SourceRef": {"Entity": "_Measures"}}, "Property": name}}


def proj(field, display=None):
    kind = "Measure" if "Measure" in field else "Column"
    ent = field[kind]["Expression"]["SourceRef"]["Entity"]
    prop = field[kind]["Property"]
    p = {"field": field, "queryRef": f"{ent}.{prop}", "nativeQueryRef": prop}
    if display:
        p["displayName"] = display
    return p


def container_objects(title=None, subtitle=None):
    t = {"show": lit(bool(title))}
    if title:
        t.update({"text": lit(title), "fontSize": lit(12), "bold": lit(True), "fontColor": color(INK)})
    o = {"title": [{"properties": t}]}
    if subtitle:
        o["subTitle"] = [{"properties": {"show": lit(True), "text": lit(subtitle), "fontSize": lit(9),
                                         "fontColor": color(MUTED)}}]
    return o


def visual(name, vtype, pos, roles=None, title=None, subtitle=None, objects=None, sort=None, z=0, filters=None):
    x, y, w, h = pos
    v = {"visualType": vtype}
    if roles is not None:
        q = {"queryState": {role: {"projections": ps} for role, ps in roles.items()}}
        if sort:
            q["sortDefinition"] = {"sort": [{"field": f, "direction": d} for f, d in sort], "isDefaultSort": False}
        v["query"] = q
    if objects:
        v["objects"] = objects
    v["visualContainerObjects"] = container_objects(title, subtitle)
    out = {
        "$schema": f"{SCHEMA}/visualContainer/{V_VISUAL}/schema.json",
        "name": name,
        "position": {"x": x, "y": y, "z": z, "width": w, "height": h, "tabOrder": z},
        "visual": v,
    }
    if filters:
        out["filterConfig"] = {"filters": filters}
    return name, out


def is_true_filter(name, entity, column):
    """Visual-level filter: <entity>[<column>] = TRUE."""
    ref = {"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": column}}
    return {"name": name, "field": col(entity, column), "type": "Categorical",
            "filter": {"Version": 2, "From": [{"Name": "t", "Entity": entity, "Type": 0}],
                       "Where": [{"Condition": {"In": {"Expressions": [ref], "Values": [[{"Literal": {"Value": "true"}}]]}}}]}}


NONE = 1.0


def card(name, measure, pos, label=None):
    labels = {"fontSize": lit(22), "color": color(INK), "labelDisplayUnits": lit(NONE)}
    return visual(name, "card", pos, {"Values": [proj(meas(measure), label)]},
                  objects={"labels": [{"properties": labels}],
                           "categoryLabels": [{"properties": {"show": lit(True), "fontSize": lit(10), "color": color(MUTED)}}]})


def textbox(name, pos, paragraphs, z=0):
    """paragraphs: list of (text, style dict) tuples, one per paragraph."""
    paras = [{"textRuns": [{"value": t, "textStyle": s}]} for t, s in paragraphs]
    _, vis = visual(name, "textbox", pos, objects={"general": [{"properties": {"paragraphs": paras}}]}, z=z)
    vis["visual"]["visualContainerObjects"]["background"] = [{"properties": {"show": lit(False)}}]
    vis["visual"]["visualContainerObjects"]["border"] = [{"properties": {"show": lit(False)}}]
    return name, vis


H1 = {"fontWeight": "bold", "fontSize": "20pt", "color": INK}
SUB = {"fontSize": "11pt", "color": MUTED}


def header(page, title, subtitle):
    return textbox(f"{page}_header", (24, 8, 1232, 72), [(title, H1), (subtitle, SUB)])


def labels_on():
    return {"labels": [{"properties": {"show": lit(True)}}]}


def fill(hex_):
    return {"dataPoint": [{"properties": {"fill": color(hex_)}}]}


def no_totals():
    return {"total": [{"properties": {"totals": lit(False)}}]}


YM = col("dim_date", "year_month")
BUCKET, STATUS = col("fact_orders", "delay_bucket"), col("fact_orders", "delivery_status")
ROUTE, CATEGORY = col("fact_orders", "route"), col("fact_items", "category")
SELLER = col("dim_seller", "seller_short")


def cards(prefix, items, y=92, h=80):
    """items: list of (measure, label); spread evenly across the 1232-px content width."""
    gap, n = 16, len(items)
    w = (1232 - gap * (n - 1)) // n
    return [card(f"{prefix}_card{i}", m_, (24 + i * (w + gap), y, w, h), lab) for i, (m_, lab) in enumerate(items)]


def pages():
    P = {}
    # ── 1 Overview ─────────────────────────────────────────────────────
    v = [header("ov", "Marketplace Delivery Experience: Overview",
                "Brazilian e-commerce marketplace (Olist) · 96,203 delivered orders · Jan 2017 – Aug 2018")]
    v += cards("ov", [("Delivered Orders", None), ("On-time Rate", "On-time rate"),
                      ("Avg Review", "Average review (1–5)"), ("Negative Review Rate", "Negative reviews (1–2 stars)"),
                      ("Median Delivery Days", "Median delivery time (days)")], h=96)
    v.append(visual("ov_late", "lineChart", (24, 204, 820, 248),
                    {"Category": [proj(YM, "Month")], "Y": [proj(meas("Late Rate"))]},
                    "Late rate by month", "Usually 3–7%; spikes in Nov 2017 (Black Friday) and Feb–Mar 2018",
                    {"dataPoint": [{"properties": {"fill": color(ALERT)}}]}, sort=[(YM, "Ascending")]))
    v.append(visual("ov_quarter", "slicer", (864, 204, 392, 116), {"Values": [proj(col("dim_date", "quarter"), "Quarter")]},
                    "Quarter", objects={"data": [{"properties": {"mode": lit("Dropdown")}}]}))
    v.append(visual("ov_region", "slicer", (864, 336, 392, 116), {"Values": [proj(col("dim_state", "region"), "Customer region")]},
                    "Customer region", objects={"data": [{"properties": {"mode": lit("Dropdown")}}]}))
    v.append(visual("ov_review", "lineChart", (24, 468, 1232, 236),
                    {"Category": [proj(YM, "Month")], "Y": [proj(meas("Avg Review"), "Average review")]},
                    "Average review by month", "Reviews dip in the same months the late rate spikes",
                    {"dataPoint": [{"properties": {"fill": color(PRIMARY)}}]}, sort=[(YM, "Ascending")]))
    P["overview"] = ("Overview", v)

    # ── 2 Delivery → Satisfaction ──────────────────────────────────────
    v = [header("st", "Delivery → Satisfaction",
                "Every extra day late costs review stars · delay = days delivered after the estimated date")]
    v.append(visual("st_review", "columnChart", (24, 92, 608, 300),
                    {"Category": [proj(BUCKET, "Delivery vs estimate")], "Y": [proj(meas("Avg Review"), "Average review")]},
                    "Average review by delay", "On time 4.29 → 8+ days late 1.70",
                    {**labels_on(), **fill(PRIMARY)}, sort=[(BUCKET, "Ascending")]))
    v.append(visual("st_negative", "columnChart", (648, 92, 608, 300),
                    {"Category": [proj(BUCKET, "Delivery vs estimate")],
                     "Y": [proj(meas("Negative Review Rate"), "Negative reviews (1–2 stars)")]},
                    "Share of negative reviews by delay", "9% of on-time orders get 1–2 stars; 79% of orders 8+ days late do",
                    {**labels_on(), **fill(ALERT)}, sort=[(BUCKET, "Ascending")]))
    v.append(visual("st_gap", "columnChart", (24, 408, 1232, 296),
                    {"Category": [proj(col("fact_orders", "customer_state"), "Customer state")],
                     "Y": [proj(meas("Review Gap (Late vs On Time)"), "Review gap (stars)")]},
                    "Late orders score lower in every state with enough data",
                    "Average review of on-time minus late orders, same state · states with 500+ reviewed and 30+ late reviewed orders",
                    {**labels_on(), **fill(NEUTRAL)}, sort=[(meas("Review Gap (Late vs On Time)"), "Descending")]))
    P["satisfaction"] = ("Delivery → Satisfaction", v)

    # ── 3 Where delays happen ──────────────────────────────────────────
    v = [header("dl", "Where Delays Happen",
                "Handover = purchase → seller hands the parcel to the carrier · transit = carrier → customer")]
    v += cards("dl", [("Late With On-time Handover", "Late orders: seller handed over in time"),
                      ("Late Rate If Seller Missed", "Late rate when the seller missed handover"),
                      ("Late Rate If Seller On Time", "Late rate when the seller was on time"),
                      ("Avg Days Late", "Average days late (late orders)")])
    v.append(visual("dl_routes", "tableEx", (24, 184, 608, 520),
                    {"Values": [proj(ROUTE, "Route"), proj(meas("Route Orders"), "Orders"),
                                proj(meas("Route Late Rate"), "Late rate"),
                                proj(meas("Route Median Transit Days"), "Transit days"),
                                proj(meas("Route Excess Late Orders"), "Excess late")]},
                    f"Routes with {MIN_ROUTE_ORDERS}+ orders, by excess late orders",
                    "Route = seller state → customer state · excess = late orders above the marketplace-average rate",
                    no_totals(), sort=[(meas("Route Excess Late Orders"), "Descending")]))
    v.append(visual("dl_stage", "clusteredBarChart", (648, 184, 608, 250),
                    {"Category": [proj(STATUS, "Order")],
                     "Y": [proj(meas("Median Handover Days"), "Seller handover"), proj(meas("Median Transit Days"), "Carrier transit")]},
                    "Median days per stage: late orders lose time in transit", "Handover rises only from 2.1 to 3.5 days",
                    labels_on(), sort=[(STATUS, "Ascending")]))
    v.append(visual("dl_promise", "lineChart", (648, 450, 608, 254),
                    {"Category": [proj(YM, "Month")],
                     "Y": [proj(meas("Median Promised Days"), "Promised"), proj(meas("Median Delivery Days"), "Actual")]},
                    "Promised vs actual delivery time (median days)", "Promises shrank faster than delivery times",
                    sort=[(YM, "Ascending")]))
    P["delays"] = ("Where delays happen", v)

    # ── 4 Seller priority ──────────────────────────────────────────────
    v = [header("sl", "Seller Priority List",
                f"Sellers with {MIN_SELLER_ORDERS}+ single-seller orders · excess late orders = late orders above the marketplace rate")]
    v += cards("sl", [("Scorecard Sellers", f"Sellers with {MIN_SELLER_ORDERS}+ orders"),
                      ("Marketplace Late Rate", "Marketplace late rate (benchmark)"),
                      ("Excess Late Orders (Above-average Sellers)", "Excess late orders, above-average sellers"),
                      ("Excess Late Orders (Top 20 Sellers)", "…of which the top 20 sellers")])
    in_scorecard = [is_true_filter("in_scorecard", "dim_seller", "in_scorecard")]
    v.append(visual("sl_table", "tableEx", (24, 184, 760, 520),
                    {"Values": [proj(SELLER, "Seller"), proj(col("dim_seller", "seller_state"), "State"),
                                proj(meas("Delivered Orders"), "Orders"), proj(meas("Late Rate"), "Late rate"),
                                proj(meas("Missed Handover Rate"), "Missed handover"),
                                proj(meas("Avg Review"), "Avg review"), proj(meas("Excess Late Orders"), "Excess late")]},
                    "Sellers ranked by excess late orders", "Seller = first 8 characters of the seller ID",
                    no_totals(), sort=[(meas("Excess Late Orders"), "Descending")], filters=in_scorecard))
    v.append(visual("sl_scatter", "scatterChart", (800, 184, 456, 520),
                    {"Category": [proj(SELLER, "Seller")], "X": [proj(meas("Delivered Orders"), "Orders")],
                     "Y": [proj(meas("Late Rate"), "Late rate")]},
                    "Volume vs late rate", "Big sellers slightly above average can matter more than small bad ones",
                    fill(PRIMARY), filters=in_scorecard))
    P["sellers"] = ("Seller priority", v)

    # ── 5 Categories ───────────────────────────────────────────────────
    v = [header("ct", "Product Categories",
                f"Item level · categories with {MIN_CATEGORY_ITEMS}+ items · freight ratio = freight cost / item price")]
    v.append(visual("ct_review", "barChart", (24, 92, 520, 612),
                    {"Category": [proj(CATEGORY, "Category")], "Y": [proj(meas("Category Avg Review"), "Average review")]},
                    "Average review by category (lowest first)", "office_furniture is lowest at 3.52",
                    {**labels_on(), **fill(PRIMARY)}, sort=[(meas("Category Avg Review"), "Ascending")]))
    v.append(visual("ct_scatter", "scatterChart", (560, 92, 696, 300),
                    {"Category": [proj(CATEGORY, "Category")], "X": [proj(meas("Category Freight Ratio"), "Median freight ratio")],
                     "Y": [proj(meas("Category Avg Review"), "Average review")]},
                    "Freight ratio vs average review", "Each dot is a category",
                    fill(ACCENT)))
    v.append(visual("ct_table", "tableEx", (560, 408, 696, 296),
                    {"Values": [proj(CATEGORY, "Category"), proj(meas("Category Items"), "Items"),
                                proj(meas("Category Avg Price"), "Avg price"),
                                proj(meas("Category Freight Ratio"), "Freight ratio"),
                                proj(meas("Category Late Rate"), "Late rate"),
                                proj(meas("Category Avg Review"), "Avg review")]},
                    "Category summary", None, no_totals(), sort=[(meas("Category Avg Review"), "Ascending")]))
    P["categories"] = ("Categories", v)
    return P


THEME = {
    "name": "DeliveryProfessional",
    "dataColors": [PRIMARY, ACCENT, ALERT, NEUTRAL, "#0EA5E9", "#7C3AED", "#059669", "#DB2777"],
    "foreground": INK, "background": "#FFFFFF", "tableAccent": PRIMARY,
    "textClasses": {
        "callout": {"fontFace": "Segoe UI Semibold", "color": INK},
        "title": {"fontFace": "Segoe UI Semibold", "color": INK, "fontSize": 12},
        "header": {"fontFace": "Segoe UI Semibold", "color": INK},
        "label": {"fontFace": "Segoe UI", "color": INK, "fontSize": 10},
    },
    "visualStyles": {
        "page": {"*": {"background": [{"color": {"solid": {"color": PAGE_BG}}, "transparency": 0}]}},
        "*": {"*": {
            "background": [{"show": True, "color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}],
            "border": [{"show": True, "color": {"solid": {"color": BORDER}}, "radius": 8}],
            "subTitle": [{"color": {"solid": {"color": MUTED}}}],
        }},
        # Larger, readable text in tables
        **{vt: {"*": {"values": [{"fontSize": 11}], "columnHeaders": [{"fontSize": 11, "bold": True}],
                      "rowHeaders": [{"fontSize": 11}], "total": [{"fontSize": 11}]}}
           for vt in ("tableEx", "pivotTable")},
    },
}


def build_report(root):
    d = root / f"{NAME}.Report"
    write_json(d / "definition.pbir", {"version": "4.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
    df = d / "definition"
    write_json(df / "version.json", {"$schema": f"{SCHEMA}/versionMetadata/{V_VERSION}/schema.json", "version": "2.0.0"})
    theme_file = "DeliveryProfessional.json"
    write_json(d / "StaticResources" / "RegisteredResources" / theme_file, THEME)
    write_json(df / "report.json", {
        "$schema": f"{SCHEMA}/report/{V_REPORT}/schema.json",
        "themeCollection": {"customTheme": {
            "name": theme_file, "reportVersionAtImport": {"visual": V_VISUAL, "page": V_PAGE, "report": V_REPORT},
            "type": "RegisteredResources"}},
        "resourcePackages": [{"name": "RegisteredResources", "type": "RegisteredResources",
                              "items": [{"name": theme_file, "path": theme_file, "type": "CustomTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True, "defaultDrillFilterOtherVisuals": True},
    })
    P = pages()
    write_json(df / "pages" / "pages.json", {"$schema": f"{SCHEMA}/pagesMetadata/{V_PAGES}/schema.json",
                                             "pageOrder": list(P), "activePageName": next(iter(P))})
    for pid, (display, visuals) in P.items():
        write_json(df / "pages" / pid / "page.json", {
            "$schema": f"{SCHEMA}/page/{V_PAGE}/schema.json", "name": pid, "displayName": display,
            "displayOption": "FitToPage", "height": 720, "width": 1280})
        for vname, vjson in visuals:
            write_json(df / "pages" / pid / "visuals" / vname / "visual.json", vjson)


def main():
    if OUT.exists():  # generated folder only: keep Power BI's local cache (.pbi) of a previous refresh
        for p in OUT.glob(f"{NAME}.*"):
            if p.is_dir():
                for sub in p.iterdir():
                    if sub.name != ".pbi":
                        shutil.rmtree(sub) if sub.is_dir() else sub.unlink()
    write_json(OUT / f"{NAME}.pbip", {
        "version": "1.0", "artifacts": [{"report": {"path": f"{NAME}.Report"}}],
        "settings": {"enableAutoRecovery": True}})
    build_model(OUT)
    build_report(OUT)
    n = sum(1 for _ in OUT.rglob("*") if _.is_file())
    print(f"wrote {n} files under {OUT}")


if __name__ == "__main__":
    main()
