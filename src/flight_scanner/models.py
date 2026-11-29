from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Query:
    origin: str  # IATA code, e.g. "LHR"
    destination: str  # IATA code, e.g. "JFK"
    depart: date
    adults: int = 1
    currency: str = "USD"


@dataclass(frozen=True)
class Fare:
    provider: str
    origin: str
    destination: str
    depart: date
    price: float
    currency: str
    summary: str = ""
