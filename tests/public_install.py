"""Smoke-test the published uvx command straight from the README."""
import asyncio
import json
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    readme = Path(__file__).resolve().parents[1] / "README.md"
    config = json.loads(readme.read_text().split("```json")[1].split("```")[0])
    params = StdioServerParameters(**config["mcpServers"]["batchbrief"])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as client:
            await client.initialize()
            assert [tool.name for tool in (await client.list_tools()).tools] == ["plan_batch"]
            result = await client.call_tool(
                "plan_batch",
                arguments={"provider": "github_search", "targets": [450, 50, 150, 40]},
            )
            assert not result.isError
            data = result.structuredContent or json.loads(result.content[0].text)
            assert (data["requests"], data["baseline_requests"]) == (9, 24)
            assert data["allocate"] == 0
            print("Public installation, MCP discovery and README example passed")


asyncio.run(asyncio.wait_for(main(), 120))
