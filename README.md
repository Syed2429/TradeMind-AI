# Binance Futures Testnet Trading Bot

A clean, well-structured trading application for Binance Futures Testnet that includes a Python CLI, FastAPI backend, and React frontend for end-to-end order execution, monitoring, and AI-assisted analysis.

---

## ✨ Features

| Area | Highlights |
|------|------------|
| CLI Trading | MARKET and LIMIT orders, dry-run mode, interactive flow, rich terminal output |
| Backend API | FastAPI endpoints for orders, account summary/insights, AI chat, logs, and performance timeline |
| Dashboard | Exposure profile, market snapshot, 24h fill-rate, open positions, and compact balance timeline |
| AI Assistant | Groq-powered, account-aware answers using balances, positions, recent orders, and short chat memory |
| Data Export | CSV/JSON export for filtered order history and AI conversation |
| Observability | Structured logging, log history API, and live streaming logs |
| User Experience | First-time onboarding tour, clear status badges, and actionable quick prompts |
| Reliability | Connection retry handling, validation, and clear network/API error messages |

---

## Project Structure

```
trading_bot/
├── backend/
│   ├── main.py              # FastAPI app entrypoint
│   ├── config.py            # Environment/config loader
│   ├── schemas.py           # Pydantic request/response schemas
│   ├── routers/
│   │   ├── account.py       # Balance/positions/summary APIs
│   │   ├── ai_chat.py       # Groq streaming chat APIs
│   │   ├── logs.py          # Log history + SSE stream APIs
│   │   └── orders.py        # Order placement/history/cancel APIs
│   └── services/
│       ├── binance_service.py
│       └── groq_service.py
├── frontend/
│   ├── src/
│   │   ├── api/client.js
│   │   ├── components/
│   │   ├── store/useStore.js
│   │   ├── App.jsx
│   │   └── index.css
│   ├── package.json
│   └── vite.config.js
├── bot/
│   ├── __init__.py          # Package exports
│   ├── client.py            # Binance REST API wrapper (HMAC signing, httpx)
│   ├── orders.py            # Order placement logic (market & limit)
│   ├── validators.py        # Pure input validation functions
│   └── logging_config.py    # Logger factory (file + console handlers)
├── cli.py                   # CLI entry point (Typer + Rich)
├── .env                     # Your credentials (never commit this)
├── .env.example             # Credential template
├── Makefile                 # Convenience run targets
├── package.json             # Root scripts for backend/frontend dev
├── requirements.txt         # Python dependencies
└── logs/
    ├── .gitkeep
    ├── market_order_sample.log
    ├── limit_order_sample.log
    └── trading_bot.log      # Auto-created on first run
```

---

## Setup

### 1. Clone the repository
```bash
git clone <your-repo-url>
cd trading_bot
```

### 2. Create and activate a virtual environment
```bash
# Windows
python -m venv venv
venv\Scripts\activate

# macOS / Linux
python -m venv venv
source venv/bin/activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure credentials
```bash
cp .env.example .env
```
Open `.env` and fill in your Binance **Testnet** credentials:
```
BINANCE_API_KEY=your_testnet_api_key_here
BINANCE_API_SECRET=your_testnet_secret_here
```

> **Get testnet credentials:** Register at [testnet.binancefuture.com](https://testnet.binancefuture.com) → API Management → Generate Key.

### 5. Verify the setup
```bash
python cli.py --help
```

---

## Usage

### Place a MARKET order
```bash
# Market BUY
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

# Market SELL
python cli.py place --symbol ETHUSDT --side SELL --type MARKET --quantity 0.01
```

### Place a LIMIT order
```bash
# Limit BUY at 30,000 USDT
python cli.py place --symbol BTCUSDT --side BUY --type LIMIT --quantity 0.002 --price 30000

