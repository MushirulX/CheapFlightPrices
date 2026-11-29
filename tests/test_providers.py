from datetime import date

import httpx
import respx

from flight_scanner.providers.serpapi import URL as SERP_URL, SerpApiGoogleFlights
from flight_scanner.providers.skyscanner import BASE as SKY_BASE, Skyscanner
from flight_scanner.scanner import scan


@respx.mock
def test_skyscanner_parses_milli_prices():
    respx.post(f"{SKY_BASE}/create").mock(return_value=httpx.Response(200, json={
        "status": "RESULT_STATUS_COMPLETE",
        "content": {"results": {"itineraries": {
            "a": {"pricingOptions": [{"price": {"amount": "123450", "unit": "PRICE_UNIT_MILLI"}}]},
            "b": {"pricingOptions": [{"price": {"amount": "99000", "unit": "PRICE_UNIT_MILLI"}}]},
        }}},
    }))
    fares = scan(Skyscanner(), "lhr", "jfk", date(2027, 1, 10), days=1)
    assert [f.price for f in fares] == [99.0]


@respx.mock
def test_serpapi_picks_cheapest_per_day():
    respx.get(SERP_URL).mock(return_value=httpx.Response(200, json={
        "best_flights": [{"price": 300, "flights": [{"airline": "BA"}]}],
        "other_flights": [{"price": 250, "flights": [{"airline": "VS"}]}],
    }))
    fares = scan(SerpApiGoogleFlights(), "LHR", "JFK", date(2027, 1, 10), days=2)
    assert len(fares) == 2
    assert all(f.price == 250 and f.summary == "VS" for f in fares)
