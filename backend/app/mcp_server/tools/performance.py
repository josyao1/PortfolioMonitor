from app.mcp_server.server import mcp
from app.services.supabase_client import get_supabase


@mcp.tool()
def get_performance():
    """TODO(you): description."""
    # TODO(you): portfolio_snapshots line vs benchmark_prices (S&P), over
    # a caller-chosen window.
    raise NotImplementedError
