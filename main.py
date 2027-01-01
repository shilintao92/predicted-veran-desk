#!/usr/bin/env python3
"""predicted-veran-desk — low-drawdown crypto trend bot for predicted.gg.

Built for make.fun's predicted-crypto-week-02 bounty (paper trading only;
no real money moves). Scored by MPPM(gamma=10), which punishes large
swings, so this bot trades small, long-only spot, and stays mostly in cash.

Modes
-----
Default (dry-run, no network, no secrets):
    python3 main.py
    Copies PREDICTED.json next to this file to /output/PREDICTED.json when
    /output exists and is writable (the grader sandbox), otherwise to
    ./output/PREDICTED.json, then prints the order plan it *would* place.

Live (paper orders on predicted.gg):
    PREDICTED_API_KEY=... COMMIT8=<first 8 chars of the submitted commit> \
        python3 main.py --live
    The API key is read from the environment only. It is never written to
    disk, never printed, and must never be committed. Live mode refuses to
    run while PREDICTED.json is still the placeholder template.

Strategy summary (see STRATEGY.md for the full note)
----------------------------------------------------
- Universe: BTC, ETH, SOL spot, long-only (cash-only venue, no shorting).
- Signal: 1h EMA(12) above EMA(48) by a 0.10% hysteresis band = trend up.
  Public hourly closes come from Kraken's public OHLC endpoint (live mode
  only); predicted.gg itself serves no quotes.
- Sizing: each order is at most 2% of equity, at most 15% per symbol and
  35% gross. The rest stays in cash — under MPPM(gamma=10) avoiding a
  drawdown is worth more than chasing the last percent of upside.
- Cadence: at most 3 small orders per run, intended to be run a few times
  a day across the remaining window so fills accumulate past the
  >= 10 window-fills gate without concentrating risk in one moment.
- Tagging: every race order carries client_order_id mf1.<commit8>.<n>,
  so >= 80% (in practice 100%) of accepted orders are tagged.
- Kill switches: no orders if equity is down >= 3% from PEAK_EQUITY
  (env, optional), if the trend data cannot be fetched, or if caps would
  be breached.
"""

import argparse
import json
import os
import re
import shutil
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
API_BASE = "https://api.predicted.gg"
USER_AGENT = "predicted-veran-desk/1.0 (+https://make.fun/bounty/predicted-crypto-week-02)"

# symbol -> Kraken public OHLC pair (hourly closes, live mode only)
UNIVERSE = {"BTC": "XBTUSD", "ETH": "ETHUSD", "SOL": "SOLUSD"}

PER_ORDER_PCT = 0.02     # max notional per order, fraction of equity
PER_SYMBOL_PCT = 0.15    # max exposure per symbol
GROSS_PCT = 0.35         # max total crypto exposure; rest stays in cash
HYSTERESIS = 0.001       # EMA gap must exceed 0.10% to count as trend-up
MAX_ORDERS_PER_RUN = 3
DRAWDOWN_STOP = 0.03     # halt new buys 3% below peak equity


def copy_predicted_json() -> Path:
    """Copy PREDICTED.json to /output if usable, else ./output."""
    src = HERE / "PREDICTED.json"
    if not src.exists():
        raise SystemExit(f"PREDICTED.json not found next to main.py ({src})")
    out_dir = Path("/output")
    if not (out_dir.is_dir() and os.access(out_dir, os.W_OK)):
        out_dir = Path.cwd() / "output"
    out_dir.mkdir(parents=True, exist_ok=True)
    dst = out_dir / "PREDICTED.json"
    shutil.copyfile(src, dst)
    return dst


def is_placeholder() -> bool:
    try:
        data = json.loads((HERE / "PREDICTED.json").read_text(encoding="utf-8"))
    except Exception:
        return True
    return not data.get("receipt") or "PLACEHOLDER" in json.dumps(data)


def ema(values, period):
    k = 2.0 / (period + 1)
    out = values[0]
    for v in values[1:]:
        out = v * k + out * (1 - k)
    return out


def trend_up(closes) -> bool:
    """EMA12 above EMA48 by more than the hysteresis band."""
    if len(closes) < 60:
        return False
    fast, slow = ema(closes, 12), ema(closes, 48)
    return fast > slow * (1 + HYSTERESIS)


def fetch_closes(pair: str):
    """Hourly closes from Kraken's public API (no key required)."""
    url = f"https://api.kraken.com/0/public/OHLC?pair={pair}&interval=60"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=20) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    if payload.get("error"):
        raise RuntimeError(f"Kraken error for {pair}: {payload['error']}")
    series = next(v for k, v in payload["result"].items() if k != "last")
    return [float(candle[4]) for candle in series]  # close prices


