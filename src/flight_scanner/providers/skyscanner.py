"""Skyscanner Travel API (partners only): Flights Live Prices v3.

Docs: https://developers.skyscanner.net/docs/flights-live-prices/overview
Auth: `x-api-key` header.
"""
from __future__ import annotations

import os
import time

from ..models import Fare, Query
from .base import Provider

BASE = "https://partners.api.skyscanner.net/apiservices/v3/flights/live/search"


class Skyscanner(Provider):
    name = "skyscanner"
    key_env = "SKYSCANNER_API_KEY"

    def search(self, query: Query) -> list[Fare]:
        headers = {"x-api-key": self.api_key}
        body = {
            "query": {
                "market": os.environ.get("SKYSCANNER_MARKET", "US"),
                "locale": os.environ.get("SKYSCANNER_LOCALE", "en-US"),
                "currency": query.currency,
                "queryLegs": [
                    {
                        "originPlaceId": {"iata": query.origin},
                        "destinationPlaceId": {"iata": query.destination},
                        "date": {
                            "year": query.depart.year,
                            "month": query.depart.month,
                            "day": query.depart.day,
                        },
                    }
                ],
                "adults": query.adults,
                "cabinClass": "CABIN_CLASS_ECONOMY",
            }
        }
        resp = self.client.post(f"{BASE}/create", json=body, headers=headers)
        resp.raise_for_status()
        data = resp.json()
        # Poll until results are complete (or a few tries pass).
        for _ in range(5):
            if data.get("status") == "RESULT_STATUS_COMPLETE":
                break
            token = data.get("sessionToken")
            if not token:
                break
            time.sleep(1)
            resp = self.client.post(f"{BASE}/poll/{token}", headers=headers)
            resp.raise_for_status()
            data = resp.json()
        return self._parse(query, data)

    def _parse(self, query: Query, data: dict) -> list[Fare]:
        itineraries = data.get("content", {}).get("results", {}).get("itineraries", {})
        fares = []
        for itin_id, itin in itineraries.items():
            for option in itin.get("pricingOptions", []):
                price = option.get("price", {})
                amount = price.get("amount")
                if amount is None:
                    continue
                # Skyscanner returns prices in thousandths of the currency unit.
                value = int(amount) / 1000 if price.get("unit") == "PRICE_UNIT_MILLI" else float(amount)
                fares.append(
                    Fare(self.name, query.origin, query.destination, query.depart,
                         value, query.currency, summary=itin_id)
                )
        return fares
