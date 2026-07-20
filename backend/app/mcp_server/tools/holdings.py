from fastmcp.exceptions import ToolError

from app import config
from app.mcp_server.server import mcp
from app.services.supabase_client import get_supabase


@mcp.tool()
def get_holdings(ticker: str | None = None) -> dict:
    # PATTERN: the docstring below is the entire "when should Claude call
    # this" interface: what it does, what it returns, what it does NOT do
    # (pointing to the neighboring tool), and what the parameter means.
    """Get the user's current Roth IRA holdings.

    Returns positions rolled up by ticker (total shares, average cost per
    share, asset class) with the individual purchase lots behind each one.
    Use this whenever you need to know what the user owns. It contains no
    current prices or market values — use get_live_prices for those.

    Args:
        ticker: Optional. Limit the result to a single ticker, e.g. "VOO".
    """
    # PATTERN: fail forward on misconfiguration. Must be ToolError — fastmcp
    # masks any other exception's message from the client, so Claude would
    # only see "Error calling tool". ToolError text is passed through.
    if not config.DEV_USER_ID:
        raise ToolError("Server is missing DEV_USER_ID; holdings cannot be looked up.")

    # PATTERN: Supabase query. .table().select().eq() chains; the
    # "securities(name, asset_class)" selector is a join through the
    # ticker foreign key. Every user-owned table gets the same
    # .eq("user_id", config.DEV_USER_ID) scoping (never a model-supplied
    # user id).
    query = (
        get_supabase()
        .table("holdings")
        .select("ticker, shares, cost_per_share, purchased_at, securities(name, asset_class)")
        .eq("user_id", config.DEV_USER_ID)
        .order("purchased_at")
    )
    if ticker is not None:
        query = query.eq("ticker", ticker.upper())
    rows = query.execute().data

    # PATTERN: reshape raw rows into what the model can best reason over —
    # here, lots rolled up into per-ticker positions, keeping the lots
    # nested for cost-basis questions.
    positions: dict[str, dict] = {}
    for row in rows:
        pos = positions.setdefault(
            row["ticker"],
            {
                "ticker": row["ticker"],
                "name": row["securities"]["name"],
                "asset_class": row["securities"]["asset_class"],
                "total_shares": 0.0,
                "total_cost": 0.0,
                "lots": [],
            },
        )
        shares = float(row["shares"])
        cost = float(row["cost_per_share"])
        pos["total_shares"] += shares
        pos["total_cost"] += shares * cost
        pos["lots"].append(
            {"shares": shares, "cost_per_share": cost, "purchased_at": row["purchased_at"]}
        )
    for pos in positions.values():
        pos["avg_cost_per_share"] = round(pos["total_cost"] / pos["total_shares"], 4)
        pos["total_cost"] = round(pos["total_cost"], 2)

    # PATTERN: fail forward on empty results — tell Claude what the
    # emptiness means and what to do about it, instead of returning [] and
    # letting it guess.
    if not positions:
        return {
            "positions": [],
            "note": (
                f"No holdings found for ticker {ticker!r}."
                if ticker
                else "No holdings recorded yet. The user needs to add their purchase lots before portfolio questions can be answered."
            ),
        }

    # PATTERN: return a dict; FastMCP serializes it to JSON for the model.
    # A "note" field is a place to speak to Claude directly (caveats,
    # staleness, units).
    return {
        "positions": list(positions.values()),
        "note": "Share counts and cost basis are user-entered; values reflect manual entry, not a brokerage feed.",
    }