# Limit SELL at 50,000 USDT
python cli.py place --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.002 --price 50000
```

### Dry-run (validate without placing)
```bash
python cli.py place --symbol BTCUSDT --side BUY --type LIMIT --quantity 0.002 --price 30000 --dry-run
```

### Interactive mode
```bash
python cli.py interactive
```
Guides you through each field one at a time, shows a confirmation table, and uses a live spinner while the order is placed.

### Help
```bash
python cli.py --help
python cli.py place --help
python cli.py interactive --help
```

---

## CLI Options Reference

| Option | Required | Description |
|--------|----------|-------------|
| `--symbol` | ✅ | Trading pair, e.g. `BTCUSDT`, `ETHUSDT` |
| `--side` | ✅ | `BUY` or `SELL` |
| `--type` | ✅ | `MARKET` or `LIMIT` |
| `--quantity` | ✅ | Positive float (e.g. `0.002`) |
| `--price` | LIMIT only | Limit price (e.g. `30000`) |
| `--dry-run` | ❌ | Preview order without sending to API |

---

## Full Stack Quick Start

After validating CLI commands, run the full stack to explore the web experience.

### Single-command option
```bash
npm run dev:all
```

This starts backend and frontend together from the root `package.json` scripts.

Alternative (if `make` is available in your shell):
```bash
make run-all
```

### 1) Start Backend (Terminal 1)
```bash
# From trading_bot/
venv\Scripts\Activate.ps1
uvicorn backend.main:app --reload --port 8000
```

Backend endpoints:
- API root: http://localhost:8000
- Swagger docs: http://localhost:8000/docs

### 2) Start Frontend (Terminal 2)
```bash
# From trading_bot/
cd frontend
npm install
npm run dev
```

Frontend app:
- Web UI: http://localhost:5173

If port `5173` is already in use, Vite will automatically use another port (for example `5174`).

### 3) Suggested Demo Flow
1. Place one MARKET order from CLI.
2. Open Dashboard in web UI and show live balance/positions/insights.
3. Open Orders tab and export filtered order history (CSV/JSON).
4. Open AI Chat, ask a portfolio question, and export conversation (CSV/JSON).
5. Open Logs tab and show real-time streaming logs.

### Full Stack Highlights
- Unified trading stack: CLI + FastAPI backend + React dashboard integrated end-to-end.
- Professional Dashboard: exposure profile, market snapshot, 24h fill-rate, and compact balance timeline from persisted backend snapshots.
- AI Assistant (Groq): account-aware answers using live balance, positions, recent orders, and short conversation memory.
- Better AI UX: quick prompts, online/offline model badge, copy answer, clear chat, CSV/JSON chat export.
- Better Ops UX: onboarding tour for first-time users (Dashboard -> Orders -> AI Chat -> Logs).
- Order Operations: filter/history/cancel + CSV/JSON export for review/reporting.
- Observability: structured log history + live log stream.

### Root development scripts
```bash
npm run dev:backend
npm run dev:frontend
npm run dev:all
```

---

## Sample Output

### Successful MARKET order
```
┌───────────────────────── 📋  Order Request Summary ─────────────────────────┐
│   Symbol         BTCUSDT                                                     │
│   Side           BUY                                                         │
│   Order Type     MARKET                                                      │
│   Quantity       0.001                                                       │
│   Price          N/A (MARKET)                                                │
└─────────────────────────────────────────────────────────────────────────────┘

⠹ Placing order on Binance Testnet…

┌─────────────────────── ✅  Order Placed Successfully ───────────────────────┐
│   Order ID         13039308714                                               │
│   Symbol           BTCUSDT                                                   │
│   Side             BUY                                                       │
│   Type             MARKET                                                    │
│   Status           NEW                                                       │
│   Executed Qty     0.0000                                                    │
│   Avg Price        Pending (LIMIT order not yet filled)                      │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Validation error
```
┌─────────────────────────── ❌  Validation Error ────────────────────────────┐
│  A price is required for LIMIT orders. Add --price <value> to your command  │
│  (e.g. --price 42000).                                                       │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Logging

Logs are written to `logs/trading_bot.log` automatically on first run.

Sample logs are included for documentation/demo purposes:
- `logs/market_order_sample.log`
- `logs/limit_order_sample.log`

| Handler | Level | Format |
|---------|-------|--------|
| File (rotating) | DEBUG | `[TIMESTAMP] [LEVEL   ] [module] - message` |
| Console (stdout) | INFO | `[LEVEL] message` |

**Rotation:** 5 MB per file, 3 backups kept (`trading_bot.log.1`, `.2`, `.3`).

Sample log entries:
```
[2026-04-16 14:38:37] [INFO    ] [__main__]   - CLI [place] invoked | symbol=BTCUSDT | side=BUY | type=MARKET | qty=0.001
[2026-04-16 14:38:37] [DEBUG   ] [bot.client] - Sending order request → {... 'signature': '***'}
[2026-04-16 14:38:38] [DEBUG   ] [bot.client] - Received response [HTTP 200]: {"orderId":13039308714,...}
[2026-04-16 14:38:38] [INFO    ] [bot.orders] - MARKET order placed successfully | orderId=13039308714 | status=NEW
```

> **Security:** The HMAC signature is always masked as `***` in logs. API keys are never logged.

---

## Error Handling

| Scenario | Behaviour |
|----------|-----------|
| Missing `--price` on LIMIT | Validation error panel with fix instructions |
| Invalid `--side` (e.g. `HOLD`) | Validation error panel listing valid values |
| Invalid symbol format | Validation error with example |
| Notional too small (< 50 USDT) | API error panel with Binance error code and message |
| HTTP 4xx / 5xx from Binance | `BinanceAPIError` caught, shown in red panel |
| Network timeout | Timeout panel with retry guidance |
| Connection failure | Connection error panel with DNS guidance |

---

## Tech Stack

| Layer | Library | Purpose |
|-------|---------|---------|
| HTTP client | `httpx` | REST calls to Binance Testnet |
| CLI framework | `typer` | Argument parsing, help generation |
| Terminal UI | `rich` | Panels, tables, spinners, colour |
| Auth signing | `hmac` + `hashlib` (stdlib) | HMAC-SHA256 signature |
| Env management | `python-dotenv` | Load `.env` credentials |
| Logging | `logging` (stdlib) | File + console structured logs |

---

## Assumptions

1. Credentials are stored in `.env` and **never** hardcoded in source files.
2. Quantities must satisfy Binance's minimum notional value (≥ 50 USDT for BTCUSDT futures).
3. LIMIT orders use `timeInForce=GTC` (Good Till Cancelled) by default.
4. All logs are written to `./logs/trading_bot.log`.
5. Python **3.10+** is required (uses `float | None` union type syntax).
6. The bot targets **Binance Futures Testnet** only — base URL: `https://testnet.binancefuture.com`.

