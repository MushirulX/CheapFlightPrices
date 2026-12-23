"""Decides whether a price is worth telling someone about."""

from statistics import median

MIN_HISTORY = 3  # fewer checks than this say nothing about what is normal
DROP = 0.10


def reasons(price: float, past: list[float], target: float | None = None) -> list[str]:
    """Why this price is worth a look. Empty means it isn't."""
    found = []
    if target is not None and price <= target:
        found.append(f"at or under your target of {target:.2f}")
    if len(past) >= MIN_HISTORY:
        if price < min(past):
            found.append(f"lowest of {len(past) + 1} checks")
        usual = median(past)
        if price <= usual * (1 - DROP):
            found.append(f"{1 - price / usual:.0%} below the usual {usual:.2f}")
    return found
