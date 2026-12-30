"""Offline checks for the reference capture and exact pool identity/orientation."""

from datetime import datetime, timezone
import json
import unittest
from unittest import mock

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

    def test_staking_rates_match_by_mint_and_missing_rates_stay_unavailable(self):
        jup, inf = build.TOKENS["JupSOL"], build.TOKENS["INF"]
        now = datetime(2026, 12, 29, 5, tzinfo=timezone.utc)
        source_time = "2026-12-29T04:48:55Z"
        rates = build.parse_staking({"count": 3, "staking": [
            {"chain": "Solana", "mint": jup, "avg30dApyPct": 5.06, "asOf": source_time},
            {"chain": "Solana", "mint": inf, "avg30dApyPct": None, "asOf": source_time},
            {"chain": "Solana", "token": "mSOL", "avg30dApyPct": 4.95, "asOf": source_time},
        ]}, now)
        self.assertEqual(rates, {jup: {"apy_30_38d_pct": 5.06, "source_as_of": "2026-12-29T04:48:55+00:00"}})
        with self.assertRaises(ValueError):
            build.parse_staking({"error": "down"}, now)
        with self.assertRaises(ValueError):
            build.parse_staking({"count": 1, "staking": []}, now)

    def test_staking_rejects_duplicate_mints_wrong_chain_and_bad_timestamps(self):
        now = datetime(2026, 12, 29, 5, tzinfo=timezone.utc)
        jup = build.TOKENS["JupSOL"]
        row = {"chain": "Solana", "mint": jup, "avg30dApyPct": -0.45, "asOf": "2026-12-29T04:48:55Z"}
        self.assertEqual(build.parse_staking({"count": 1, "staking": [row]}, now)[jup]["apy_30_38d_pct"], -0.45)
        variants = [
            [row, row],
            [{**row, "chain": "Ethereum"}],
            [{**row, "asOf": "2026-12-29T02:59:59Z"}],
            [{**row, "asOf": "2026-12-29T05:00:01Z"}],
            [{**row, "asOf": "2026-12-29T04:48:55"}],
            [{**row, "avg30dApyPct": True}],
        ]
        for rows in variants:
            with self.subTest(rows=rows):
                self.assertEqual(build.parse_staking({"count": len(rows), "staking": rows}, now), {})

    def test_failed_staking_request_does_not_stop_the_capture(self):
        with mock.patch.object(build, "urlopen", side_effect=OSError("offline")), mock.patch("builtins.print"):
            staking = build.fetch_staking()
        self.assertEqual(staking["rates"], {})
        self.assertIsNone(staking["response_sha256"])


if __name__ == "__main__":
    unittest.main()
