from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.config import ALLOWED_ORIGINS
from backend.routers import account, ai_chat, logs, orders

import utils.transport
import utils.session
app = FastAPI(title="TradeMind API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS or ["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(orders.router, prefix="/api")
app.include_router(account.router, prefix="/api")
app.include_router(ai_chat.router, prefix="/api")
app.include_router(logs.router, prefix="/api")


@app.get("/")
def health_check() -> dict[str, str]:
    return {"status": "ok", "bot": "TradeMind"}
