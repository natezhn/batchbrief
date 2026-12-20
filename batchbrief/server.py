from typing import Literal

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import StrictInt

from .core import plan

server = FastMCP(
    "BatchBrief",
    instructions="Only use numeric quota fields. Never send credentials, full headers, query text or URLs. This tool never reserves quota.",
)


@server.tool(
    annotations=ToolAnnotations(
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=False,
        openWorldHint=False,
    )
)
def plan_batch(
    provider: Literal["github_search", "stackexchange_search"],
    targets: list[StrictInt],
    remaining: StrictInt | None = None,
    limit: StrictInt | None = None,
    observed_at: StrictInt | None = None,
    reset: StrictInt | None = None,
    retry_after: StrictInt | None = None,
    status: StrictInt = 200,
    reserve: StrictInt = 1,
    committed: StrictInt = 0,
    page_size: StrictInt = 30,
    max_page_size: StrictInt = 100,
    strategy: Literal["priority", "most_complete"] = "priority",
) -> dict:
    """Plan 1-25 NEW searches sharing one quota. Targets are desired result counts. Default respects list priority. most_complete reorders jobs to fully budget as many targets as possible. GitHub issues/repos only, use search remaining, limit and reset epoch seconds. Stack Exchange anonymous advanced search uses quota_remaining, quota_max and backoff as retry_after seconds. observed_at is Unix seconds at receipt, valid 30 seconds. Pass outstanding calls as committed. No observation gives estimates only. Never treat a plan as permission to retry."""
    return plan(**locals())


def main():
    server.run(transport="stdio")
