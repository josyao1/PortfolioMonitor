from fastapi import FastAPI

from app.mcp_server import mcp

# The MCP endpoint lives inside this same FastAPI process (v1 decision).
# http_app() carries its own lifespan (session manager startup/shutdown),
# which FastAPI must adopt or streamable HTTP requests will hang.
mcp_app = mcp.http_app(path="/mcp")

app = FastAPI(title="Portfolio Monitor API", lifespan=mcp_app.lifespan)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


# Mounted at the root and declared last, so it only catches paths no
# FastAPI route matched. Serves the MCP endpoint at exactly /mcp
# (matching MCP_SERVER_URL).
app.mount("", mcp_app)
