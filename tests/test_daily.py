import csv
import json

import httpx
import respx
from openpyxl import load_workbook

from flight_scanner import daily


def offer(price, legs):
    return {"price": price, "total_duration": 100, "flights": [
        {"airline": "X", "flight_number": f"X {i}",
         "departure_airport": {"id": a, "time": dt}, "arrival_airport": {"id": b, "time": at}}
        for i, (a, b, dt, at) in enumerate(legs)]}


def fake(request):
    p = dict(request.url.params)
    o, d = p["departure_id"], p["arrival_id"]
    if (o, d) == ("IXR", "BOM"):
        return httpx.Response(200, json={"best_flights": [offer(100, [("IXR", "BOM", "2099-01-01 10:00", "2099-01-01 12:00")])]})
    if (o, d) == ("BOM", "DMM"):
        return httpx.Response(200, json={"other_flights": [
            offer(50, [("BOM", "DMM", "2099-01-01 13:00", "2099-01-01 15:00")]),   # too tight, dropped
            offer(300, [("BOM", "DMM", "2099-01-01 20:00", "2099-01-01 22:00")])]})
    if (o, d) == ("IXR", "MED"):
        return httpx.Response(200, json={"other_flights": [offer(250, [("IXR", "MED", "2099-01-02 09:00", "2099-01-02 20:50")])]})
    if d == "IXR":
        return httpx.Response(200, json={"other_flights": [offer(80, [(o, "IXR", "2099-02-01 09:00", "2099-02-01 18:00")])]})
    return httpx.Response(200, json={"error": "Google Flights hasn't returned any results for this query."})


PLAN = {"currency": "INR", "fee_per_ticket": 10, "coupon_discount": 0, "min_self_transfer_minutes": 240,
        "groups": [
            {"id": "A", "name": "A", "who": "Both", "adults": 2, "kind": "self_transfer",
             "origin": "IXR", "destination": "DMM", "hubs": ["BOM", "HYD"], "dates": ["2099-01-01"]},
            {"id": "B", "name": "B", "who": "Both", "adults": 2, "kind": "single",
             "origin": "IXR", "destination": "MED", "dates": ["2099-01-02", "2000-01-01"]},
            {"id": "RP", "name": "RP", "who": "Papa", "adults": 1, "kind": "single",
             "origin": "DMM", "destination": "IXR", "dates": ["2099-02-01"]},
            {"id": "RM", "name": "RM", "who": "Mummy", "adults": 1, "kind": "single",
             "origin": "DXB", "destination": "IXR", "dates": ["2099-02-01"]}]}


@respx.mock
def test_daily_end_to_end(tmp_path, monkeypatch):
    monkeypatch.setenv("SERPAPI_API_KEY", "test")
    respx.get(daily.URL).mock(side_effect=fake)
    (tmp_path / "plan.json").write_text(json.dumps(PLAN))
    (tmp_path / "coupons.json").write_text(json.dumps([{
        "where": "X", "code": "C1", "offer": "10%", "conditions": "-", "valid": "-", "source_type": "Official",
        "pct": 0.1, "flat": None, "cap": 50, "min_booking": None, "status": "-", "url": "https://example.com"}]))
    out = tmp_path / "reports"
    daily.main(["--plan", str(tmp_path / "plan.json"), "--coupons", str(tmp_path / "coupons.json"),
                "--out", str(out)])

    hist = list(csv.DictReader(open(out / "history.csv")))
    best = {r["group"]: float(r["fare"]) for r in hist}
    # A: 100 + 300 (the 50 fare leaves only 1h to transfer); B skips the past date
    assert best == {"A": 400, "B": 250, "RP": 80, "RM": 80}
    # fees: A 2 pax x 2 tickets x 10; B 2 x 1 x 10
    assert {r["group"]: float(r["total_incl_fees"]) for r in hist}["A"] == 440

    wb = load_workbook(out / "Flight_Fares_latest.xlsx")
    assert wb.sheetnames == ["Summary", "Comparison", "Coupons", "Price History", "Assumptions & Sources", "Run Log"]
    assert wb["Summary"]["D5"].value == "A-1" and wb["Summary"]["D8"].value == "B-1"
    log = [c.value for c in wb["Run Log"]["A"] if c.value]
    assert any("HYD-DMM" in l and "hasn't returned" in l for l in log)

    # a second run on the same day replaces that day's history rows instead of duplicating them
    daily.main(["--plan", str(tmp_path / "plan.json"), "--coupons", str(tmp_path / "coupons.json"),
                "--out", str(out)])
    assert len(list(csv.DictReader(open(out / "history.csv")))) == 4
