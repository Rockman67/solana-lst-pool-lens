"""Fetch or replay Solana LST pools and generate the Lens as a static HTML page."""

import argparse
from datetime import datetime, timedelta, timezone
import hashlib
from http.client import HTTPException
import json
import math
import os
from pathlib import Path
import re
import time
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
SNAPSHOT = ROOT / "data" / "snapshot.json"
WSOL = "So11111111111111111111111111111111111111112"
TOKENS = {
    "JupSOL": "jupSoLaHXQiZZTSfEWMTRRgpnyFm8f6sZdosWBjx93v",
    "JitoSOL": "J1toso1uCk3RLmjorhTtrVwY9HJ7X8V9yYac6Y7kGCPn",
    "mSOL": "mSoLzYCxHdYgdzU16g5QSh3i5K3z3KZK7ytfqcJm7So",
    "INF": "5oVNBeEEQvYi1cX3ir8Dx5n1P7pdxydbGF2X4TxVusJm",
    "PSOL": "pSo1f9nQXWgXibFtKf7NWYxb5enAM4qfP6UJSiXRQfL",
}
PROVIDERS = {
    "public": ("https://api.geckoterminal.com/api/v2", "", ""),
    "demo": ("https://api.coingecko.com/api/v3/onchain", "x-cg-demo-api-key", "COINGECKO_DEMO_API_KEY"),
    "analyst": ("https://pro-api.coingecko.com/api/v3/onchain", "x-cg-pro-api-key", "COINGECKO_PRO_API_KEY"),
}

# Optional: 30-38 day staking APY estimates, matched by exact mint.
STAKING_URL = "https://mcp.btb.finance/api/v1/yield/staking?token=sol"
STAKING_MAX_AGE = timedelta(hours=2)
STAKING_RESPONSE_LIMIT = 256 * 1024


def number(value):
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return result if math.isfinite(result) and result >= 0 else None


def parse_pools(payload, mint):
    pools = {}
    if not isinstance(payload.get("data"), list):
        raise ValueError("Pool API response does not contain a data list.")
    for row in payload["data"]:
        attrs, rd = row["attributes"], row["relationships"]
        base_id = rd["base_token"]["data"]["id"]
        quote_id = rd["quote_token"]["data"]["id"]
        token_id, sol_id = f"solana_{mint}", f"solana_{WSOL}"
        if {base_id, quote_id} != {token_id, sol_id}:
            continue
        pool = attrs["address"]
        if not re.fullmatch(r"[1-9A-HJ-NP-Za-km-z]{32,44}", pool) or row["id"] != f"solana_{pool}":
            raise ValueError("Unexpected Solana pool ID/address.")
        price = number(attrs.get("base_token_price_quote_token"))
        reserve = number(attrs.get("reserve_in_usd"))
        if not price or not reserve:
            continue
        sol_price = price if base_id == token_id else 1 / price
        h24 = (attrs.get("transactions") or {}).get("h24") or {}
        buys, sells = number(h24.get("buys")), number(h24.get("sells"))
        pool_row = {
            "address": pool, "dex": rd["dex"]["data"]["id"],
            "sol_per_lst": sol_price, "reserve_usd": reserve,
            "volume_usd_24h": number((attrs.get("volume_usd") or {}).get("h24")),
            "trades_24h": int(buys + sells) if buys is not None and sells is not None else None,
            "lst_is_base": base_id == token_id,
        }
        if pool in pools and pools[pool] != pool_row:
            raise ValueError(f"Conflicting duplicate pool {pool}.")
        pools[pool] = pool_row
    return sorted(pools.values(), key=lambda p: (-p["reserve_usd"], p["address"]))


