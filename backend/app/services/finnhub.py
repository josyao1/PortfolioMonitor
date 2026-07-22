import httpx

from app import config


class FinnhubError(Exception):
    """Raised when a Finnhub quote fetch fails or returns no usable price."""


def fetch_quote(ticker: str) -> float:
    """Fetch the current price for one ticker from Finnhub. Raises FinnhubError on failure."""
    try:
        response = httpx.get(
            "https://finnhub.io/api/v1/quote",
            params={"symbol": ticker, "token": config.FINNHUB_API_KEY},
            timeout=5.0,
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise FinnhubError(f"Finnhub request failed for {ticker}: {exc}") from exc

    price = response.json().get("c")
    # Finnhub returns c=0 for an unrecognized symbol rather than an HTTP error.
    if not price:
        raise FinnhubError(f"Finnhub returned no price for {ticker}")
    return float(price)
