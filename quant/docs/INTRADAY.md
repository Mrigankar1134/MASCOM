# Intraday model (free data only)

```bash
python -m quantmodel intraday-collect   # add the latest Yahoo 5-minute bars to the store (run at least monthly)
python -m quantmodel intraday-test      # walk-forward test of every setup
python -m quantmodel intraday-scan      # during market hours: today's setups, scored, logged to the paper ledger
python -m quantmodel intraday-paper     # after the close: how the paper setups turned out
```

## Free data, and its limits

| Need | Free source used | Limit |
|---|---|---|
| Intraday bars | Yahoo Finance 5-minute bars | Only the **last 60 sessions** are served. The store keeps everything ever collected, so history grows only if `intraday-collect` runs at least every ~8 weeks. |
| Opening volume | Yahoo 5-minute volume | Yahoo reports **no volume for the 09:15 bar** on about 89% of NSE stock-days, so opening volume is read from the 09:20 bar. |
| 1-minute bars | Yahoo | Last 8 sessions only: not used. |
| Daily ATR, liquidity, momentum | Yahoo daily bars | — |
| Market backdrop | NIFTY 50 (^NSEI) 5-minute bars, India VIX daily | — |
| Universe | The 74 large caps plus about 110 liquid F&O names | NSE's index lists are not reachable from this environment, so the extra names are listed in `intraday.py`. Tickers Yahoo does not serve are dropped automatically. |
| Order book, live ticks, bid-ask spread | Not available free | Liquidity is guarded by a 20-day median traded value of at least ₹50 crore instead of a spread filter. |

Free broker data gives years of minute bars: **Upstox** (no login; from January 2022) and **Fyers** (your account; runs on your own computer). Both adapters are described below.

## Upstox: 5-minute history from January 2022, no login

Upstox's v3 candle endpoints need no account or token. The official
`upstox-python-sdk` sends them without authentication. That's why Upstox
works from the cloud environment too: its hosts `api.upstox.com` and
`assets.upstox.com` are on the environment's allowlist.

```bash
python -m quantmodel intraday-collect --source upstox --start 2022-01-01   # resumable, stock by stock
python -m quantmodel intraday-scan --source upstox                         # today's bars, live
```

**How it fetches data:**
- Stocks are looked up by instrument key (`NSE_EQ|<ISIN>`) in Upstox's public instrument file.
- NIFTY 50 is `NSE_INDEX|Nifty 50`.
- History is requested one calendar month at a time; Upstox rejects longer ranges.

**Better than Yahoo:** the 09:15 bar carries real volume (0% zero-volume bars,
against 89% on Yahoo).

**One caveat:** the bars are not adjusted for splits, so sessions that gap more
than 20% are skipped. Those are corporate actions, not stocks in play.

## Fyers: live bars (and recent history)

Measured on the live API (December 2026): Fyers serves **5-minute bars only
for recent months**. June 2026 works and June 2025 does not; daily bars go back
to 2022. Requests sent faster than about one a second are refused with
"Invalid input". So Upstox is the history source, and Fyers is a second live
feed. On the AWS server, the credentials live in SSM Parameter Store and the
daily login is `quantmodel-run fyers-url`, then `quantmodel-run fyers-code '<address>'`.

## Fyers: setup on your own computer

A free Fyers API app gives years of 5-minute NSE history, plus today's bars for
live scans, and its 09:15 bar carries real volume. Your app secret and the
daily login stay on your machine.

1. **Create the app.** In the Fyers API dashboard, create an app with a redirect URL such as `https://127.0.0.1/`.
2. **Save the credentials** in `~/.quantmodel/fyers.env`. This file is never committed.

   ```
   FYERS_APP_ID=XXXXXXXX-100
   FYERS_SECRET_KEY=...
   FYERS_REDIRECT_URI=https://127.0.0.1/
   ```

3. **Log in each trading day:**

   ```bash
   cd quant && pip install -r requirements.txt
   python -m quantmodel fyers-login
   ```

   Open the printed link and log in. You'll land on the redirect address, and the page may not load. Paste that whole address into the terminal. The token is saved, readable only by you, in `~/.quantmodel/fyers_token.json` until the end of the day.
4. **Download history and test.** The download resumes if interrupted.

   ```bash
   python -m quantmodel intraday-collect --source fyers --start 2023-01-01
   python -m quantmodel intraday-test
   python -m quantmodel intraday-scan --source fyers      # during market hours
   ```

**Where the data goes:** set `QUANTMODEL_INTRADAY_STORE` to keep the bar store
outside `.cache/`. It holds one file per month and field, about 6 MB a month
for the 185 stocks.

The adapter follows the official `fyers-apiv3` SDK:
- login at `/api/v3/generate-authcode`;
- token from `/api/v3/validate-authcode`, with `appIdHash = sha256("APP_ID:SECRET")`;
- candles from `/data/history`, with the header `Authorization: APP_ID:ACCESS_TOKEN`, requested in 90-day windows.

The Fyers hosts are blocked in this cloud environment, so the adapter has been
tested against simulated responses only (`tests/test_fyers.py`). Its first real
run will be on your machine.

## The model

All thresholds are set in `IntradayParams` before any test, and none is tuned on
the test sessions.

1. **Stocks in play.** A stock qualifies if it has enough volume and a big enough move:
   - **volume:** opening volume at least 1.5× the same window's average over the last 14 sessions;
   - **move, for ORB15:** a gap or 15-minute opening range of at least 0.5 × the 14-day ATR;
   - **move, for ORB5:** a first candle of at least 0.15 × ATR.