def parse_staking(payload, captured_at):
    """Keep the rates for unique Solana mints with fresh, dated source observations."""
    rows = payload.get("staking") if isinstance(payload, dict) else None
    if not isinstance(rows, list) or payload.get("count") != len(rows):
        raise ValueError("Staking API response does not contain a complete staking list.")
    solana_rows = [row for row in rows if isinstance(row, dict) and row.get("chain") == "Solana"]
    rates = {}
    for mint in TOKENS.values():
        matches = [row for row in solana_rows if row.get("mint") == mint]
        if len(matches) != 1:
            continue
        row = matches[0]
        apy, timestamp = row.get("avg30dApyPct"), row.get("asOf")
        if type(apy) not in (int, float) or not isinstance(timestamp, str):
            continue
        try:
            as_of = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
            if not math.isfinite(apy) or as_of.utcoffset() is None:
                continue
        except (OverflowError, ValueError):
            continue
        if timedelta(0) <= captured_at - as_of <= STAKING_MAX_AGE:
            rates[mint] = {"apy_30_38d_pct": apy, "source_as_of": as_of.astimezone(timezone.utc).isoformat()}
    return rates


def fetch_staking():
    """One optional GET. A failure leaves the rates unavailable and never stops the pool capture."""
    result = {"source": "BTB Finance", "query_url": STAKING_URL,
              "captured_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "response_sha256": None, "rates": {}}
    try:
        headers = {"Accept": "application/json", "User-Agent": "Solana-LST-Pool-Lens/1.0"}
        with urlopen(Request(STAKING_URL, headers=headers), timeout=20) as response:
            raw = response.read(STAKING_RESPONSE_LIMIT + 1)
        if len(raw) > STAKING_RESPONSE_LIMIT:
            raise ValueError("Staking API response exceeds the expected size.")
        captured_at = datetime.now(timezone.utc)
        result["captured_utc"] = captured_at.isoformat(timespec="seconds")
        result["rates"] = parse_staking(json.loads(raw), captured_at)
        result["response_sha256"] = hashlib.sha256(raw).hexdigest()
    except (OSError, HTTPException, ValueError) as error:
        print(f"Staking rates unavailable: {error}")
    return result


def fetch_snapshot(provider):
    base, header, env = PROVIDERS[provider]
    headers = {"Accept": "application/json", "User-Agent": "Solana-LST-Pool-Lens/1.0"}
    if header:
        if not os.environ.get(env):
            raise SystemExit(f"Set {env} locally to use the selected CoinGecko API plan.")
        headers[header] = os.environ[env]
    tokens = []
    for index, (symbol, mint) in enumerate(TOKENS.items()):
        if index:
            time.sleep(2.2)
        url = f"{base}/networks/solana/tokens/{mint}/pools?page=1"
        with urlopen(Request(url, headers=headers), timeout=20) as response:
            raw = response.read()
        tokens.append({
            "symbol": symbol, "mint": mint, "query_url": url,
            "captured_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "response_sha256": hashlib.sha256(raw).hexdigest(),
            "pools": parse_pools(json.loads(raw), mint),
        })
    if sum(len(token["pools"]) for token in tokens) < 2:
        raise ValueError("Insufficient exact-mint WSOL pools for a new snapshot.")
    return {"schema": 1, "provider": provider, "tokens": tokens, "staking": fetch_staking()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    refresh = parser.add_mutually_exclusive_group()
    refresh.add_argument("--refresh", choices=PROVIDERS, help="Make a bounded public or keyed API capture.")
    refresh.add_argument("--refresh-staking", action="store_true", help="Refresh BTB rates in the saved pool capture.")
    args = parser.parse_args()
    if args.refresh:
        snapshot = fetch_snapshot(args.refresh)
    else:
        snapshot = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    if snapshot["schema"] != 1:
        raise ValueError("Unknown snapshot schema.")
    if args.refresh_staking:
        staking = fetch_staking()
        if staking["response_sha256"] is None:
            raise SystemExit("Unable to refresh staking rates. Existing capture kept.")
        snapshot["staking"] = staking
    if args.refresh or args.refresh_staking:
        SNAPSHOT.write_text(json.dumps(snapshot, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    # Escape HTML end tags even if an upstream API supplies a malicious dex label.
    embedded = json.dumps(snapshot, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    page = (ROOT / "template.html").read_text(encoding="utf-8").replace("{{SNAPSHOT}}", embedded)
    (ROOT / "index.html").write_text(page, encoding="utf-8")
    for token in snapshot["tokens"]:
        print(f"{token['symbol']}: {len(token['pools'])} exact-mint SOL pools")


if __name__ == "__main__":
    main()
