"""Write the fare workbook: Summary, Comparison, Coupons, Price History, Assumptions & Sources, Run Log."""
from __future__ import annotations

from datetime import date

from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

F = "Arial"
H = Font(name=F, bold=True, color="FFFFFF")
HF = PatternFill("solid", fgColor="1F4E78")
BLUE, BLACK, BOLD = Font(name=F, color="0000FF"), Font(name=F), Font(name=F, bold=True)
GREEN, GREENB = Font(name=F, color="008000"), Font(name=F, color="008000", bold=True)
IT, TITLE = Font(name=F, italic=True), Font(name=F, bold=True, size=14)
YEL, GREY = PatternFill("solid", fgColor="FFFF00"), PatternFill("solid", fgColor="F2F2F2")
LGREEN = PatternFill("solid", fgColor="E2EFDA")
_t = Side(style="thin", color="BFBFBF")
BOX = Border(left=_t, right=_t, top=_t, bottom=_t)
WRAP = Alignment(wrap_text=True, vertical="top")
INR = '"₹"#,##0;-"₹"#,##0;"-"'
PCT = '0%;-0%;"-"'
DATE = "dd-mmm-yyyy"


def _hdr(ws, row, names, widths=None):
    for i, h in enumerate(names, start=1):
        c = ws.cell(row, i, h)
        c.font, c.fill, c.alignment, c.border = H, HF, WRAP, BOX
        if widths:
            ws.column_dimensions[c.column_letter].width = widths[i - 1]


def _cell(ws, r, c, v, font=BLACK, fmt=None):
    cell = ws.cell(r, c, v)
    cell.font, cell.border, cell.alignment = font, BOX, WRAP
    if fmt:
        cell.number_format = fmt
    return cell


