# bot/orders.py
# Responsibility: Order placement logic.
#                 Builds the correct parameter payload, calls BinanceClient,
#                 and returns a clean structured response dict.
from typing import Any

from bot.client import BinanceClient, BinanceAPIError   # noqa: F401 (re-exported)
from bot.logging_config import get_logger

logger = get_logger(__name__)


# ── Response parser ────────────────────────────────────────────────────────────

def _parse_response(raw: dict[str, Any], order_type: str) -> dict[str, Any]:
    """Extract and normalise key fields from a raw Binance order response.

    Args:
        raw:        Full JSON response dict from Binance.
        order_type: The order type string (``"MARKET"`` or ``"LIMIT"``).

    Returns:
        Structured dict with keys:
        ``orderId``, ``symbol``, ``side``, ``type``,
        ``status``, ``executedQty``, ``avgPrice``, ``raw``.
    """
    return {
        "orderId":     raw.get("orderId", "N/A"),
        "symbol":      raw.get("symbol", "N/A"),
        "side":        raw.get("side", "N/A"),
        "type":        raw.get("type", order_type),
        "status":      raw.get("status", "N/A"),
        "executedQty": raw.get("executedQty", "0"),
        # avgPrice comes back as "0" on open LIMIT orders — keep as-is
        "avgPrice":    raw.get("avgPrice", raw.get("price", "0")),
        "raw":         raw,
    }


# ── Market order ───────────────────────────────────────────────────────────────

def place_market_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    quantity: float,
) -> dict[str, Any]:
    """Place a MARKET order on Binance Futures Testnet.

    Args:
        client:   An initialised :class:`BinanceClient` instance.
        symbol:   Trading pair (e.g. ``"BTCUSDT"``).
        side:     ``"BUY"`` or ``"SELL"``.
        quantity: Order quantity.

    Returns:
        Structured order result dict (see :func:`_parse_response`).

    Raises:
        BinanceAPIError: If Binance returns a non-200 response.
    """
    params = {
        "symbol":   symbol,
        "side":     side,
        "type":     "MARKET",
        "quantity": quantity,
    }

    logger.info(
        "Placing MARKET %s order | symbol=%s | qty=%s",
        side, symbol, quantity,
    )
    logger.debug("Market order params: %s", params)

    raw = client.place_order(params)
    result = _parse_response(raw, "MARKET")

    logger.info(
        "MARKET order placed successfully | orderId=%s | status=%s | "
        "executedQty=%s | avgPrice=%s",
        result["orderId"],
        result["status"],
        result["executedQty"],
        result["avgPrice"],
    )
    return result


# ── Limit order ────────────────────────────────────────────────────────────────

def place_limit_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    quantity: float,
    price: float,
) -> dict[str, Any]:
    """Place a LIMIT GTC order on Binance Futures Testnet.

    Args:
        client:   An initialised :class:`BinanceClient` instance.
        symbol:   Trading pair (e.g. ``"BTCUSDT"``).
        side:     ``"BUY"`` or ``"SELL"``.
        quantity: Order quantity.
        price:    Limit price.

    Returns:
        Structured order result dict (see :func:`_parse_response`).

    Raises:
        BinanceAPIError: If Binance returns a non-200 response.
    """
    params = {
        "symbol":      symbol,
        "side":        side,
        "type":        "LIMIT",
        "quantity":    quantity,
        "price":       price,
        "timeInForce": "GTC",
    }

    logger.info(
        "Placing LIMIT %s order | symbol=%s | qty=%s | price=%s",
        side, symbol, quantity, price,
    )
    logger.debug("Limit order params: %s", params)

    raw = client.place_order(params)
    result = _parse_response(raw, "LIMIT")

    logger.info(
        "LIMIT order placed successfully | orderId=%s | status=%s | "
        "executedQty=%s | avgPrice=%s",
        result["orderId"],
        result["status"],
        result["executedQty"],
        result["avgPrice"],
    )
    return result


# ── Router (public entry point for cli.py) ─────────────────────────────────────

def place_order(
    symbol: str,
    side: str,
    order_type: str,
    quantity: float,
    price: float | None = None,
) -> dict[str, Any]:
    """Route to the correct order function based on *order_type*.

    This is the **single public function** that ``cli.py`` calls.
    It creates and manages a :class:`BinanceClient` internally.

    Args:
        symbol:     Trading pair symbol (e.g. ``"BTCUSDT"``).
        side:       ``"BUY"`` or ``"SELL"``.
        order_type: ``"MARKET"`` or ``"LIMIT"``.
        quantity:   Order quantity.
        price:      Limit price (required when *order_type* is ``"LIMIT"``).

    Returns:
        Structured order result dict.

    Raises:
        BinanceAPIError: Propagated from the client on API errors.
        ValueError:      If routing receives an unexpected order type.
    """
    logger.info(
        "place_order called | symbol=%s | side=%s | type=%s | qty=%s | price=%s",
        symbol, side, order_type, quantity, price,
    )

    with BinanceClient() as client:
        if order_type == "MARKET":
            return place_market_order(client, symbol, side, quantity)
        elif order_type == "LIMIT":
            if price is None:
                raise ValueError(
                    "price is required for LIMIT orders but was not provided to place_order()."
                )
            return place_limit_order(client, symbol, side, quantity, price)
        else:
            raise ValueError(
                f"Unknown order type '{order_type}'. Expected MARKET or LIMIT."
            )