2. **Setups** (simple rules; every trade enters at the *next* bar's open):
   - **ORB5:** trade in the direction of the first 5-minute candle; enter at 09:25 once the 09:20 volume is known.
   - **ORB15:** the first 5-minute close beyond the 15-minute opening range.
   - **VWAP fade:** price at least 0.5 ATR from the session VWAP while NIFTY is flat (within ±0.3%); trade back toward VWAP.
   - No entries after 14:30.
3. **Exits (triple barrier).** Each trade ends at the first of:
   - a target at +0.5 ATR;
   - a stop at −0.25 ATR;
   - a time exit at 15:10, before the broker's intraday (MIS) square-off.

   If one bar touches both the target and the stop, the stop is assumed to fill first.
4. **Meta-labelling.** A regularised logistic model, trained only on earlier sessions' setups, estimates P(the trade wins after costs). A setup is taken at 50% or more.
5. **Costs, per round trip of ₹1 lakh:**

   | Component | Rate |
   |---|---|
   | STT | 0.025% on the sell leg |
   | Brokerage | the lower of ₹20 and 0.03%, per order |
   | Exchange charges | about 0.003% per leg |
   | SEBI fee | 0.0001% per leg |
   | Stamp duty | 0.003% on the buy leg |
   | GST | 18% on brokerage, exchange and SEBI charges |
   | Slippage | 0.05%, plus 0.03% in the first 10 minutes |
   | **Total** | **0.132%, or 0.162% near the open** |

   Check current charges with your broker.
6. **Checks reported for every setup:**
   - the setup taken on every signal, and after the meta filter;
   - the first and second halves of the test;
   - a placebo: the same entries with a random direction;
   - time of day: 09:20-10:30, 10:30-13:30, 13:30-15:10;
   - India VIX at or below 15, and above 15;
   - extra costs of +0.05% and +0.10%.

A setup becomes **PROVEN**, and `intraday-scan` marks its signals **TRADE**, only if all of these hold:
- at least 300 out-of-sample trades;
- positive after costs with a session-clustered t of 2 or more;
- positive in both halves of the test.

Until then every signal is **PAPER ONLY**.

## First results (39 out-of-sample sessions, 9 Oct to 7 Dec 2026, 2,086 setups)

| Setup | Gross per trade | After costs | Same entries, random direction | Verdict |
|---|---|---|---|---|
| ORB15 | +0.088% | −0.045% (t −1.0) | −0.171% | Insufficient data |
| ORB5 | +0.074% | −0.058% (t −1.7) | −0.078% | Insufficient data |
| VWAP fade | −0.096% | −0.228% (t −4.0) | −0.080% | Insufficient data (losing) |
| Any setup, meta-filtered | −0.041% | −0.173% | | The filter hurts: too little history to learn from |

- **ORB15:** its direction carries information (+0.13% over random entries), but its gross edge is below the cost of a round trip. A setup needs about +0.3% gross to be worth trading.
- **ORB5:** its direction adds almost nothing.
- **VWAP fade:** it loses.
- **Overall:** none of it is tradeable today. The verdict will update as the store grows.

The latest numbers are in `output/intraday/report_latest.md`.

## Not built (paid or not free)

- Live tick or WebSocket feeds, order-book imbalance and true bid-ask spreads.
- Sector-index intraday residuals (for example BankNifty or Nifty IT).
- **Order placement.** This tool never sends orders.

If you later connect a broker for live trading, check your broker's and SEBI's current rules for retail algorithmic orders. These typically cover:
- static IP registration;
- daily login;
- order-rate limits;
- price-protected orders;
- an independent square-off before the broker's own.

## Prediction tracker: predict, record, compare (`tracker.py`)

```bash
python -m quantmodel track-train                       # before the open: fit on the last 120 sessions
python -m quantmodel track-snapshot --source upstox    # during the session: predict now and record it
python -m quantmodel track-report --source upstox      # after the close: predictions vs what happened
python -m quantmodel track-report --all                # every compared session so far
python -m quantmodel track-replay --date 2026-12-08    # a past session, snapshot by snapshot
```

**What it predicts.** Every 30 minutes (09:45 to 14:45 IST), for every stock:
- P(beats NIFTY over the next 60 minutes);
- P(beats NIFTY from now to the close);
- a tier (decile) for each.

**What it uses.** The model reads, at each snapshot:
- the move since the open, over the last 30 minutes and over the last 5 minutes;
- the gap, and yesterday's and the last week's return;
- the range so far and the position in it;
- the distance from VWAP;
- volume so far against the stock's normal volume up to the same time of day;
- NIFTY's own move and gap.

It is trained only on earlier sessions.

**How it records.** Each prediction is written to `output/tracker/ledger_<date>.csv`
with the price at that moment, before the outcome exists.

**The daily report** (`output/tracker/report_<date>.md`) shows, per snapshot:
- the rank correlation between predicted and actual moves (IC);
- the top tier against the bottom tier;
- how often top-tier stocks beat NIFTY;
- a naive baseline, "the stocks up most since the open keep outperforming";
- the top and bottom three picks, with their actual results.

On the server it runs by itself: training at 09:05, snapshots at :46 and :16 past
each hour, the report at 15:50. This horizon has no proven edge, so these are
predictions to track, not trade calls.
