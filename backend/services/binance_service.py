import asyncio
from typing import Any

import httpx
from fastapi import HTTPException

from bot.client import BinanceAPIError, BinanceClient
from bot.logging_config import get_logger
from bot.orders import place_order as sync_place_order

logger = get_logger(__name__)


def _is_non_zero_position_amt(value: Any) -> bool:
    try:
        return abs(float(str(value))) > 0.0
    except (TypeError, ValueError):
        return False


def _to_http_exception(exc: Exception) -> HTTPException:
    if isinstance(exc, BinanceAPIError):
        return HTTPException(status_code=exc.status_code, detail=exc.message)
    if isinstance(exc, httpx.TimeoutException):
        return HTTPException(status_code=504, detail="Binance request timed out")
    if isinstance(exc, httpx.ConnectError):
        return HTTPException(status_code=502, detail="Could not connect to Binance Testnet")
    return HTTPException(status_code=500, detail=str(exc))


def _sync_signed_request(method: str, endpoint: str, params: dict[str, Any] | None = None) -> Any:
    request_params = params or {}

    with BinanceClient() as client:
        signed_params = client._sign_params(request_params)
        loggable = {k: ("***" if k == "signature" else v) for k, v in signed_params.items()}
        logger.info("Binance %s %s params=%s", method.upper(), endpoint, loggable)

        try:
            response = client._http.request(
                method=method.upper(),
                url=endpoint,
                params=signed_params,
                headers=client._get_headers(),
            )
        except (httpx.TimeoutException, httpx.ConnectError):
            raise

        logger.info("Binance response %s %s", response.status_code, endpoint)
        logger.debug("Binance raw response body: %s", response.text)

        if response.status_code != 200:
            try:
                error_body = response.json()
                error_msg = error_body.get("msg", response.text)
                error_code = error_body.get("code", response.status_code)
            except Exception:
                error_msg = response.text
                error_code = response.status_code

            raise BinanceAPIError(response.status_code, f"(code {error_code}) {error_msg}")

        return response.json()


async def place_order(
    symbol: str,
    side: str,
    order_type: str,
    quantity: float,
    price: float | None = None,
) -> dict[str, Any]:
    """Run bot/orders.place_order in a worker thread and normalize response."""
    logger.info(
        "place_order requested | symbol=%s side=%s type=%s quantity=%s price=%s",
        symbol,
        side,
        order_type,
        quantity,
        price,
    )

    try:
        result = await asyncio.to_thread(
            sync_place_order,
            symbol,
            side,
            order_type,
            quantity,
            price,
        )
    except Exception as exc:
        logger.error("place_order failed: %s", exc)
        raise _to_http_exception(exc) from exc

    raw = result.get("raw", {})
    normalized = {
        "orderId": int(result.get("orderId", 0)),
        "symbol": str(result.get("symbol", symbol)),
        "side": str(result.get("side", side)),
        "type": str(result.get("type", order_type)),
        "status": str(result.get("status", "UNKNOWN")),
        "executedQty": str(result.get("executedQty", "0")),
        "avgPrice": str(result.get("avgPrice", raw.get("avgPrice", "0"))),
        "origQty": str(raw.get("origQty", quantity)),
        "raw": raw if isinstance(raw, dict) else {},
    }
    logger.info("place_order success | orderId=%s status=%s", normalized["orderId"], normalized["status"])
    return normalized


