from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from backend.config import GROQ_API_KEY
from backend.schemas import ChatRequest
from backend.services import groq_service

router = APIRouter(prefix="/ai", tags=["AI Assistant"])

STARTER_PROMPTS = [
    "Summarize my current portfolio risk in plain English.",
    "What is my biggest exposure right now and why?",
    "Give me a conservative testnet trade idea with risk limits.",
    "Review my last 5 orders and suggest one improvement.",
]


@router.post("/chat")
async def chat(request: ChatRequest) -> StreamingResponse:
    """Stream AI assistant response tokens from Groq."""
    if not GROQ_API_KEY:
        raise HTTPException(status_code=503, detail="GROQ_API_KEY is not configured")

    try:
        generator = groq_service.stream_chat_response(request)
        return StreamingResponse(generator, media_type="text/event-stream")
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Groq service unavailable: {exc}") from exc


@router.get("/status")
async def ai_status() -> dict[str, str]:
    """Return AI provider and model readiness status."""
    status = "ready" if GROQ_API_KEY else "missing-api-key"
    return {
        "model": groq_service.GROQ_MODEL,
        "provider": "Groq",
        "status": status,
    }


@router.get("/starter-prompts")
async def get_starter_prompts() -> dict[str, list[str]]:
    """Return curated starter prompts for a friendlier chat experience."""
    return {"prompts": STARTER_PROMPTS}
