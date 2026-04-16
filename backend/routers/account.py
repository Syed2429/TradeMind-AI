import asyncio
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException

from backend.schemas import (
    AccountInsightsResponse,
    AccountResponse,
    BalanceInfo,
    PerformanceTimelineResponse,
    PositionInfo,
)
from backend.services import binance_service
from backend.services.performance_service import get_balance_snapshots, record_balance_snapshot

router = APIRouter(prefix="/account", tags=["Account"])


def _is_non_zero_position_amt(value: str) -> bool:
    try:
        return abs(float(str(value))) > 0.0
    except (TypeError, ValueError):
        return False


def _normalize_position(item: dict) -> dict:
    """Map Binance position payload keys to PositionInfo schema."""
    return {
        "symbol": item.get("symbol", ""),
        "positionAmt": str(item.get("positionAmt", "0")),
        "entryPrice": str(item.get("entryPrice", "0")),
        "unrealizedProfit": str(item.get("unrealizedProfit", item.get("unRealizedProfit", "0"))),
        "leverage": str(item.get("leverage", "0")),
    }


def _to_float(value: str | float | int | None) -> float:
    try:
        return float(str(value or 0))
    except (TypeError, ValueError):
        return 0.0


@router.get("/balance", response_model=list[BalanceInfo])
async def get_balance() -> list[BalanceInfo]:
    """Return account balances filtered to assets with balance > 0."""
    try:
        balances = await binance_service.get_account_balance()
        filtered = [
            item
            for item in balances
            if float(str(item.get("balance", "0") or "0")) > 0
        ]
        return [BalanceInfo(**item) for item in filtered]
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/positions", response_model=list[PositionInfo])
async def get_positions() -> list[PositionInfo]:
    """Return currently active positions where positionAmt is not zero."""
    try:
        positions = await binance_service.get_positions()
        active = [
            item
            for item in positions
            if _is_non_zero_position_amt(item.get("positionAmt", "0"))
        ]
        return [PositionInfo(**_normalize_position(item)) for item in active]
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/summary", response_model=AccountResponse)
async def get_account_summary() -> AccountResponse:
    """Fetch balances and positions concurrently and return a combined summary."""
    try:
        balances, positions = await asyncio.gather(
            binance_service.get_account_balance(),
            binance_service.get_positions(),
        )

        filtered_balances = [
            item
            for item in balances
            if float(str(item.get("balance", "0") or "0")) > 0
        ]
        active_positions = [
            item
            for item in positions
            if _is_non_zero_position_amt(item.get("positionAmt", "0"))
        ]

        usdt_item = next((item for item in filtered_balances if item.get("asset") == "USDT"), None)
        if usdt_item is not None:
            available = _to_float(usdt_item.get("availableBalance") or usdt_item.get("balance"))
            record_balance_snapshot(available, source="summary")

        return AccountResponse(
            balances=[BalanceInfo(**item) for item in filtered_balances],
            positions=[PositionInfo(**_normalize_position(item)) for item in active_positions],
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/insights", response_model=AccountInsightsResponse)
async def get_account_insights() -> AccountInsightsResponse:
    """Return dashboard-ready performance and exposure insights."""
    try:
        balances, positions, recent_orders, btc_price, eth_price = await asyncio.gather(
            binance_service.get_account_balance(),
            binance_service.get_positions(),
            binance_service.get_recent_orders(limit=120),
            binance_service.get_symbol_price("BTCUSDT"),
            binance_service.get_symbol_price("ETHUSDT"),
        )

        total_balance = sum(_to_float(item.get("balance")) for item in balances)
        active_positions = [
            item
            for item in positions
            if _is_non_zero_position_amt(item.get("positionAmt", "0"))
        ]

        long_exposure = 0.0
        short_exposure = 0.0
        unrealized = 0.0
        symbol_weight: dict[str, float] = {}

        for item in active_positions:
            amt = _to_float(item.get("positionAmt"))
            mark = _to_float(item.get("markPrice") or item.get("entryPrice"))
            notional = abs(amt * mark)
            unrealized += _to_float(item.get("unrealizedProfit") or item.get("unRealizedProfit"))

            symbol = str(item.get("symbol", "")).strip() or "UNKNOWN"
            symbol_weight[symbol] = symbol_weight.get(symbol, 0.0) + notional

            if amt >= 0:
                long_exposure += notional
            else:
                short_exposure += notional

        usdt_item = next((item for item in balances if item.get("asset") == "USDT"), None)
        if usdt_item is not None:
            available = _to_float(usdt_item.get("availableBalance") or usdt_item.get("balance"))
            record_balance_snapshot(available, source="insights")

        now = datetime.now(timezone.utc)
        cutoff = now - timedelta(hours=24)
        recent_24h = []
        for order in recent_orders:
            ts = int(_to_float(order.get("updateTime") or order.get("time")))
            if ts <= 0:
                continue
            order_time = datetime.fromtimestamp(ts / 1000, tz=timezone.utc)
            if order_time >= cutoff:
                recent_24h.append(order)

        orders_24h = len(recent_24h)
        filled_24h = sum(1 for item in recent_24h if str(item.get("status", "")).upper() == "FILLED")
        fill_rate = (filled_24h / orders_24h * 100.0) if orders_24h else 0.0

        if long_exposure > short_exposure:
            skew = "LONG"
        elif short_exposure > long_exposure:
            skew = "SHORT"
        else:
            skew = "NEUTRAL"

        top_symbol = None
        if symbol_weight:
            top_symbol = max(symbol_weight.items(), key=lambda item: item[1])[0]

        return AccountInsightsResponse(
            totalBalanceUsdt=round(total_balance, 4),
            activePositions=len(active_positions),
            longExposureNotional=round(long_exposure, 4),
            shortExposureNotional=round(short_exposure, 4),
            exposureSkew=skew,
            orders24h=orders_24h,
            fillRate24h=round(fill_rate, 2),
            unrealizedPnl=round(unrealized, 4),
            topSymbol=top_symbol,
            btcPrice=btc_price,
            ethPrice=eth_price,
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/performance", response_model=PerformanceTimelineResponse)
async def get_performance_timeline(limit: int = 120) -> PerformanceTimelineResponse:
    """Return persisted USDT balance snapshots for compact timeline charts."""
    try:
        snapshots = get_balance_snapshots(limit=limit)
        return PerformanceTimelineResponse(snapshots=snapshots)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