def write_report(path, run_day, plan, options, coupons, history, log):
    groups = {g["id"]: g for g in plan["groups"]}
    wb = Workbook()
    s = wb.active
    s.title = "Summary"
    c = wb.create_sheet("Comparison")
    cp = wb.create_sheet("Coupons")
    h = wb.create_sheet("Price History")
    a = wb.create_sheet("Assumptions & Sources")
    lg = wb.create_sheet("Run Log")

    # ---- Assumptions & Sources
    a["A1"] = "Assumptions & Sources"; a["A1"].font = TITLE
    _hdr(a, 3, ["Input", "Value", "Note"], [50, 14, 95])
    a["A4"], a["B4"] = "Convenience / payment fee per passenger per ticket (₹)", plan["fee_per_ticket"]
    a["C4"] = "Claude's placeholder allowance, NOT a quoted fee. Replace with the fee shown at checkout."
    a["A5"], a["B5"] = "Coupon discount on whole trip (₹)", plan.get("coupon_discount", 0)
    a["C5"] = "Enter only once a coupon is confirmed at checkout (see Coupons sheet)."
    for r in (4, 5):
        for col in (1, 2, 3):
            _cell(a, r, col, a.cell(r, col).value)
        a.cell(r, 2).font, a.cell(r, 2).fill, a.cell(r, 2).number_format = BLUE, YEL, INR
    notes = [
        f"Run date: {run_day}. Fares: Google Flights via SerpApi, economy, one-way, {plan['currency']}, India market.",
        "Outbound legs are searched for 2 adults (price = total for both); returns for 1 adult each.",
        "Google Flights prices normally include taxes and airline fees; they exclude agency fees and may exclude checked bags on low-cost fares.",
        "Dates searched each day are listed in plan.json (return windows are sampled, not every day). Past dates are skipped.",
        f"Two-ticket (self-transfer) options need at least {plan.get('min_self_transfer_minutes', 240)} minutes at the hub; bags are re-checked and a missed connection is not protected.",
        "Not priced: travel inside the Gulf between arrival and the return airports.",
        "Fares change constantly and cheap seats sell out; re-check the live price before paying.",
        "Yellow cells are inputs you can edit; everything else is formulas or data from the daily run.",
    ]
    for i, t in enumerate(notes, start=7):
        a.cell(i, 1, t).font = BLACK
    FEE, COUPON = "'Assumptions & Sources'!$B$4", "'Assumptions & Sources'!$B$5"

    # ---- Comparison
    c["A1"] = f"Fare comparison - all options found ({run_day})"; c["A1"].font = TITLE
    _hdr(c, 3, ["Key", "Group", "Who", "Passengers", "Departure date", "Itinerary", "Departs", "Arrives",
                "Tickets per person", "Fare ticket 1 (₹, all pax)", "Fare ticket 2 (₹, all pax)",
                "Total fare (₹)", "Fees (₹)", "Total incl. fees (₹)", "Rank in group", "Notes"],
         [7, 32, 13, 10, 13, 60, 13, 13, 9, 14, 14, 13, 10, 15, 8, 40])
    order = [g["id"] for g in plan["groups"]]
    rows = sorted(options, key=lambda o: (order.index(o.group), o.fare))
    first = 4
    last = max(first, first + len(rows) - 1)
    for r, o in enumerate(rows, start=first):
        g = groups[o.group]
        vals = [o.key, g["name"], g["who"], g["adults"], date.fromisoformat(o.date), o.itinerary,
                o.departs, o.arrives, o.tickets, o.fares[0], o.fares[1] if len(o.fares) > 1 else None]
        for col, v in enumerate(vals, start=1):
            _cell(c, r, col, v)
        for col in (4, 9, 10, 11):
            c.cell(r, col).font = BLUE
        c.cell(r, 5).number_format = DATE
        c.cell(r, 10).number_format = c.cell(r, 11).number_format = INR
        _cell(c, r, 12, f"=J{r}+N(K{r})", fmt=INR)
        _cell(c, r, 13, f"=D{r}*I{r}*{FEE}", fmt=INR)
        _cell(c, r, 14, f"=L{r}+M{r}", BOLD, INR)
        _cell(c, r, 15, f'=COUNTIFS($B${first}:$B${last},B{r},$N${first}:$N${last},"<"&N{r})+1')
        _cell(c, r, 16, o.note)
    if rows:
        c.conditional_formatting.add(f"A{first}:P{last}", FormulaRule(formula=[f"$O{first}=1"], fill=LGREEN))
        c.auto_filter.ref = f"A3:P{last}"
    else:
        c["A4"] = "No fares were returned in this run - see Run Log."
    c.freeze_panes = "A4"

    # ---- Summary (fixed layout: rows 5-10, totals 13-21)
    s["A1"] = f"Summary - Scenario A (both to Dammam) vs Scenario B (both to Madinah)   |   run {run_day}"
    s["A1"].font = TITLE
    s["A2"] = "Defaults to the cheapest option per group. Type another key from the Comparison sheet in a yellow cell to switch."
    s["A2"].font = IT
    _hdr(s, 4, ["Scenario", "Journey", "Who", "Chosen option", "Departure date", "Itinerary", "Departs",
                "Arrives", "Total fare (₹)", "Fees (₹)", "Total incl. fees (₹)"],
         [36, 30, 30, 10, 13, 50, 13, 13, 13, 11, 15])
    R = lambda col: f"Comparison!${col}${first}:${col}${last}"
    have = {o.group for o in options}
    plan_rows = [("A", "Outbound together -> Dammam", "A"), ("A", "Return Dammam -> Ranchi", "RP"),
                 ("A", "Return Dubai -> Ranchi", "RM"), ("B", "Outbound together -> Madinah", "B"),
                 ("B", "Return Dammam -> Ranchi", "RP"), ("B", "Return Dubai -> Ranchi", "RM")]
    for r, (sc, j, gid) in enumerate(plan_rows, start=5):
        _cell(s, r, 1, sc); _cell(s, r, 2, j); _cell(s, r, 3, groups[gid]["who"])
        _cell(s, r, 4, f"{gid}-1" if gid in have else "none", BLUE).fill = YEL
        for col, src in zip(range(5, 12), "EFGHLMN"):
            num = src in "LMN"
            fb = "0" if num else '"no fare found"'
            _cell(s, r, col, f"=IFERROR(INDEX({R(src)},MATCH($D{r},{R('A')},0)),{fb})",
                  GREENB if col == 11 else GREEN, INR if num else (DATE if src == "E" else None))
    t = 13
    _hdr(s, t - 1, ["", "Scenario A: both to Dammam", "Scenario B: both to Madinah"])
    lines = [("Outbound for both (incl. fees)", "=K5", "=K8"),
             ("Mummy's share of outbound (half)", f"=B{t}/2", f"=C{t}/2"),
             ("Papa's share of outbound (half)", f"=B{t}/2", f"=C{t}/2"),
             ("Papa return (incl. fees)", "=K6", "=K9"),
             ("Mummy return (incl. fees)", "=K7", "=K10"),
             ("MUMMY TOTAL", f"=B{t+1}+B{t+4}", f"=C{t+1}+C{t+4}"),
             ("PAPA TOTAL", f"=B{t+2}+B{t+3}", f"=C{t+2}+C{t+3}"),
             ("Coupon discount", f"=-{COUPON}", f"=-{COUPON}"),
             ("FINAL AMOUNT TO PAY", f"=B{t+5}+B{t+6}+B{t+7}", f"=C{t+5}+C{t+6}+C{t+7}")]
    for i, (lab, fa, fb) in enumerate(lines):
        r = t + i
        _cell(s, r, 1, lab); _cell(s, r, 2, fa, fmt=INR); _cell(s, r, 3, fb, fmt=INR)
        if lab.isupper():
            for col in (1, 2, 3):
                s.cell(r, col).font, s.cell(r, col).fill = BOLD, GREY
    fin = t + len(lines) - 1
    r = fin + 2
    s.cell(r, 1, "Cheaper scenario").font = BOLD
    s.cell(r, 2, f'=IF(OR(K5=0,K8=0),"incomplete - see Run Log",IF(B{fin}<C{fin},"A: both to Dammam","B: both to Madinah"))').font = GREENB
    s.cell(r + 1, 1, "Saving vs the other scenario").font = BOLD
    s.cell(r + 1, 2, f"=ABS(B{fin}-C{fin})").number_format = INR
    s.cell(r + 1, 2).font = GREENB
    s.cell(r + 3, 1, "A zero means no fare was found for that journey in this run (see Run Log).").font = IT
    s.freeze_panes = "A5"

    # ---- Coupons
    cp["A1"] = "Coupons & offers for international flights"; cp["A1"].font = TITLE
    cp["A2"] = ("Not tested at checkout. 'Official' = bank's or booking site's own page; 'Aggregator' = coupon-listing "
                "site, often stale. Usually only ONE coupon applies per booking.")
    cp["A2"].font = IT
    cp["A3"] = "Booking amount used for 'Best-case saving' (cheaper scenario's outbound fare, from Summary):"
    cp["A3"].font = BOLD
    cp["H3"] = f"=IF(Summary!B{fin}<=Summary!C{fin},Summary!I5,Summary!I8)"
    cp["H3"].font, cp["H3"].number_format = GREEN, INR
    _hdr(cp, 5, ["#", "Where to book", "Code", "Offer (as listed)", "Who can use it / conditions",
                 "Valid till (as listed)", "Source type", "Discount %", "Flat off (₹)", "Max discount (₹)",
                 "Min booking (₹)", "Best-case saving on this trip (₹)", "Status / reliability", "Source"],
         [4, 18, 18, 34, 32, 18, 18, 10, 11, 12, 12, 14, 30, 40])
    cf = 6
    for i, k in enumerate(coupons):
        r = cf + i
        vals = [i + 1, k["where"], k["code"], k["offer"], k["conditions"], k["valid"], k["source_type"],
                k.get("pct"), k.get("flat"), k.get("cap"), k.get("min_booking")]
        for col, v in enumerate(vals, start=1):
            _cell(cp, r, col, v)
        cp.cell(r, 3).font = BOLD
        for col in (8, 9, 10, 11):
            cp.cell(r, col).font = BLUE
        cp.cell(r, 8).number_format = PCT
        for col in (9, 10, 11):
            cp.cell(r, col).number_format = INR
        _cell(cp, r, 12, (f'=IF(F{r}="EXPIRED",0,IF(AND(K{r}<>"",$H$3<K{r}),0,'
                          f'IF(H{r}<>"",IF(J{r}<>"",MIN(H{r}*$H$3,J{r}),H{r}*$H$3),'
                          f'IF(I{r}<>"",I{r},IF(J{r}<>"",J{r},"varies")))))'), BOLD, INR)
        _cell(cp, r, 13, k["status"])
        link = _cell(cp, r, 14, k["url"], Font(name=F, color="0563C1", underline="single"))
        link.hyperlink = k["url"]
    if coupons:
        cl = cf + len(coupons) - 1
        cp.conditional_formatting.add(f"A{cf}:N{cl}", FormulaRule(
            formula=[f'LEFT($G{cf},8)="Official"'], fill=LGREEN))
        cp.conditional_formatting.add(f"A{cf}:N{cl}", FormulaRule(
            formula=[f'$F{cf}="EXPIRED"'], font=Font(name=F, color="A6A6A6", strike=True)))
        cp.auto_filter.ref = f"A5:N{cl}"
    cp.freeze_panes = "D6"

    # ---- Price History (one row per run day; best total incl. fees per group)
    h["A1"] = "Price history - cheapest total incl. fees per group, one row per daily run"; h["A1"].font = TITLE
    gids = [g["id"] for g in plan["groups"]]
    _hdr(h, 3, ["Run date"] + [groups[g]["name"] for g in gids] + ["Scenario A total", "Scenario B total"],
         [13] + [22] * len(gids) + [16, 16])
    days = sorted({row["run_date"] for row in history})
    for r, d in enumerate(days, start=4):
        _cell(h, r, 1, date.fromisoformat(d), fmt=DATE)
        for col, gid in enumerate(gids, start=2):
            v = next((float(x["total_incl_fees"]) for x in history
                      if x["run_date"] == d and x["group"] == gid), None)
            _cell(h, r, col, v, BLUE, INR)
        L = lambda gid: h.cell(r, 2 + gids.index(gid)).column_letter
        ca, cb = len(gids) + 2, len(gids) + 3
        _cell(h, r, ca, f'=IF(COUNT({L("A")}{r},{L("RP")}{r},{L("RM")}{r})=3,{L("A")}{r}+{L("RP")}{r}+{L("RM")}{r},"")', BOLD, INR)
        _cell(h, r, cb, f'=IF(COUNT({L("B")}{r},{L("RP")}{r},{L("RM")}{r})=3,{L("B")}{r}+{L("RP")}{r}+{L("RM")}{r},"")', BOLD, INR)
    if days:
        lastr = 3 + len(days)
        ch = LineChart()
        ch.title = "Scenario totals by run date (₹)"
        ch.y_axis.title, ch.x_axis.title = "₹", "Run date"
        ch.add_data(Reference(h, min_col=len(gids) + 2, max_col=len(gids) + 3, min_row=3, max_row=lastr),
                    titles_from_data=True)
        ch.set_categories(Reference(h, min_col=1, min_row=4, max_row=lastr))
        ch.x_axis.number_format = "dd-mmm"
        ch.roundedCorners = False
        ch.legend.overlay = False
        ch.title.overlay = False
        ch.x_axis.title.overlay = False
        ch.y_axis.title.overlay = False
        ch.x_axis.delete = False
        ch.y_axis.delete = False
        ch.height, ch.width = 9, 20
        h.add_chart(ch, f"A{lastr + 3}")
    h.freeze_panes = "B4"

    # ---- Run Log
    lg["A1"] = f"Searches made on {run_day}"; lg["A1"].font = TITLE
    for i, line in enumerate(log, start=3):
        lg.cell(i, 1, line).font = BLACK
    lg.column_dimensions["A"].width = 110

    wb.save(path)