async def get_order_history(symbol: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
    """Fetch order history from Binance using allOrders or openOrders."""
    effective_limit = max(1, min(limit, 100))

    try:
        if symbol:
            payload = await asyncio.to_thread(
                _sync_signed_request,
                "GET",
                "/fapi/v1/allOrders",
                {"symbol": symbol, "limit": effective_limit},
            )
            orders = payload if isinstance(payload, list) else []
        else:
            payload = await asyncio.to_thread(
                _sync_signed_request,
                "GET",
                "/fapi/v1/openOrders",
                {},
            )
            orders = payload if isinstance(payload, list) else []
            orders = orders[:effective_limit]

        logger.info("get_order_history success | symbol=%s count=%s", symbol, len(orders))
        return orders
    except Exception as exc:
        logger.error("get_order_history failed: %s", exc)
        raise _to_http_exception(exc) from exc


async def get_order(symbol: str, order_id: int) -> dict[str, Any]:
    """Fetch a single order by symbol and order id."""
    try:
        payload = await asyncio.to_thread(
            _sync_signed_request,
            "GET",
            "/fapi/v1/order",
            {"symbol": symbol, "orderId": order_id},
        )
        logger.info("get_order success | symbol=%s orderId=%s", symbol, order_id)
        return payload if isinstance(payload, dict) else {}
    except Exception as exc:
        logger.error("get_order failed | symbol=%s orderId=%s error=%s", symbol, order_id, exc)
        raise _to_http_exception(exc) from exc


async def get_account_balance() -> list[dict[str, Any]]:
    """Fetch account balances and return only assets with positive balance."""
    try:
        payload = await asyncio.to_thread(_sync_signed_request, "GET", "/fapi/v2/balance", {})
        balances = payload if isinstance(payload, list) else []
        non_zero = [
            item
            for item in balances
            if float(str(item.get("balance", "0") or "0")) > 0
        ]
        logger.info("get_account_balance success | assets=%s", len(non_zero))
        return non_zero
    except Exception as exc:
        logger.error("get_account_balance failed: %s", exc)
        raise _to_http_exception(exc) from exc


async def get_positions() -> list[dict[str, Any]]:
    """Fetch position risk and return only active positions."""
    try:
        payload = await asyncio.to_thread(_sync_signed_request, "GET", "/fapi/v2/positionRisk", {})
        positions = payload if isinstance(payload, list) else []
        active = [
            item
            for item in positions
            if _is_non_zero_position_amt(item.get("positionAmt", "0"))
        ]
        logger.info("get_positions success | active_positions=%s", len(active))
        return active
    except Exception as exc:
        logger.error("get_positions failed: %s", exc)
        raise _to_http_exception(exc) from exc


async def cancel_order(symbol: str, order_id: int) -> dict[str, Any]:
    """Cancel an order by symbol and order id."""
    try:
        result = await asyncio.to_thread(
            _sync_signed_request,
            "DELETE",
            "/fapi/v1/order",
            {"symbol": symbol, "orderId": order_id},
        )
        logger.info("cancel_order success | symbol=%s orderId=%s", symbol, order_id)
        return result if isinstance(result, dict) else {}
    except Exception as exc:
        logger.error("cancel_order failed | symbol=%s orderId=%s error=%s", symbol, order_id, exc)
        raise _to_http_exception(exc) from exc


async def get_recent_orders(limit: int = 20) -> list[dict[str, Any]]:
    """Fetch recent orders from common symbols and return newest first."""
    symbols = ("BTCUSDT", "ETHUSDT", "BNBUSDT")
    try:
        responses = await asyncio.gather(
            *(get_order_history(symbol=symbol, limit=limit) for symbol in symbols),
            return_exceptions=True,
        )

        merged: list[dict[str, Any]] = []
        for payload in responses:
            if isinstance(payload, list):
                merged.extend(payload)

        merged.sort(key=lambda item: int(item.get("updateTime", item.get("time", 0)) or 0), reverse=True)
        return merged[:limit]
    except Exception as exc:
        logger.error("get_recent_orders failed: %s", exc)
        raise _to_http_exception(exc) from exc


async def get_symbol_price(symbol: str) -> str | None:
    """Fetch current futures symbol price from public ticker endpoint."""
    try:
        with BinanceClient() as client:
            response = await asyncio.to_thread(
                client._http.get,
                "/fapi/v1/ticker/price",
                params={"symbol": symbol},
            )

            if response.status_code != 200:
                logger.warning("get_symbol_price non-200 | symbol=%s status=%s", symbol, response.status_code)
                return None

            payload = response.json()
            return str(payload.get("price")) if isinstance(payload, dict) else None
    except Exception as exc:
        logger.warning("get_symbol_price failed | symbol=%s error=%s", symbol, exc)
        return None
