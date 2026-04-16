import httpx
from fastapi import APIRouter, HTTPException

from bot.client import BinanceAPIError
from bot.validators import validate_all, validate_symbol
from backend.schemas import OrderHistoryResponse, OrderRequest, OrderResponse
from backend.services import binance_service

router = APIRouter(prefix="/orders", tags=["Orders"])


def _normalize_order(order: dict, fallback: dict | None = None) -> OrderResponse:
    source = fallback or {}
    order_id_raw = order.get("orderId", source.get("orderId", 0))
    try:
        order_id = int(order_id_raw)
    except (TypeError, ValueError):
        order_id = 0

    return OrderResponse(
        orderId=order_id,
        symbol=str(order.get("symbol", source.get("symbol", ""))),
        side=str(order.get("side", source.get("side", ""))),
        type=str(order.get("type", source.get("type", ""))),
        status=str(order.get("status", source.get("status", "UNKNOWN"))),
        executedQty=str(order.get("executedQty", source.get("executedQty", "0"))),
        avgPrice=str(order.get("avgPrice", order.get("price", source.get("avgPrice", "0")))),
        origQty=str(order.get("origQty", source.get("origQty", "0"))),
        raw=order,
    )


@router.post("", response_model=OrderResponse, include_in_schema=False)
@router.post("/", response_model=OrderResponse)
async def place_order(request: OrderRequest) -> OrderResponse:
    """Place a MARKET or LIMIT order on Binance Futures Testnet.

    Input is validated with existing bot validators before dispatching to
    the async service wrapper.
    """
    try:
        validate_all(
            symbol=request.symbol,
            side=request.side,
            order_type=request.order_type,
            quantity=request.quantity,
            price=request.price,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    try:
        result = await binance_service.place_order(
            symbol=request.symbol,
            side=request.side,
            order_type=request.order_type,
            quantity=request.quantity,
            price=request.price,
        )
        return OrderResponse(**result)
    except BinanceAPIError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except (httpx.ConnectError, httpx.TimeoutException) as exc:
        raise HTTPException(status_code=503, detail="Binance unreachable") from exc
    except HTTPException as exc:
        if exc.status_code in (502, 504):
            raise HTTPException(status_code=503, detail="Binance unreachable") from exc
        raise


@router.get("/history", response_model=OrderHistoryResponse)
async def get_order_history(symbol: str | None = None, limit: int = 20) -> OrderHistoryResponse:
    """Fetch order history for a symbol or current open orders when symbol is omitted."""
    try:
        if symbol is not None:
            validate_symbol(symbol)

        orders = await binance_service.get_order_history(symbol=symbol, limit=limit)
        normalized = [_normalize_order(order) for order in orders]
        return OrderHistoryResponse(orders=normalized, total=len(normalized))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except HTTPException as exc:
        if exc.status_code in (502, 504):
            raise HTTPException(status_code=503, detail="Binance unreachable") from exc
        raise


@router.get("/{order_id}")
async def get_order(order_id: int, symbol: str) -> dict:
    """Fetch a single order by Binance order id and symbol."""
    try:
        clean_symbol = validate_symbol(symbol)
        order = await binance_service.get_order(clean_symbol, order_id)
        normalized = _normalize_order(order, {"orderId": order_id, "symbol": clean_symbol})
        return normalized.model_dump()
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except HTTPException as exc:
        if exc.status_code in (502, 504):
            raise HTTPException(status_code=503, detail="Binance unreachable") from exc
        raise


@router.delete("/{order_id}")
async def cancel_order(order_id: int, symbol: str) -> dict:
    """Cancel an open order and return a confirmation payload."""
    try:
        clean_symbol = validate_symbol(symbol)
        await binance_service.cancel_order(clean_symbol, order_id)
        return {"message": "Order cancelled", "orderId": order_id}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except HTTPException as exc:
        if exc.status_code in (502, 504):
            raise HTTPException(status_code=503, detail="Binance unreachable") from exc
        raise
