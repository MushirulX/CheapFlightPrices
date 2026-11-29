from __future__ import annotations

import os

from .base import Provider
from .serpapi import SerpApiGoogleFlights
from .skyscanner import Skyscanner

PROVIDERS: dict[str, type[Provider]] = {
    "skyscanner": Skyscanner,
    "serpapi": SerpApiGoogleFlights,
}


def get_provider(name: str | None = None) -> Provider:
    name = name or os.environ.get("FLIGHT_PROVIDER", "skyscanner")
    try:
        return PROVIDERS[name]()
    except KeyError:
        raise SystemExit(f"Unknown provider {name!r}; choose from {sorted(PROVIDERS)}")
