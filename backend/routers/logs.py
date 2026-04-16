import asyncio
import os
import re
from collections import deque

from fastapi import APIRouter, Request
from sse_starlette.sse import EventSourceResponse

from backend.schemas import LogLine

LOG_FILE_PATH = "logs/trading_bot.log"

_LOG_LINE_RE = re.compile(
    r"^\[(?P<timestamp>[^\]]+)\]\s+\[(?P<level>[^\]]+)\]\s+\[(?P<module>[^\]]+)\]\s+-\s+(?P<message>.*)$"
)

router = APIRouter(prefix="/logs", tags=["Logs"])


def _parse_log_line(raw_line: str) -> LogLine:
    stripped = raw_line.rstrip("\n")
    match = _LOG_LINE_RE.match(stripped)
    if not match:
        return LogLine(
            timestamp="",
            level="INFO",
            module="unknown",
            message=stripped,
            raw=stripped,
        )

    return LogLine(
        timestamp=match.group("timestamp").strip(),
        level=match.group("level").strip(),
        module=match.group("module").strip(),
        message=match.group("message").strip(),
        raw=stripped,
    )


@router.get("/stream")
async def stream_logs(request: Request) -> EventSourceResponse:
    """Stream newly appended log lines over Server-Sent Events."""

    async def event_generator():
        if not os.path.exists(LOG_FILE_PATH):
            while True:
                if await request.is_disconnected():
                    break
                await asyncio.sleep(0.5)
                if os.path.exists(LOG_FILE_PATH):
                    break

        if not os.path.exists(LOG_FILE_PATH):
            return

        with open(LOG_FILE_PATH, "r", encoding="utf-8", errors="replace") as log_file:
            log_file.seek(0, os.SEEK_END)

            while True:
                if await request.is_disconnected():
                    break

                line = log_file.readline()
                if line:
                    yield {"data": line.strip()}
                else:
                    await asyncio.sleep(0.5)

    return EventSourceResponse(event_generator())


@router.get("/history")
async def log_history(lines: int = 100) -> dict:
    """Return the last N parsed log lines from the log file."""
    if not os.path.exists(LOG_FILE_PATH):
        return {"lines": [], "total": 0}

    max_lines = max(1, lines)
    with open(LOG_FILE_PATH, "r", encoding="utf-8", errors="replace") as log_file:
        tail = deque(log_file, maxlen=max_lines)

    parsed = [_parse_log_line(line).model_dump() for line in tail]
    return {"lines": parsed, "total": len(parsed)}
