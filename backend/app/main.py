from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.mcp_server import mcp
from app.routers import dashboard_router

# The MCP endpoint lives inside this same FastAPI process (v1 decision).
# http_app() carries its own lifespan (session manager startup/shutdown),
# which FastAPI must adopt or streamable HTTP requests will hang.
mcp_app = mcp.http_app(path="/mcp")

app = FastAPI(title="Portfolio Monitor API", lifespan=mcp_app.lifespan)

# v1: single dev user, no auth yet (build step 5) — the frontend origin
# is the only thing that needs allowing, not per-user access control.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:5174"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(dashboard_router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


# Mounted at the root and declared last, so it only catches paths no
# FastAPI route matched. Serves the MCP endpoint at exactly /mcp
# (matching MCP_SERVER_URL).
app.mount("", mcp_app)
