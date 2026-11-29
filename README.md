# CheapFlightPrices

Searches a range of departure dates on one route and lists the cheapest fare for each day.

## Providers

| Provider | `--provider` | Key env var | Notes |
|---|---|---|---|
| Skyscanner Flights Live Prices | `skyscanner` (default) | `SKYSCANNER_API_KEY` | Partner-only API; apply at partners.skyscanner.net |
| Google Flights via SerpApi | `serpapi` | `SERPAPI_API_KEY` | Self-serve signup with a free tier |

## Usage

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
export SERPAPI_API_KEY=...   # or SKYSCANNER_API_KEY
flight-scan LHR JFK 2027-01-10 --days 14 --provider serpapi --max-price 400
pytest
```
