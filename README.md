# Solana LST Pool Lens

A reproducible comparison of liquid-staking pool marks for Solana analysts and treasury researchers. The reserve filter shows when an apparent price discrepancy depends on a single small venue.

[Open the dashboard](https://rockman67.github.io/solana-lst-pool-lens/) · [Watch the 63-second walkthrough](https://youtu.be/Wmvpfvz-br0)

## Run the demo

Open `index.html` in a browser. The included capture works offline. From this directory, Python 3.10+ rebuilds the same page without dependencies.

```sh
python build.py
python build.py --refresh public
```

The second command replaces the bundled capture with a fresh five-query snapshot. Compare reserve thresholds, select a token for its exact pools, and export the visible rows and sources as CSV.

## What the sample shows

The December 5 capture contains 22 exact WSOL pools across five tokens. At a $10,000 reserve floor, PSOL spans 688.7 basis points across two indexed marks. One pool accounts for 98.6% of those pools’ reported reserves. The smaller pool recorded zero swaps in the API’s rolling 24-hour window. At $100,000 only one PSOL pool qualifies, so a cross-pool span cannot be calculated. For JupSOL, the $10,000 filter reduces an unfiltered 5.47 bp span to 0.02 bp.

## How CoinGecko API is used

The reference capture uses CoinGecko’s [GeckoTerminal Public API](https://api.geckoterminal.com/docs/index.html). The builder queries the first result page of `/networks/solana/tokens/{mint}/pools` once for each exact mint. Its pool relationships, indexed pair prices, reported reserves and rolling 24h activity drive the report and CSV. API requests, capture times and SHA-256 response hashes appear under **Method and source receipts**. [CoinGecko’s on-chain API documentation](https://docs.coingecko.com/docs/querying-onchain-data)

The same builder accepts CoinGecko Demo and Analyst access. Export the relevant variable from [`.env.example`](.env.example) privately, then run `python build.py --refresh demo` or `python build.py --refresh analyst`. Keys are read from the local environment and stay out of the generated site and JSON. The shipped capture was verified on the public API.

## Optional staking rates

A refresh also makes one GET to the [BTB Finance API](https://mcp.btb.finance/api/v1/yield/staking?token=sol), which requires no key. A staking estimate must have a unique exact Solana mint and an observation timestamp no more than two hours before capture. The table shows the historical 30–38 day estimate and the observation time for each token. The source, capture time and SHA-256 hash appear under **Method and source receipts**. If BTB is unavailable during a pool refresh, the pool capture continues without staking rates.

Use `python build.py --refresh-staking` to replace only the BTB observations in a saved capture. If this request fails, the previous capture stays intact. The bundled December 5 pool data retains its own capture times. The generated page works offline.

## How Solana is used

The dataset matches the base and quote mint addresses for JupSOL, JitoSOL, mSOL, INF and PSOL against the canonical wrapped SOL mint. Pool links identify the exact Solana DEX market. Reverse pairs are inverted to SOL per LST; the same pool address is counted once. The tool reads public market data.

The price span is the highest minus the lowest SOL mark divided by their midpoint, in basis points. A span requires at least two valid pools. Reserve share is the largest returned pool’s reported reserves divided by total reported reserves for that token at the selected threshold. Coverage is limited to pools returned on the first page. The API’s pool marks may have different last-trade times. Reported reserves do not measure size-specific liquidity or fill prices.

## Built from December 1, 2026

A December 4 WSOL/USDC command-line research prototype established pair-orientation checking. The December 5 implementation adds the five-LST watchlist, exact-mint pool capture with source receipts, interactive reserve sensitivity, per-pool drill-down, concentration chart, CSV export and the static demo.

## Screenshots

![Overview across five liquid staking tokens](screenshots/01-market-overview.png)

![Exact PSOL pool sources](screenshots/02-psol-pools.png)

![Effect of a $100,000 reported reserve floor](screenshots/03-reserve-sensitivity.png)

On-chain data provided by [GeckoTerminal](https://www.geckoterminal.com/).
