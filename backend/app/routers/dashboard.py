from fastapi import APIRouter

from app.mcp_server.tools.allocation import compute_allocation, compute_drift
from app.mcp_server.tools.holdings import get_holdings
from app.mcp_server.tools.prices import get_live_prices

router = APIRouter(prefix="/api", tags=["dashboard"])


@router.get("/dashboard")
def get_dashboard() -> dict:
    """Everything the dashboard needs in one call: total value, holdings
    priced at market value, and drift per asset class. Composes the same
    MCP tool functions the chat agent calls — the dashboard and chat read
    the same numbers, they just render them differently.
    """
    holdings = get_holdings()
    allocation = compute_allocation()
    drift = compute_drift()
    prices = get_live_prices()

    name_by_ticker = {p["ticker"]: p["name"] for p in holdings["positions"]}
    shares_by_ticker = {p["ticker"]: p["total_shares"] for p in holdings["positions"]}
    price_by_ticker = {p["ticker"]: p["price"] for p in prices["prices"]}

    positions = [
        {
            "ticker": row["ticker"],
            "name": name_by_ticker.get(row["ticker"], row["ticker"]),
            "shares": shares_by_ticker.get(row["ticker"]),
            "price": price_by_ticker.get(row["ticker"]),
            "value": row["market_value"],
            "pct": row["pct"],
        }
        for row in allocation["by_ticker"]
    ]

    return {
        "total_value": allocation.get("total_value"),
        "positions": positions,
        "drift_by_asset_class": drift["by_asset_class"],
        "note": allocation.get("note"),
    }
