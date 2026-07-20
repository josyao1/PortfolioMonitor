# Importing these modules is what registers their @mcp.tool() functions.
# A tool file that isn't imported here silently doesn't exist.
from app.mcp_server.tools import (  # noqa: F401
    allocation,
    contributions,
    holdings,
    performance,
    prices,
)
