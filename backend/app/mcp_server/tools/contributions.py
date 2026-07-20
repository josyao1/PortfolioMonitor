from app.mcp_server.server import mcp
from app.services.supabase_client import get_supabase


@mcp.tool()
def check_contribution_room():
    """TODO(you): description."""
    # TODO(you): $7,000 2026 limit minus sum(contributions) for a tax_year.
    # Decide: which tax year does it default to, and can the caller pick?
    raise NotImplementedError
