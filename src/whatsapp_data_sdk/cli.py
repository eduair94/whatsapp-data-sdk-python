"""The command ``uvx whatsapp-data-sdk``: local MCP server and balance of the key."""

from __future__ import annotations

from .config import PROXY_BASE_URL, SDK_VERSION
from .local_cli import LocalApp, run_cli

APP = LocalApp(
    name="whatsapp-data-sdk",
    version=SDK_VERSION,
    title="WhatsApp Data API",
    mcp_url="https://whatsapp-mcp.checkleaked.com/mcp",
    usage_url=PROXY_BASE_URL + "/usage",
    key_header="x-rapidapi-key",
    key_env=("WHATSAPP_API_KEY", "WA_API_KEY"),
    key_url="https://whatsapp.checkleaked.cc/pricing",
)


def main() -> int:
    return run_cli(APP)
