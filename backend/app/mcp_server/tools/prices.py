from app.mcp_server.server import mcp
from app.services.supabase_client import get_supabase

# Finnhub fetch + price_cache read/write probably belong in
# app/services/finnhub.py so the cron and other tools can reuse them —
# create it when you build this.


@mcp.tool()
def get_live_prices():
    """TODO(you): description."""
    # TODO(you): check price_cache (fresh = fetched_at within ~1 min),
    # hit Finnhub on miss, fall back to stale cache with a flag on API failure.
    raise NotImplementedError
