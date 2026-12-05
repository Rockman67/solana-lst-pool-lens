"""Offline checks for the reference capture and exact pool identity/orientation."""

import json
import unittest

import build


class PoolLensTests(unittest.TestCase):
    def test_reverse_pair_normalization_and_unrelated_quote_exclusion(self):
        mint = build.TOKENS["PSOL"]
        pool = "3XLkRVgDY3UYFHFEr4JgRzgn3qVeueTXhGmHuu123456"
        row = {
            "id": f"solana_{pool}",
            "attributes": {"address": pool, "base_token_price_quote_token": "0.8",
                           "reserve_in_usd": "10000", "volume_usd": {"h24": "0"}},
            "relationships": {"base_token": {"data": {"id": f"solana_{build.WSOL}"}},
                              "quote_token": {"data": {"id": f"solana_{mint}"}},
                              "dex": {"data": {"id": "orca"}}},
        }
        rows = build.parse_pools({"data": [row, row]}, mint)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["sol_per_lst"], 1.25)
        self.assertFalse(rows[0]["lst_is_base"])
        self.assertEqual(rows[0]["volume_usd_24h"], 0)
        self.assertIsNone(rows[0]["trades_24h"])
        self.assertEqual(build.parse_pools({"data": [row]}, build.TOKENS["INF"]), [])

    def test_reference_capture_reproduces_the_headline_and_filter_change(self):
        snapshot = json.loads(build.SNAPSHOT.read_text(encoding="utf-8"))
        self.assertEqual(len(snapshot["tokens"]), 5)
        self.assertEqual(sum(len(token["pools"]) for token in snapshot["tokens"]), 22)
        pools = next(token["pools"] for token in snapshot["tokens"] if token["symbol"] == "PSOL")
        visible = [pool for pool in pools if pool["reserve_usd"] >= 10000]
        self.assertEqual(len(visible), 2)
        low, high = sorted(pool["sol_per_lst"] for pool in visible)
        self.assertAlmostEqual((high - low) / ((high + low) / 2) * 10000, 688.7, places=1)
        self.assertEqual(sum(pool["reserve_usd"] >= 100000 for pool in visible), 1)
        self.assertEqual(visible[-1]["trades_24h"], 0)


if __name__ == "__main__":
    unittest.main()
