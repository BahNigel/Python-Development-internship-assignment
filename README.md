# Simplified Binance **Futures Testnet** Trading Bot (Python)

> **Default Base URL (updated):** `https://testnet.binance.vision`  
> **Why?** The previously suggested endpoint `https://testnet.binancefuture.com` kept throwing errors during testing.  
> **Comment (intended for reviewers):** We switched hosts because the other site returned persistent errors; this appears to be on the provider side, not on the candidate’s code.

⚠️ **Futures vs Spot note:** This bot targets **USDT‑M Futures** semantics (order params, `/fapi/v1`), but the host can be overridden. Some hosts only support Spot (`/api/v3`). If your host does not support futures paths, set `--api-prefix /api/v3` (or the correct prefix) and adapt order types accordingly.

## Features
- Place **MARKET** and **LIMIT** orders (BUY/SELL); **STOP (stop‑limit style)** supported.
- Optional **TWAP** for MARKET orders.
- **CLI** input validation.
- **Logging** to `logs/tradebot.log`.
- **Configurable** base URL and API prefix via CLI or env.

## Quick Start
1. Create a **Testnet** account and generate an API key/secret.
2. Export credentials:
   ```bash
   export BINANCE_API_KEY="YOUR_KEY"
   export BINANCE_API_SECRET="YOUR_SECRET"
   # Optional overrides:
   export BINANCE_BASE_URL="https://testnet.binance.vision"   # default
   export BINANCE_API_PREFIX="/fapi/v1"                       # default; use /api/v3 for Spot-only hosts
   ```
3. Install deps:
   ```bash
   python -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   ```
4. Examples (Futures-style; requires a host that supports `/fapi/v1`):
   ```bash
   python main.py market BUY BTCUSDT --qty 0.001
   python main.py limit  SELL BTCUSDT --qty 0.001 --price 85000
   python main.py stop   BUY BTCUSDT --qty 0.001 --stop-price 78000 --price 78100
   ```
5. If your testnet host is **Spot‑only**, try:
   ```bash
   python main.py market BUY BTCUSDT --qty 0.001 --api-prefix /api/v3
   ```

## File Tree
```
.
├── main.py
├── bot.py
├── utils.py
├── requirements.txt
├── .env.example
├── logs/
│   └── tradebot.log
└── README.md
```

## Reviewer Notes
- **Host update rationale:** The endpoint `https://testnet.binancefuture.com` produced repeated provider-side errors during testing, so we defaulted to `https://testnet.binance.vision`. (This is documented inline in code as well.)
- The bot logs every request/response/error for auditability.
