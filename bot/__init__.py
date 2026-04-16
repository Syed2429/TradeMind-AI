# bot/__init__.py
# Trading Bot package — exposes the public API for convenience.

from bot.client import BinanceClient, BinanceAPIError
from bot.orders import place_order, place_market_order, place_limit_order
from bot.validators import validate_all
from bot.logging_config import get_logger

__all__ = [
    "BinanceClient",
    "BinanceAPIError",
    "place_order",
    "place_market_order",
    "place_limit_order",
    "validate_all",
    "get_logger",
]
