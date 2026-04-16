# bot/validators.py
# Responsibility: Pure input validation functions.
#                 Raises ValueError with human-readable messages on bad input.
#                 No side effects — does not call the API or perform logging.

import re
from typing import Any

# ── Constants ──────────────────────────────────────────────────────────────────
VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT"}
VALID_QUOTE_CURRENCIES = {"USDT", "BUSD"}

# Binance symbol pattern: uppercase letters/digits only, must end in a known
# quote currency (USDT or BUSD for USDT-M futures).
_SYMBOL_RE = re.compile(r"^[A-Z0-9]{2,}(USDT|BUSD)$")


# ── Individual validators ──────────────────────────────────────────────────────

def validate_symbol(symbol: str) -> str:
    """Validate and normalise a Binance trading symbol.

    Rules:
    - Non-empty string
    - Uppercase alphanumeric characters only
    - Must end in ``USDT`` or ``BUSD`` (USDT-M futures quote currencies)

    Args:
        symbol: Raw symbol string from CLI input.

    Returns:
        The normalised (uppercased, stripped) symbol.

    Raises:
        ValueError: If the symbol does not meet the rules above.
    """
    if not symbol or not symbol.strip():
        raise ValueError("Symbol cannot be empty. Example: BTCUSDT")

    normalised = symbol.strip().upper()

    if not _SYMBOL_RE.match(normalised):
        raise ValueError(
            f"Invalid symbol '{normalised}'. "
            "Symbol must be uppercase alphanumeric and end in USDT or BUSD "
            "(e.g. BTCUSDT, ETHUSDT)."
        )

    return normalised


def validate_side(side: str) -> str:
    """Validate order side.

    Args:
        side: ``"BUY"`` or ``"SELL"`` (case-insensitive).

    Returns:
        The uppercased side string.

    Raises:
        ValueError: If side is not BUY or SELL.
    """
    if not side or not side.strip():
        raise ValueError("Side cannot be empty. Must be BUY or SELL.")

    normalised = side.strip().upper()

    if normalised not in VALID_SIDES:
        raise ValueError(
            f"Invalid side '{side}'. Must be one of: {', '.join(sorted(VALID_SIDES))}."
        )

    return normalised


def validate_order_type(order_type: str) -> str:
    """Validate order type.

    Args:
        order_type: ``"MARKET"`` or ``"LIMIT"`` (case-insensitive).

    Returns:
        The uppercased order type string.

    Raises:
        ValueError: If order_type is not MARKET or LIMIT.
    """
    if not order_type or not order_type.strip():
        raise ValueError("Order type cannot be empty. Must be MARKET or LIMIT.")

    normalised = order_type.strip().upper()

    if normalised not in VALID_ORDER_TYPES:
        raise ValueError(
            f"Invalid order type '{order_type}'. "
            f"Must be one of: {', '.join(sorted(VALID_ORDER_TYPES))}."
        )

    return normalised


def validate_quantity(quantity: float) -> float:
    """Validate order quantity.

    Args:
        quantity: Numeric quantity to trade.

    Returns:
        The quantity as a float.

    Raises:
        ValueError: If quantity is not a positive number greater than zero.
    """
    try:
        qty = float(quantity)
    except (TypeError, ValueError):
        raise ValueError(
            f"Invalid quantity '{quantity}'. Must be a positive number (e.g. 0.001)."
        )

    if qty <= 0:
        raise ValueError(
            f"Quantity must be greater than 0, got {qty}. "
            "Check the minimum lot size for your symbol on Binance Futures."
        )

    return qty


def validate_price(price: float | None, order_type: str) -> float | None:
    """Validate the price field relative to the order type.

    - **LIMIT orders**: price is required and must be > 0.
    - **MARKET orders**: price is not used; returns ``None`` regardless.

    Args:
        price: Price provided by the user, or ``None`` if omitted.
        order_type: Already-validated order type (``"MARKET"`` or ``"LIMIT"``).

    Returns:
        The validated price as a float, or ``None`` for MARKET orders.

    Raises:
        ValueError: If order_type is LIMIT and price is missing or ≤ 0.
    """
    normalised_type = order_type.strip().upper()

    if normalised_type == "MARKET":
        return None  # price is irrelevant for market orders

    # LIMIT path ────────────────────────────────────────────────────────────────
    if price is None:
        raise ValueError(
            "A price is required for LIMIT orders. "
            "Add --price <value> to your command (e.g. --price 42000)."
        )

    try:
        prc = float(price)
    except (TypeError, ValueError):
        raise ValueError(
            f"Invalid price '{price}'. Must be a positive number (e.g. 42000.50)."
        )

    if prc <= 0:
        raise ValueError(
            f"Price must be greater than 0 for LIMIT orders, got {prc}."
        )

    return prc


# ── Aggregate validator ────────────────────────────────────────────────────────

def validate_all(
    symbol: str,
    side: str,
    order_type: str,
    quantity: float,
    price: float | None = None,
) -> dict[str, Any]:
    """Run all validators and return a clean, normalised parameter dictionary.

    This is the single public function that ``cli.py`` and ``orders.py``
    should call.  Validators are executed in a logical order so that the
    earliest error (e.g. missing symbol) is the first one reported.

    Args:
        symbol:     Raw trading pair symbol string.
        side:       Raw order side string.
        order_type: Raw order type string.
        quantity:   Order quantity.
        price:      Limit price (optional for MARKET, required for LIMIT).

    Returns:
        Dictionary with keys: ``symbol``, ``side``, ``order_type``,
        ``quantity``, ``price``.

    Raises:
        ValueError: On the first validation failure encountered.
    """
    clean_symbol = validate_symbol(symbol)
    clean_side = validate_side(side)
    clean_type = validate_order_type(order_type)
    clean_qty = validate_quantity(quantity)
    clean_price = validate_price(price, clean_type)

    return {
        "symbol": clean_symbol,
        "side": clean_side,
        "order_type": clean_type,
        "quantity": clean_qty,
        "price": clean_price,
    }
