import os

from dotenv import load_dotenv

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL", "")
SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
SUPABASE_ANON_KEY = os.getenv("SUPABASE_ANON_KEY", "")

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

FINNHUB_API_KEY = os.getenv("FINNHUB_API_KEY", "")

MCP_SERVER_URL = os.getenv("MCP_SERVER_URL", "http://localhost:8000/mcp")

# v1: single hardcoded user until auth (build step 5). Tools scope every
# query to this auth.users uuid instead of taking a user_id parameter.
DEV_USER_ID = os.getenv("DEV_USER_ID", "")
