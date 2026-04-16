from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


# -- ORDER SCHEMAS ------------------------------------------------------------
class OrderRequest(BaseModel):
    symbol: str
    side: Literal["BUY", "SELL"]
    order_type: Literal["MARKET", "LIMIT"] = Field(alias="type")
    quantity: float = Field(gt=0)
    price: float | None = Field(default=None, gt=0)

    model_config = ConfigDict(populate_by_name=True)

    @field_validator("symbol")
    @classmethod
    def validate_symbol(cls, value: str) -> str:
        symbol = value.strip()
        if not symbol:
            raise ValueError("symbol cannot be empty")
        if symbol != symbol.upper():
            raise ValueError("symbol must be uppercase")
        return symbol

    @model_validator(mode="after")
    def validate_price_for_order_type(self) -> "OrderRequest":
        if self.order_type == "LIMIT" and self.price is None:
            raise ValueError("price is required for LIMIT orders")
        if self.order_type == "MARKET":
            self.price = None
        return self


class OrderResponse(BaseModel):
    orderId: int
    symbol: str
    side: str
    type: str
    status: str
    executedQty: str
    avgPrice: str
    origQty: str
    raw: dict[str, Any]


class OrderHistoryResponse(BaseModel):
    orders: list[OrderResponse]
    total: int


# -- ACCOUNT SCHEMAS ----------------------------------------------------------
class BalanceInfo(BaseModel):
    asset: str
    balance: str
    availableBalance: str


class PositionInfo(BaseModel):
    symbol: str
    positionAmt: str
    entryPrice: str
    unrealizedProfit: str
    leverage: str


class AccountResponse(BaseModel):
    balances: list[BalanceInfo]
    positions: list[PositionInfo]


class AccountInsightsResponse(BaseModel):
    totalBalanceUsdt: float
    activePositions: int
    longExposureNotional: float
    shortExposureNotional: float
    exposureSkew: Literal["LONG", "SHORT", "NEUTRAL"]
    orders24h: int
    fillRate24h: float
    unrealizedPnl: float
    topSymbol: str | None = None
    btcPrice: str | None = None
    ethPrice: str | None = None


class BalanceSnapshot(BaseModel):
    timestamp: int
    balance: float
    source: str = "system"


class PerformanceTimelineResponse(BaseModel):
    snapshots: list[BalanceSnapshot]


# -- AI CHAT SCHEMAS ----------------------------------------------------------
class ChatContext(BaseModel):
    class ChatTurn(BaseModel):
        role: Literal["user", "assistant"]
        content: str

    balance: str | None = None
    positions: list[dict[str, Any]] = Field(default_factory=list)
    recent_orders: list[dict[str, Any]] = Field(default_factory=list)
    btc_price: str | None = None
    eth_price: str | None = None
    chat_history: list[ChatTurn] = Field(default_factory=list)


class ChatRequest(BaseModel):
    message: str
    context: ChatContext = Field(default_factory=ChatContext)

    @field_validator("message")
    @classmethod
    def validate_message(cls, value: str) -> str:
        message = value.strip()
        if not message:
            raise ValueError("message cannot be empty")
        return message


# -- LOG SCHEMAS --------------------------------------------------------------
class LogLine(BaseModel):
    timestamp: str
    level: str
    module: str
    message: str
    raw: str
