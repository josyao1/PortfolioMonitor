# The shared FastMCP instance. Tool modules import `mcp` from here and
# register themselves with @mcp.tool().
#
# How registration maps to what Claude sees:
#   - function name        -> tool name
#   - docstring            -> tool description (the main thing Claude uses
#                             to decide when and how to call it)
#   - typed parameters     -> the tool's JSON input schema
#   - return value         -> the tool result text Claude reads
from fastmcp import FastMCP

mcp = FastMCP(name="portfolio-monitor")
