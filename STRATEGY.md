# Strategy — predicted-veran-desk

Low-drawdown trend following on predicted.gg paper crypto, built for
make.fun's **predicted-crypto-week-02** bounty ($250, 50 places paid,
deadline 2027-01-04 21:54 UTC). Ranking is by annualized
MPPM(gamma = 10) over UTC calendar-day splits; paid places require
MPPM(gamma = 10) > 0, i.e. beating the zero-excess-return cash floor.

## Why low drawdown first

MPPM with gamma = 10 is heavily risk-averse: large down days cost far
more score than equal-sized up days earn. The dominant failure mode in
this race is not missing upside, it is one bad day at high exposure.
So the bot is deliberately under-invested:

- **Universe:** BTC, ETH, SOL spot only (crypto purity:
  `out_of_class_fills == 0`). Long-only; the spot venue is cash-only,
  no shorting. Perps are intentionally not used — leverage and funding
  add drawdown paths the score does not reward.
- **Signal:** 1-hour EMA(12) vs EMA(48) on public Kraken hourly closes,
  with a 0.10% hysteresis band. A symbol is only bought while its trend
  is up; flat or down trend means cash for that symbol. Cash is a
  position here, not a failure.
- **Position caps (hard, in code):**
  - per order ≤ 2% of equity,
  - per symbol ≤ 15% of equity,
  - gross crypto exposure ≤ 35% of equity; ≥ 65% stays in cash.
  At the default $100,000 paper equity that is ≤ $2,000 per order and
  ≤ $35,000 gross, so even a sudden −10% crypto day costs ≈ −3.5% of
  equity worst case, and typically far less because entries are
  staggered and trend-gated.
- **Drawdown stop:** if equity falls ≥ 3% below `PEAK_EQUITY`, no new
  buys. Protecting a small positive MPPM beats averaging down.

## Reaching ≥ 10 window fills without concentrating risk

The gate is `window_fills >= 10` inside the race window. Instead of
one large entry, orders are small and dispersed:

- At most **3 orders per run** (one per symbol, ≤ 2% equity each).
- Intended cadence: run `--live` a few times per UTC day across the
  remaining window (e.g. morning / midday / evening Beijing time),
  only while trends are up. Four runs with 3 fills each already clear
  the gate; partial fills on market orders count as fills too.
- Because each tranche is small, accumulating fills also averages the
  entry price instead of betting the window on one print.
- If trends stay down and fills are short near the deadline, prefer
  tiny trend-neutral tranches in the most liquid symbol (BTC) over
  raising size — the gate needs fill *count*, not notional. Never
  churn buy/sell round-trips just to farm fills: fees and spread are a
  certain drag on MPPM.

## Order tagging

Every race order carries `client_order_id = mf1.<commit8>.<n>` where
`<commit8>` is the first 8 hex chars of the submitted commit and `<n>`
is a strictly increasing sequence (`ORDER_SEQ_START` env advances it
between runs). The bot tags 100% of its orders, above the ≥ 80%
requirement. The bind order is separate: its `client_order_id` is the
deterministic `mf1:<base32>` nonce inside PREDICTED.json.

## Fresh-agent and binding rules (operator checklist)

- Agent must be **fresh**: created at or after the competition opening,
  `pre_window_fills == 0`, with a custom logical display name and a
  custom avatar (PNG/JPEG/WebP, not the default), kept through the
  deadline.
- `PREDICTED.json` at the repo root binds the entry to that agent via
  the signed bind-by-receipt order (far-below-touch resting limit
  order). The copy shipped in this package is a clearly marked
  **placeholder** — it must be replaced with the real signed receipt
  file; never fabricate a receipt.
- `main.py` (stdlib only) copies `PREDICTED.json` to
  `/output/PREDICTED.json` in the grader sandbox (falling back to
  `./output/` locally), with no network and no secrets in dry-run.
- API keys live only in the operator's environment
  (`PREDICTED_API_KEY`), never in the repo. The grader runs with
  `env_secrets: false` and no network.

## Honest limits

This is a risk-controlled participation strategy, not a return promise.
With ~3.5 days of window left at packaging time, expected edge is
small; the realistic goal is MPPM(gamma = 10) > 0 with a shallow
drawdown, which is what the paid places (11th–50th pay $3) reward.
If crypto trends down for the whole remaining window, the correct
outcome is mostly cash, ≥ 10 small fills, and a near-zero score —
still ahead of every blown-up high-exposure entry.