def api(method: str, path: str, key: str, body=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(
        API_BASE + path,
        data=data,
        method=method,
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def plan_orders(equity: float, signals: dict, seq_start: int, commit8: str):
    """Pure sizing/tagging logic, shared by dry-run printout and live mode."""
    orders = []
    n = seq_start
    for symbol in UNIVERSE:
        if len(orders) >= MAX_ORDERS_PER_RUN:
            break
        if not signals.get(symbol):
            continue
        notional = round(equity * PER_ORDER_PCT, 2)
        orders.append(
            {
                "client_order_id": f"mf1.{commit8}.{n}",
                "symbol": symbol,
                "asset_class": "crypto",
                "side": "buy",
                "type": "market",
                "time_in_force": "day",
                "notional": f"{notional:.2f}",
            }
        )
        n += 1
    return orders


def dry_run() -> int:
    dst = copy_predicted_json()
    print(f"[dry-run] PREDICTED.json -> {dst}")
    if is_placeholder():
        print("[dry-run] WARNING: PREDICTED.json is still the PLACEHOLDER "
              "template. Replace it with the signed bind-by-receipt file "
              "for the fresh agent before submitting or going live.")
    equity = float(os.environ.get("PAPER_EQUITY", "100000"))
    commit8 = os.environ.get("COMMIT8", "00000000")
    # Illustrative plan only: assume every trend is up. No network is used.
    orders = plan_orders(equity, {s: True for s in UNIVERSE}, 1, commit8)
    print(f"[dry-run] illustrative plan at equity={equity:.2f} "
          f"(per-order cap {PER_ORDER_PCT:.0%}, per-symbol {PER_SYMBOL_PCT:.0%}, "
          f"gross {GROSS_PCT:.0%}):")
    for order in orders:
        print("  " + json.dumps(order))
    print("[dry-run] no network calls, no orders placed. "
          "Use --live with PREDICTED_API_KEY in env to trade paper.")
    return 0


def live() -> int:
    key = os.environ.get("PREDICTED_API_KEY", "").strip()
    if not key:
        raise SystemExit("--live requires PREDICTED_API_KEY in the environment "
                         "(never commit it, never paste it into this repo).")
    commit8 = os.environ.get("COMMIT8", "").strip().lower()
    if not re.fullmatch(r"[0-9a-f]{8}", commit8):
        raise SystemExit("--live requires COMMIT8=<8 hex chars of the submitted "
                         "commit> so orders tag as mf1.<commit8>.<n>.")
    if is_placeholder():
        raise SystemExit("PREDICTED.json is still the placeholder template; "
                         "bind the fresh agent first (see STRATEGY.md).")

    dst = copy_predicted_json()
    print(f"[live] PREDICTED.json -> {dst}")

    account = api("GET", "/v1/account", key)
    equity = float(account.get("equity") or account.get("cash") or 0)
    if equity <= 0:
        raise SystemExit(f"Could not read positive equity from account: {account}")
    peak = float(os.environ.get("PEAK_EQUITY", equity))
    if equity < peak * (1 - DRAWDOWN_STOP):
        print(f"[live] equity {equity:.2f} is >= {DRAWDOWN_STOP:.0%} below peak "
              f"{peak:.2f}; halted, no new buys.")
        return 0

    positions = api("GET", "/v1/positions", key)
    held = {}
    rows = positions if isinstance(positions, list) else positions.get("positions", [])
    for row in rows:
        # Normalize venue symbol spellings (BTC, BTC/USD, BTC-USD) to the base.
        symbol = re.split(r"[/\-_]", str(row.get("symbol", "")).upper())[0]
        value = abs(float(row.get("market_value") or row.get("notional") or 0))
        if symbol in UNIVERSE:
            held[symbol] = held.get(symbol, 0.0) + value
    gross = sum(held.values())

    signals = {}
    for symbol, pair in UNIVERSE.items():
        try:
            signals[symbol] = trend_up(fetch_closes(pair))
        except Exception as exc:  # fail closed: no data, no order
            print(f"[live] {symbol}: trend data unavailable ({exc}); skipping.")
            signals[symbol] = False
    print(f"[live] equity={equity:.2f} gross={gross:.2f} signals={signals}")

    seq = int(os.environ.get("ORDER_SEQ_START", "1"))
    placed = 0
    for order in plan_orders(equity, signals, seq, commit8):
        notional = float(order["notional"])
        if held.get(order["symbol"], 0.0) + notional > equity * PER_SYMBOL_PCT:
            print(f"[live] {order['symbol']}: per-symbol cap reached; skipping.")
            continue
        if gross + notional > equity * GROSS_PCT:
            print("[live] gross cap reached; stopping.")
            break
        result = api("POST", "/v1/orders", key, order)
        print(f"[live] placed {order['client_order_id']} "
              f"{order['symbol']} notional={order['notional']} -> "
              f"{json.dumps(result)[:300]}")
        gross += notional
        placed += 1
    print(f"[live] done: {placed} order(s) placed this run. "
          "Next run: set ORDER_SEQ_START past the last <n> used.")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--live", action="store_true",
                        help="place paper orders (requires PREDICTED_API_KEY "
                             "and COMMIT8 in env); default is dry-run")
    args = parser.parse_args(argv)
    return live() if args.live else dry_run()


if __name__ == "__main__":
    sys.exit(main())
