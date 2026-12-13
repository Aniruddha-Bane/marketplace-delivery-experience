"""
Build reports/seller_scorecard.xlsx: an operations seller scorecard.

    python -m src.visualization.build_excel      (after notebook 03 exported reports/tables/)

Input columns (orders, late orders, …) are values exported from Python. Rates, excess
late orders, ranks, flags, state roll-ups and the lookup are Excel formulas, so they
recalculate when the assumptions change.
"""
import pandas as pd
from openpyxl import Workbook
from openpyxl.formatting.rule import ColorScaleRule, DataBarRule, FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from src.config import settings as cfg

OUT = cfg.ROOT / "reports" / "seller_scorecard.xlsx"
FONT = "Arial"
HEAD = PatternFill("solid", fgColor="134E4A")
INPUT = PatternFill("solid", fgColor="FFFF00")
FLAG = PatternFill("solid", fgColor="FFEDD5")
PCT, INT, BRL = '0.0%;-0.0%;-', '#,##0;(#,##0);-', '"R$"#,##0;("R$"#,##0);-'


def header(ws, widths):
    for c in ws[1]:
        if c.value is not None:
            c.font = Font(name=FONT, bold=True, color="FFFFFF")
            c.fill = HEAD
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.freeze_panes = "A2"
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w