---

## Security Notes

- Never commit your `.env` file — it is listed in `.gitignore`.
- The HMAC signature is masked as `***` in all log output.
- API keys are loaded exclusively from environment variables, never hardcoded.

---

## Requirements

```
httpx
typer[all]
python-dotenv
rich
```

Install with:
```bash
pip install -r requirements.txt
```

---

## Full Stack (Web UI + API)

### Architecture
```text
┌──────────────────────────────┐
│      React Web UI (Vite)     │
│  Dashboard / Orders / AI /   │
│         Logs / History       │
└───────────────┬──────────────┘
                                │ HTTP (REST) + SSE
                                ▼
┌──────────────────────────────┐
│        FastAPI Backend       │
│  /api/orders   /api/account  │
│  /api/ai/chat  /api/logs     │
└───────────────┬──────────────┘
                                │
            ┌─────────┴──────────┐
            ▼                    ▼
┌───────────────┐   ┌──────────────────┐
│ Binance       │   │ Groq LLM API     │
│ Futures       │   │ (streaming chat) │
│ Testnet API   │   └──────────────────┘
└───────────────┘
                                │
                                ▼
                 logs/trading_bot.log
```

### Additional Setup
- Get a free Groq API key at https://console.groq.com
- Add `GROQ_API_KEY` to your `.env` file

Example `.env` additions:
```env
BINANCE_API_KEY=your_testnet_api_key_here
BINANCE_API_SECRET=your_testnet_secret_here
GROQ_API_KEY=your_groq_api_key_here
```

### Running the Full Stack
Use the commands from the **Full Stack Quick Start** section above.

Runtime URLs:
- Web UI: http://localhost:5173
- API root: http://localhost:8000
- API docs (Swagger): http://localhost:8000/docs

### API Documentation
Auto-generated docs available at: http://localhost:8000/docs

### Features
- Place Market & Limit orders via web UI
- Real-time account balance & positions
- Order history with filtering
- Cancel open orders
- AI-powered trading assistant (Groq llama3-70b)
- Live log streaming
- Fully integrated with existing CLI bot

### End-to-End Web Flow
1. Open the dashboard at http://localhost:5173 and confirm balance/positions load.
2. Place a MARKET order from the Order Panel.
3. Place a LIMIT order, then cancel it from Order History.
4. Open AI Chat and ask portfolio questions.
5. Open Log Viewer and confirm live updates while placing orders.

### Troubleshooting
- Frontend cannot reach backend:
    - Ensure backend is running at http://localhost:8000.
    - Check CORS origin includes http://localhost:5173 in backend config/.env.
- AI chat not responding:
    - Verify `GROQ_API_KEY` is set.
    - Restart backend after updating environment variables.
- Binance order rejected:
    - Ensure quantity/price satisfy Binance minimum notional constraints.
- Missing logs in Log Viewer:
    - Ensure `logs/trading_bot.log` exists and backend has write permissions.

---

