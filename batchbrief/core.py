"""Pure planning logic. No credentials, requests, retries, sleeps or shared state."""

import time

SOURCES = {
    "github_search": [
        "https://docs.github.com/en/rest/search/search",
        "https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api",
    ],
    "stackexchange_search": [
        "https://api.stackexchange.com/docs/paging",
        "https://api.stackexchange.com/docs/throttle",
        "https://api.stackexchange.com/docs",
    ],
}
FRESH = 30


def integer(value, low=0, high=10**10):
    if type(value) is not int or not low <= value <= high:
        raise ValueError("Expected integer within the supported range.")
    return value


def plan(
    provider,
    targets,
    *,
    remaining=None,
    limit=None,
    observed_at=None,
    reset=None,
    retry_after=None,
    status=200,
    reserve=1,
    committed=0,
    page_size=30,
    max_page_size=100,
    strategy="priority",
    now=None,
):
    """Each row is a separate fresh query. Request counts assume enough matches."""
    if strategy not in ("priority", "most_complete"):
        raise ValueError("Invalid strategy")
    if provider not in SOURCES:
        raise ValueError("Unsupported provider")
    github = provider == "github_search"
    if type(targets) is not list or not 1 <= len(targets) <= 25:
        raise ValueError("Supply 1 to 25 result counts in priority order")
    for target in targets:
        integer(target, 1, 10**6)
    for value in [remaining, limit, observed_at, reset, retry_after]:
        if value is not None:
            integer(value)
    integer(status, 100, 599)
    integer(reserve)
    integer(committed)
    integer(max_page_size, 1, 100)
    integer(page_size, 1, max_page_size)
    now = int(time.time()) if now is None else integer(now)
    if not github and reset is not None:
        raise ValueError("Stack Exchange has no supported reset field")
    if limit == 0 or (
        limit is not None and remaining is not None and remaining > limit
    ):
        raise ValueError("Inconsistent quota values")
    if github and limit is not None and limit not in (10, 30):
        raise ValueError("Expected GitHub search bucket, not core or code search")

    def pages(n, size):
        return (n + size - 1) // size

    rows = []
    baseline = 0
    for i, n in enumerate(targets):
        # Cap at 25 pages for anonymous Stack Exchange access.
        capped = min(n, 1000 if github else 25 * max_page_size)
        size = min(max_page_size, capped)
        needed = pages(capped, size)
        size = pages(capped, needed)
        baseline += pages(capped, page_size)
        rows.append(
            dict(job=i + 1, page_size=size, requests=needed, unreachable=n - capped)
        )
    needed = sum(r["requests"] for r in rows)
    result = dict(
        provider=provider,
        strategy=strategy,
        requests=needed,
        baseline_requests=baseline
        if github or all(pages(n, page_size) <= 25 for n in targets)
        else None,
        jobs=rows,
        sources=SOURCES[provider],
        as_of=now,
        scope="One shared primary budget. Send serially, recheck after each response. Stop at end of results.",
    )
    if result["baseline_requests"] is not None:
        result["fewer_requests"] = baseline - needed

    def stop(action, reason, until=None):
        result.update(action=action, reason=reason, allocate=0, deferred=needed)
        if until is not None:
            result["recheck_at"] = until
        return result

    if status == 401 or (status == 403 and not retry_after and remaining != 0):
        return stop(
            "stop",
            "Check permissions or secondary throttle. Do not auto-retry. For secondary limits wait at least 60 seconds.",
        )
    if status not in (200, 403, 429):
        return stop("stop", "Unexpected response status")
    if observed_at is None or observed_at > now:
        return stop("unknown", "Supply a valid observation time")
    if retry_after or status == 429 or status == 403:
        until = observed_at + (retry_after or 60)
        if remaining == 0 and reset is not None:
            until = max(until, reset)
        if until > now:
            return stop("wait", "Throttle or provider backoff", until)
        return stop("unknown", "Recheck after throttle")
    if remaining == 0 and reset is not None and reset > now:
        return stop("wait", "Exhausted budget", reset)
    if now - observed_at > FRESH or remaining is None or limit is None:
        return stop("unknown", "Missing or stale quota observation")
    if github and (reset is None or not now < reset <= observed_at + 60):
        return stop("unknown", "Missing, expired or implausible search reset")
    capacity = max(0, remaining - reserve - committed)
    left = capacity
    if strategy == "most_complete":
        rows.sort(key=lambda r: (r["unreachable"] > 0, r["requests"]))
    for row in rows:
        row["allocate"] = min(row["requests"], left)
        left -= row["allocate"]
    result.update(
        fully_budgeted=sum(
            not r["unreachable"] and r["allocate"] == r["requests"] for r in rows
        ),
        capacity=capacity,
        allocate=capacity - left,
        deferred=needed - (capacity - left),
        action="split" if needed > capacity else "fits",
    )
    if any(r["unreachable"] for r in rows):
        result["action"] = "partition_query"
    if github:
        result["reset"] = reset
    return result
