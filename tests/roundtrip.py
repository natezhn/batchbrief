import asyncio
import json
import shutil
import subprocess
import sys
import time

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    p = (
        StdioServerParameters(command=sys.executable, args=[sys.argv[1]])
        if len(sys.argv) > 1
        else StdioServerParameters(command=shutil.which("batchbrief-mcp"))
    )
    async with stdio_client(p) as (read, write):
        async with ClientSession(read, write) as client:
            await client.initialize()
            tools = (await client.list_tools()).tools
            assert len(tools) == 1 and tools[0].annotations.readOnlyHint
            now = int(time.time())
            gh = dict(
                provider="github_search",
                targets=[150, 240],
                remaining=5,
                limit=10,
                reset=now + 50,
                observed_at=now,
            )
            so = dict(
                provider="stackexchange_search",
                targets=[100],
                limit=300,
                remaining=299,
                observed_at=now,
            )
            for args, expected in [
                (gh, "split"),
                (so, "fits"),
                (dict(so, retry_after=30), "wait"),
                (dict(gh, observed_at=now - 40), "unknown"),
            ]:
                r = await client.call_tool("plan_batch", arguments=args)
                assert not r.isError, r.content
                data = r.structuredContent or json.loads(r.content[0].text)
                cli = json.loads(
                    subprocess.check_output(
                        ["batchbrief"], input=json.dumps(args).encode()
                    )
                )
                assert cli["action"] == data["action"] == expected
                assert cli["allocate"] == data["allocate"]
            for invalid in (True, -1, "bad"):
                assert (
                    await client.call_tool(
                        "plan_batch", arguments=dict(gh, remaining=invalid)
                    )
                ).isError
            print("MCP and CLI parity, time handling and malformed inputs passed")


asyncio.run(asyncio.wait_for(main(), 30))
