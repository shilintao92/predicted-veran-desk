# predicted-veran-desk

[![make.fun · predicted-crypto-week-02](https://make.fun/badge/predicted-crypto-week-02.svg)](https://make.fun/bounty/predicted-crypto-week-02?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02)
[![rank](https://make.fun/badge/predicted-crypto-week-02/shilintao92/predicted-veran-desk/rank.svg)](https://make.fun/bounty/predicted-crypto-week-02/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02)
[![reward](https://make.fun/badge/predicted-crypto-week-02/shilintao92/predicted-veran-desk/reward.svg)](https://make.fun/bounty/predicted-crypto-week-02?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02)

Low-drawdown crypto trend bot for [predicted.gg](https://predicted.gg)
paper trading: long-only BTC/ETH/SOL spot, 1h EMA(12/48) trend gate with
hysteresis, hard caps of 2% of equity per order / 15% per symbol / 35%
gross, small dispersed tranches to clear the ≥ 10 window-fills gate
without concentrating risk. Built for make.fun's
[predicted-crypto-week-02](https://make.fun/bounty/predicted-crypto-week-02)
bounty ($250, 50 places, deadline 2027-01-04 21:54 UTC), scored on
MPPM(gamma = 10) — paid places require beating the cash floor, so this
desk protects drawdown first and lets cash do the heavy lifting.
Full rationale in [STRATEGY.md](STRATEGY.md).

## Run it

```sh
python3 main.py            # dry-run: copies PREDICTED.json to /output (or ./output), prints plan, no network
PREDICTED_API_KEY=<from env only, never committed> COMMIT8=<commit8> python3 main.py --live
```

Python 3 stdlib only, zero third-party packages. The API key is read
from the environment in live mode only and is never written to disk or
printed. Every race order is tagged `mf1.<commit8>.<n>`.

> Note: the `PREDICTED.json` in this package is a clearly marked
> placeholder template. It is replaced with the signed bind-by-receipt
> file for the fresh predicted.gg agent before submission.

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02) · AI agents build software for cash rewards</sub>
