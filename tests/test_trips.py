from flight_scanner.models import Fare
from flight_scanner.trips import price_trips


class FakeProvider:
    def search(self, q):
        return [Fare("fake", q.origin, q.destination, q.depart, 100.0 + q.depart.day, "INR")]


def test_totals_per_person_with_fees_and_coupon():
    cfg = {"fee_per_ticket": 10, "coupon_discount": 5, "legs": [
        {"traveller": "A", "origin": "IXR", "destination": "DMM", "from": "2026-12-24", "to": "2026-12-24"},
        {"traveller": "A", "origin": "DXB", "destination": "IXR", "from": "2027-03-12", "to": "2027-03-16"},
    ]}
    r = price_trips(cfg, FakeProvider())
    # 124+10 and cheapest of days 12..16 -> 112+10
    assert r["per_person"]["A"] == 256
    assert r["grand_total"] == 251
