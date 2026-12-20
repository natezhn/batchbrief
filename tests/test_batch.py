import unittest

from batchbrief.core import plan


class Cases(unittest.TestCase):
    def gh(self, targets=None, **kw):
        args = dict(now=100, observed_at=97, limit=10, remaining=5, reset=150)
        args.update(kw)
        return plan("github_search", targets or [150, 240], **args)

    def test_priority(self):
        r = self.gh(committed=1)
        self.assertEqual((r["action"], r["allocate"], r["deferred"]), ("split", 3, 2))
        self.assertEqual([j["allocate"] for j in r["jobs"]], [2, 1])
        self.assertEqual([j["page_size"] for j in r["jobs"]], [75, 80])
        self.assertEqual(r["fewer_requests"], 8)

    def test_reordering(self):
        ordered = self.gh([450, 50, 150, 40])
        self.assertEqual(ordered["fully_budgeted"], 0)
        greedy = self.gh([450, 50, 150, 40], strategy="most_complete")
        self.assertEqual(greedy["fully_budgeted"], 3)
        self.assertEqual([j["job"] for j in greedy["jobs"]], [2, 4, 3, 1])

    def test_fits(self):
        self.assertEqual(self.gh(remaining=6)["action"], "fits")

    def test_stale(self):
        for args in [
            dict(observed_at=69),
            dict(observed_at=101),
            dict(reset=99),
            dict(reset=158),
            dict(remaining=None),
            dict(limit=None),
        ]:
            self.assertEqual(self.gh(**args)["action"], "unknown")

    def test_throttle(self):
        for args, until in [
            (dict(status=429), 157),
            (dict(status=403, remaining=0, retry_after=5), 150),
            (dict(status=429, retry_after=90), 187),
            (dict(remaining=0), 150),
        ]:
            r = self.gh(**args)
            self.assertEqual((r["allocate"], r["recheck_at"]), (0, until))
        self.assertEqual(self.gh(status=403)["action"], "stop")
        self.assertEqual(self.gh(status=401)["action"], "stop")
        self.assertEqual(self.gh(status=429, retry_after=1)["action"], "unknown")

    def test_backoff(self):
        r = plan(
            "stackexchange_search",
            [125],
            limit=300,
            remaining=270,
            observed_at=10,
            now=50,
            retry_after=90,
        )
        self.assertEqual((r["action"], r["recheck_at"]), ("wait", 100))

    def test_estimate(self):
        r = plan("github_search", [1, 200, 2100])
        self.assertEqual(
            (r["requests"], r["allocate"], r["jobs"][2]["unreachable"]), (13, 0, 1100)
        )

    def test_caps(self):
        self.assertEqual(self.gh([1001])["action"], "partition_query")
        r = plan(
            "stackexchange_search",
            [2501],
            now=10,
            observed_at=10,
            limit=300,
            remaining=200,
        )
        self.assertEqual(
            (r["requests"], r["jobs"][0]["unreachable"], r["baseline_requests"]),
            (25, 1, None),
        )

    def test_reject(self):
        for kw in [
            dict(limit=60),
            dict(remaining=11),
            dict(committed=-1),
            dict(reset=True),
            dict(max_page_size=101),
            dict(page_size=0),
        ]:
            with self.assertRaises(ValueError):
                self.gh(**kw)
        for targets in [[], [0], [1.2], [False], ["5"], [1] * 26]:
            with self.assertRaises(ValueError):
                plan("github_search", targets)

    def test_invariants(self):
        for n in range(1, 1001):
            for size in (30, 50, 100):
                r = self.gh([n], max_page_size=size, remaining=n % 11, committed=n % 3)
                j = r["jobs"][0]
                self.assertGreaterEqual(j["page_size"] * j["requests"], n)
                self.assertLessEqual(j["page_size"], size)
                self.assertLess((j["requests"] - 1) * size, n)
                self.assertLess((j["page_size"] - 1) * j["requests"], n)
                self.assertLessEqual(r["allocate"], max(0, n % 11 - 1 - n % 3))
                self.assertEqual(r["allocate"] + r["deferred"], r["requests"])
