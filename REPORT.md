# 🚀 Project Implementation Report: Binance Futures Testnet Trading Bot

This document outlines everything that has been successfully developed, implemented, and tested in the scope of the Binance Futures Testnet Trading Bot assignment.

---

## 1. 🏗️ Code Architecture & Core Mechanics

The project has been structured into a highly modular, clean architecture separated into distinct layers to isolate API communication, domain logic, and the user interface.

### `bot/client.py` (API Wrapper)
- Designed a custom **`BinanceClient`** class to handle communication with the `https://testnet.binancefuture.com` REST API.
- Implemented **HMAC-SHA256 signature generation**, adding the `timestamp` and secure signed `signature` automatically to all outgoing payloads.
- Managed HTTP connections reliably using `httpx` and Context Managers (`__enter__`, `__exit__`), including robust handling of connection timeouts and DNS errors.
- Masked sensitive data securely by automatically redacting the HMAC signature (`***`) inside the logger output before saving parameters to disk.

### `bot/orders.py` (Business Logic)
- Created explicit `place_market_order` and `place_limit_order` router functions.
- Enforced hardcoded constraints (e.g., automatically applying `timeInForce="GTC"` for Limit orders).
- Built a uniform `_parse_response` mechanism that extracts critical parameters from the Binance payload to display a reliable `orderId`, `status`, `executedQty`, and `avgPrice` inside the CLI.

### `bot/validators.py` (Input Sanitisation)
- Segregated all input validation into pure functions without side effects.
- Implemented Regex validation (`[A-Z0-9]{2,}(USDT|BUSD)$`) to ensure pairs are formatted correctly.
- Created explicit value constraints (Sides: `BUY/SELL`, Order Types: `MARKET/LIMIT`, strictly positive Quantities and Prices).
- Consolidated all the rules into a single `validate_all()` function call that acts as the gateway to the REST client.

---

## 2. 💻 Command Line Interface (CLI)
The interface was built cleanly using `Typer` paired with full terminal visuals provided by `Rich`.

### Standard Operations
- Integrated a highly scalable command structure (`python cli.py place`).
- Created a `--dry-run` flag that leverages the validator layer while preventing the bot from hitting the actual Binance endpoints.
- Developed dynamic response Panels, spin indicators, and structured Tables for rendering payloads clearly to the user.

### Interactive Mode
- Implemented a step-by-step guided journey (`python cli.py interactive`) that uses Rich `Prompt` components.
- Incorporated explicit User Confirmations before a live order is submitted to the exchange.

### Console Improvements
- Overrode the default Windows stdout/stderr streams to explicitly enforce `UTF-8` encoding, preventing potential stack traces on legacy CP1252 consoles for non-ASCII characters.
- Modified the aesthetic design strictly to standard **ASCII bracketed styles** globally by completely removing emojis from the application outputs, fulfilling custom constraints.

---

## 3. 📝 Advanced Logging & Diagnostics
Constructed a dual-channel logging sink in `bot/logging_config.py`.

- **Rotating File Handler (`logs/trading_bot.log`)**:
  - Automatically captures everything at the `DEBUG` level.
  - Automatically establishes directories if they don't exist.
  - Controls infrastructure bloat by natively limiting log sizes to 5 MB per file, and auto-archiving a maximum of 3 historical backups.
- **Stream Handler (`stdout`)**:
  - Publishes real-time metrics strictly at the `INFO` level to keep the CLI experience uncluttered but informative.
  - Explicitly targets `sys.stdout` (instead of standard `stderr`) to prevent PowerShell from inadvertently failing pipelines or reporting exit code `1` errors during normal operations.

---

## 4. 🛡️ Fault Tolerance & Error Handling
We systematically mapped and covered various edge cases during testing:

- **Missing Prices:** Fails explicitly with an instruction panel if a `LIMIT` order is sent without a price.
- **API Violations:** Parses out Binance's native testnet error payload (`code` and `msg`). Example: Prevents limit orders from succeeding if they drop beneath Binance’s 50 USDT minimum notional thresholds.
- **Network Interruptions:** Native fallback Panels instructing users on DNS and Timeout interventions natively handled inside the `_handle_order_errors` block.
- Developed custom `BinanceAPIError` exceptions inside the API Client to differentiate platform constraints from local Python breaks.

---

## 5. ✅ Code Quality, Typing, & Style
Carried out a full codebase linting and documentation audit:
- All logic loops actively strictly enforce comprehensive `typing` definitions mapping precisely expected types (e.g., migrating standard `dict` to `dict[str, Any]`, unpacking Optional `NoReturn` dependencies).
- Generated explicit `Args` and `Returns` Python docstrings across generic internal utilities, wrappers, and standard business logic.
- Eradicated completely the threat of circular dependencies across standard architectures by standardising the `__init__.py` package exports.

---

## 6. 🧪 E2E Test Verification
Local testing of the system passed cleanly across the board:

| Test Suite Scenario | Status | Verified Behaviour |
| :--- | :---: | :--- |
| **MARKET BUY Sequence** | 🟢 PASS | Successfully posted order and parsed internal IDs. |
| **LIMIT BUY Constraints** | 🟢 PASS | Executed reliably; responded when inputs hit minimum lot constraints. |
| **Dry Run Flag Validation** | 🟢 PASS | Successfully navigated system boundaries with no live execution. |
| **Missing Parameter Fault** | 🟢 PASS | Prevented Limit executions seamlessly upon failing to detect Price points. |
| **Invalid Enum Mapping** | 🟢 PASS | Protected the client securely when typing `HOLD` instead of standard sides. |

---

