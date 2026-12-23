import re
from dataclasses import dataclass
from datetime import datetime

_AIRPORT = re.compile(r"[A-Z]{3}")
_WHEN = re.compile(r"\d{4}-(0[1-9]|1[0-2])(-(0[1-9]|[12]\d|3[01]))?")


@dataclass(frozen=True)
class Route:
    """One trip to watch. `depart` is a day (2027-02-14) or a whole month (2027-02)."""

    origin: str
    destination: str
    depart: str
    currency: str = "USD"

    def __post_init__(self):
        for field in ("origin", "destination", "currency"):
            code = getattr(self, field).upper()
            if not _AIRPORT.fullmatch(code):
                raise ValueError(f"{field} must be a 3-letter code, got {getattr(self, field)!r}")
            object.__setattr__(self, field, code)
        if self.origin == self.destination:
            raise ValueError("origin and destination are the same")
        if not _WHEN.fullmatch(self.depart):
            raise ValueError(f"depart must look like 2027-02 or 2027-02-14, got {self.depart!r}")

    def __str__(self):
        return f"{self.origin} -> {self.destination}, {self.depart}"


@dataclass(frozen=True)
class Fare:
    price: float
    airline: str
    departs_at: datetime
    stops: int
    link: str = ""
