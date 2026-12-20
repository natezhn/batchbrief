# BatchBrief

**Which jobs can finish with the API calls I have left?** Give BatchBrief the target size for each new search, observed quota and outstanding commitments. It returns one ordered plan, the minimum page count for each reachable target and the smallest fixed page size that achieves that count.

Runs locally with no credentials, retries, telemetry or network calls during planning. Designed for a single orchestrator splitting a shared budget. It cannot reserve capacity across independent workers.

## Plan paginated searches under an API rate limit

[Official MCP Registry](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.natezhn%2Fbatchbrief/versions/latest) · [Release and checksums](https://github.com/natezhn/batchbrief/releases/tag/v0.1.0) · [Agent Skill](skills/batchbrief/SKILL.md)

Choose one client setup below. Both use [uv](https://docs.astral.sh/uv/) to launch the local MCP server. Initial setup downloads the published wheel and dependencies.

**Codex**

```sh
codex mcp add batchbrief -- uvx --from 'batchbrief[mcp] @ https://github.com/natezhn/batchbrief/releases/download/v0.1.0/batchbrief-0.1.0-py3-none-any.whl' batchbrief-mcp
```

**Claude Code**

```sh
claude mcp add --transport stdio batchbrief -- uvx --from 'batchbrief[mcp] @ https://github.com/natezhn/batchbrief/releases/download/v0.1.0/batchbrief-0.1.0-py3-none-any.whl' batchbrief-mcp
```

**Optional Agent Skill**

The [skill](skills/batchbrief/SKILL.md) explains when to use `plan_batch`, how to interpret the result and how to run a CLI example without configuring MCP. Review the instructions before installing.

```sh
npx skills add natezhn/batchbrief --skill batchbrief
```

The third-party [skills CLI](https://skills.sh/docs/faq) collects anonymous installation metrics by default. Set `DISABLE_TELEMETRY=1` to opt out. BatchBrief sends no usage data.


## Use with an MCP client

Download [batchbrief.mcpb](https://github.com/natezhn/batchbrief/releases/download/v0.1.0/batchbrief.mcpb) and open it in a client supporting MCPB 0.4 with the uv runtime. Initial setup downloads dependencies. For other stdio clients, use this configuration with [uv](https://docs.astral.sh/uv/) installed.

```json
{
  "mcpServers": {
    "batchbrief": {
      "command": "uvx",
      "args": [
        "--from",
        "batchbrief[mcp] @ https://github.com/natezhn/batchbrief/releases/download/v0.1.0/batchbrief-0.1.0-py3-none-any.whl",
        "batchbrief-mcp"
      ]
    }
  }
}
```

Try asking your agent

> Use plan_batch to estimate the number of GitHub issue search calls for four queries targeting 450, 50, 150 and 40 results. Compare with 30 results per page. Do not send any searches.

The estimate is 9 calls instead of 24. This assumes enough matches and the ability to choose a page size up to 100. If you already use 100, the benefit comes from ordering jobs and reducing excess page capacity.

## CLI

Install in a Python 3.11+ virtual environment. The CLI has no runtime dependencies.

    python -m pip install https://github.com/natezhn/batchbrief/releases/download/v0.1.0/batchbrief-0.1.0-py3-none-any.whl
    echo '{"provider":"github_search","targets":[450,50,150,40]}' | batchbrief

This returns the cost estimate with zero allocation because no observation was provided. Try this simulated quota in Python to compare priorities.

    from batchbrief.core import plan
    for strategy in ["priority", "most_complete"]:
        r = plan("github_search", [450,50,150,40], strategy=strategy,
                 limit=10, remaining=5, observed_at=100, now=100, reset=145)
        print(strategy, r["fully_budgeted"], r["jobs"])

Four calls remain after reserving one. Priority order starts the largest job. The second strategy fully funds the other three instead. Use priority order when high-value jobs matter more than the number completed.

## Agent instructions

Use plan_batch once for 1–25 fresh searches under one shared quota. Send numeric counters only, never raw headers, URLs, tokens or query strings. The client or model may process tool inputs. No live observation is needed to estimate calls.

| Input | Meaning |
| --- | --- |
| provider | github_search for issue or repository search, stackexchange_search for anonymous advanced search on one site |
| targets | Desired results per job in priority order. Each job starts on page one. |
| limit, remaining | GitHub search bucket x-ratelimit-limit and x-ratelimit-remaining, or Stack Exchange quota_max and quota_remaining |
| observed_at, reset | Unix seconds at response receipt and GitHub x-ratelimit-reset. Omit reset on Stack Exchange. |
| status, retry_after | Actual HTTP status and numeric Retry-After delay in seconds, or Stack Exchange method backoff in seconds. Carry forward any active cooldown. |
| reserve, committed | Keep one spare call by default. Subtract outstanding calls missing from the observed balance. |
| page_size, max_page_size | Baseline for comparison (30) and permitted upper bound (100) |
| strategy | priority or most_complete |

Only use fresh counters from the correct bucket. The 30-second freshness limit is our conservative default. Check the resource yourself since GitHub code search may have the same numeric limit. A missing, stale or contradictory observation cannot yield a positive allocation. Results outside the accessible search cap require a narrower query. When action is partition_query, review unreachable counts before using partial allocations.

Job IDs start at one and reference original input order. Keep the same page size within a job. Fetch serially, respect secondary throttles and check counters after every response. Stop early on missing next links or has_more=false. The budget does not guarantee elapsed time, results, stable ordering, or immunity from throttling. A wait time is an earliest recheck. Stop on repeated errors. Never use the planner to restart a partially completed query automatically.

Rules checked December 20, 2026. [GitHub search](https://docs.github.com/en/rest/search/search), [GitHub throttling](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api), [Stack Exchange paging](https://api.stackexchange.com/docs/paging), [anonymous access](https://api.stackexchange.com/docs), [method backoff](https://api.stackexchange.com/docs/throttle).

[Report an issue](https://github.com/natezhn/batchbrief/issues/new) with synthetic counts, expected behavior and actual results. Omit credentials and private query details. See [usage terms](NOTICE.txt).

## Related local tools

- [WheelBrief](https://github.com/natezhn/wheelbrief) · Check Python wheel compatibility before a dependency upgrade
- [BucketBrief](https://github.com/natezhn/bucketbrief) · Compare Cloudflare R2 and Backblaze B2 storage costs
