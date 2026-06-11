import os
from langchain_mcp_adapters.client import MultiServerMCPClient


async def init_mcp_servers(logger):
    mcp_clients = MultiServerMCPClient(
        {
            "slack": {
                "command": "npx",
                "args": ["-y", "slack-mcp-server"],
                "transport": "stdio",
                "env": {
                    "PATH": os.environ.get("PATH", ""),
                    "NPM_CONFIG_CACHE": "/home/appuser/.npm",
                    "SLACK_MCP_XOXB_TOKEN": os.getenv("SLACK_MCP_XOXB_TOKEN", ""),
                    "SLACK_MCP_CHANNELS_TYPES": "public_channel",
                    "SLACK_MCP_CHANNELS_FILTER": "internal",
                    "SLACK_MCP_ADD_MESSAGE_TOOL": "true",
                },
            }
        }
    )

    tools = await mcp_clients.get_tools()

    logger.info(f"Successfully loaded {len(tools)} MCP tools.")

    return mcp_clients, tools