def build():
    sc = pd.read_csv(cfg.TABLES / "seller_scorecard.csv").sort_values("priority_rank")
    dr = pd.read_csv(cfg.TABLES / "delay_vs_review.csv")
    o = pd.read_csv(cfg.DATA_PROCESSED / "orders_clean.csv", usecols=["seller_id", "is_late"])
    single = o[o.seller_id.notna()]

    wb = Workbook()
    ws = wb.active
    ws.title = "README"
    for i, (t, b) in enumerate([
        ("Olist seller delivery scorecard", True),
        ("Data: Olist Brazilian E-Commerce (Kaggle), delivered orders Jan 2017 – Aug 2018, cleaned in Python.", False),
        (f"Sellers listed: {len(sc):,} with ≥ {cfg.MIN_SELLER_ORDERS} single-seller delivered orders ({sc.orders.sum() / len(single):.0%} of those orders).", False),
        ("Yellow cells on Assumptions are editable; rates, excess late orders, ranks and flags are formulas.", False),
        ("", False),
        ("Sheets: Assumptions · Seller_Scorecard · State_Rollup (SUMIFS/COUNTIFS) · Seller_Lookup (INDEX/MATCH + XLOOKUP) · Delay_vs_Review", False),
        ("Excess late orders = late orders − orders × marketplace late rate. It ranks sellers by how many", False),
        ("late deliveries they add beyond the average, so it balances volume against rate.", False),
    ], 1):
        ws.cell(row=i, column=1, value=t).font = Font(name=FONT, bold=b, size=12 if i == 1 else 10)
    ws.column_dimensions["A"].width = 120

    a = wb.create_sheet("Assumptions")
    a.append(["Assumption", "Value", "Source"])
    a.append(["Marketplace late rate (single-seller orders)", round(float(single.is_late.mean()), 6),
              "Computed in Python: late ÷ delivered single-seller orders"])
    a.append(["Flag: late rate above (× marketplace rate)", 1.5, "Editable threshold for the 'High late rate' flag"])
    a.append(["Flag: missed-handover rate above", 0.25, "Editable: seller misses the carrier deadline on > 25% of orders"])
    for r in (2, 3, 4):
        a.cell(row=r, column=2).fill = INPUT
        a.cell(row=r, column=2).font = Font(name=FONT, color="0000FF")
    a["B2"].number_format = "0.00%"
    a["B4"].number_format = "0%"
    header(a, [46, 12, 70])
    RATE, MULT, HAND = "Assumptions!$B$2", "Assumptions!$B$3", "Assumptions!$B$4"

    s = wb.create_sheet("Seller_Scorecard")
    s.append(["seller_id", "seller_state", "orders", "late_orders", "missed_handover_rate", "avg_review",
              "negative_rate", "revenue_BRL", "late_rate", "excess_late_orders", "priority_rank", "flag"])
    for i, r in enumerate(sc.itertuples(), start=2):
        s.append([r.seller_id, r.seller_state, int(r.orders), int(r.late_orders),
                  round(r.missed_handover_rate, 4), round(r.avg_review, 3), round(r.negative_rate, 4), round(r.revenue, 2)])
        s[f"I{i}"] = f"=D{i}/C{i}"
        s[f"J{i}"] = f"=D{i}-C{i}*{RATE}"
    n = len(sc) + 1
    for i in range(2, n + 1):
        s[f"K{i}"] = f"=RANK(J{i},$J$2:$J${n},0)"
        s[f"L{i}"] = (f'=IF(AND(I{i}>{MULT}*{RATE},E{i}>{HAND}),"Late + missed handover",'
                      f'IF(I{i}>{MULT}*{RATE},"High late rate",IF(E{i}>{HAND},"Missed handovers","")))')
    for row in s.iter_rows(min_row=2, max_row=n):
        row[2].number_format = row[3].number_format = INT
        row[4].number_format = row[6].number_format = row[8].number_format = PCT
        row[5].number_format = "0.00"
        row[7].number_format = BRL
        row[9].number_format = "0.0"
    s.conditional_formatting.add(f"I2:I{n}", ColorScaleRule(start_type="min", start_color="FFFFFF",
                                                            end_type="max", end_color="EA580C"))
    s.conditional_formatting.add(f"J2:J{n}", DataBarRule(start_type="num", start_value=0, end_type="max", color="EA580C"))
    s.conditional_formatting.add(f"A2:L{n}", FormulaRule(formula=["$K2<=20"], fill=FLAG))
    s.auto_filter.ref = f"A1:L{n}"
    header(s, [36, 8, 9, 9, 12, 9, 10, 14, 9, 11, 9, 24])

    g = wb.create_sheet("State_Rollup")
    g.append(["seller_state", "sellers", "orders", "late_orders", "late_rate", "excess_late_orders",
              "flagged_sellers", "top20_sellers"])
    states = sorted(sc.seller_state.unique(), key=lambda x: -sc.loc[sc.seller_state == x, "orders"].sum())
    rng = lambda col: f"Seller_Scorecard!${col}$2:${col}${n}"
    for i, stt in enumerate(states, start=2):
        g.append([stt])
        g[f"B{i}"] = f'=COUNTIFS({rng("B")},A{i})'
        g[f"C{i}"] = f'=SUMIFS({rng("C")},{rng("B")},A{i})'
        g[f"D{i}"] = f'=SUMIFS({rng("D")},{rng("B")},A{i})'
        g[f"E{i}"] = f"=IFERROR(D{i}/C{i},0)"
        g[f"F{i}"] = f'=SUMIFS({rng("J")},{rng("B")},A{i})'
        g[f"G{i}"] = f'=COUNTIFS({rng("B")},A{i},{rng("L")},"<>")'
        g[f"H{i}"] = f'=COUNTIFS({rng("B")},A{i},{rng("K")},"<=20")'
    gl = len(states) + 1
    for row in g.iter_rows(min_row=2, max_row=gl):
        for c in row[1:4] + row[6:8]:
            c.number_format = INT
        row[4].number_format = PCT
        row[5].number_format = "0.0"
    header(g, [12, 9, 10, 11, 10, 16, 14, 13])

    L = wb.create_sheet("Seller_Lookup")
    L["A1"] = "Seller lookup: paste a seller_id into the yellow cell"
    L["A1"].font = Font(name=FONT, bold=True, size=12)
    L["A3"] = "seller_id"
    L["B3"] = sc.iloc[0].seller_id
    L["B3"].fill = INPUT
    L["B3"].font = Font(name=FONT, color="0000FF")
    dv = DataValidation(type="textLength", operator="equal", formula1="32", showErrorMessage=True,
                        error="Olist seller IDs are 32 characters long")
    L.add_data_validation(dv)
    dv.add("B3")
    fields = [("State", "B", None), ("Orders", "C", INT), ("Late rate", "I", PCT), ("Missed handover rate", "E", PCT),
              ("Average review", "F", "0.00"), ("Excess late orders", "J", "0.0"), ("Priority rank", "K", "0"), ("Flag", "L", None)]
    for i, (lab, col, fmt) in enumerate(fields, start=5):
        L[f"A{i}"] = lab
        L[f"B{i}"] = f'=IFERROR(INDEX(Seller_Scorecard!${col}$2:${col}${n},MATCH($B$3,Seller_Scorecard!$A$2:$A${n},0)),"Not found")'
        if fmt:
            L[f"B{i}"].number_format = fmt
    L["A14"] = "XLOOKUP version of 'Priority rank' (Excel 2021+)"
    L["B14"] = f'=_xlfn.XLOOKUP($B$3,Seller_Scorecard!$A$2:$A${n},Seller_Scorecard!$K$2:$K${n},"Not found")'
    L.column_dimensions["A"].width = 44
    L.column_dimensions["B"].width = 38

    d = wb.create_sheet("Delay_vs_Review")
    d.append(["Delay bucket", "Orders", "Avg review", "Negative (1–2★) rate", "Share of orders", "Stars lost vs on time"])
    for i, r in enumerate(dr.itertuples(), start=2):
        d.append([r.delay_bucket, int(r.orders), round(r.avg_review, 3), round(r.negative_rate, 4)])
        d[f"E{i}"] = f"=B{i}/SUM($B$2:$B${len(dr) + 1})"
        d[f"F{i}"] = f"=$C$2-C{i}"
    for row in d.iter_rows(min_row=2, max_row=len(dr) + 1):
        row[1].number_format = INT
        row[2].number_format = row[5].number_format = "0.00"
        row[3].number_format = row[4].number_format = PCT
    header(d, [18, 10, 11, 18, 14, 18])

    for w in wb.worksheets:
        for row in w.iter_rows():
            for c in row:
                if c.font.name != FONT:
                    c.font = Font(name=FONT, bold=c.font.bold, color=c.font.color, size=c.font.size or 10)
    wb.save(OUT)
    print("saved", OUT)


if __name__ == "__main__":
    build()
