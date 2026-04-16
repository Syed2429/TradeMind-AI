from typing import AsyncGenerator

from groq import AsyncGroq

from backend.config import GROQ_API_KEY
from backend.schemas import ChatContext, ChatRequest
from . import binance_service

SYSTEM_PROMPT_TEMPLATE = """
You are TradeMind, an expert crypto trading assistant integrated with the user's
Binance Futures Testnet account.

Current Account State:
- USDT Balance: {balance}
- Open Positions: {positions}
- Recent Orders (last 5): {recent_orders}
- BTC/USDT Price: {btc_price}
- ETH/USDT Price: {eth_price}

You are concise, data-driven, and honest about risks. This is a testnet environment.
Never guarantee outcomes. Always explain your reasoning briefly.
Respond in 2-4 sentences unless the user asks for detail.
When useful, format your reply as:
- Insight: one-sentence conclusion
- Why: 1-2 short bullets from the provided data
- Next step: one practical action
""".strip()

GROQ_MODEL = "llama-3.3-70b-versatile"


async def _build_context(context: ChatContext) -> ChatContext:
    balance = context.balance
    positions = context.positions
    recent_orders = context.recent_orders
    btc_price = context.btc_price
    eth_price = context.eth_price

    if balance is None or not positions:
        try:
            account = await binance_service.get_account_balance()
            if balance is None:
                usdt = next((item for item in account if item.get("asset") == "USDT"), None)
                if usdt:
                    balance = str(usdt.get("availableBalance") or usdt.get("balance") or "N/A")
        except Exception:
            pass

    if not positions:
        try:
            positions = await binance_service.get_positions()
        except Exception:
            positions = []

    if not recent_orders:
        try:
            recent_orders = await binance_service.get_recent_orders(limit=5)
        except Exception:
            recent_orders = []

    if btc_price is None:
        btc_price = await binance_service.get_symbol_price("BTCUSDT")
    if eth_price is None:
        eth_price = await binance_service.get_symbol_price("ETHUSDT")

    return ChatContext(
        balance=balance,
        positions=positions,
        recent_orders=recent_orders,
        btc_price=btc_price,
        eth_price=eth_price,
        chat_history=context.chat_history,
    )


async def stream_chat_response(request: ChatRequest) -> AsyncGenerator[str, None]:
    """Stream Groq chat completion tokens for the provided request."""
    if not GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY is not configured")

    context = await _build_context(request.context)

    system_prompt = SYSTEM_PROMPT_TEMPLATE.format(
        balance=context.balance or "N/A",
        positions=context.positions or [],
        recent_orders=(context.recent_orders or [])[:5],
        btc_price=context.btc_price or "N/A",
        eth_price=context.eth_price or "N/A",
    )

    history_messages = []
    for item in (context.chat_history or [])[-6:]:
        history_messages.append({"role": item.role, "content": item.content})

    client = AsyncGroq(api_key=GROQ_API_KEY)

    try:
        stream = await client.chat.completions.create(
            model=GROQ_MODEL,
            stream=True,
            temperature=0.4,
            messages=[
                {"role": "system", "content": system_prompt},
                *history_messages,
                {"role": "user", "content": request.message},
            ],
        )

        async for chunk in stream:
            if chunk.choices and chunk.choices[0].delta:
                yield chunk.choices[0].delta.content or ""
            else:
                yield ""
    except Exception as exc:
        yield f"I could not complete the Groq request right now: {exc}"
