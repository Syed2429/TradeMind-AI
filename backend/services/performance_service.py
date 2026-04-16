import json
from pathlib import Path
from time import time

SNAPSHOT_PATH = Path("logs") / "balance_snapshots.json"
MAX_SNAPSHOTS = 1000
MIN_SNAPSHOT_INTERVAL_SECONDS = 45


def _ensure_storage() -> None:
    SNAPSHOT_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not SNAPSHOT_PATH.exists():
        SNAPSHOT_PATH.write_text("[]", encoding="utf-8")


def _read_snapshots() -> list[dict]:
    _ensure_storage()
    try:
        payload = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
        if isinstance(payload, list):
            return payload
    except Exception:
        pass
    return []


def _write_snapshots(snapshots: list[dict]) -> None:
    trimmed = snapshots[-MAX_SNAPSHOTS:]
    SNAPSHOT_PATH.write_text(json.dumps(trimmed, ensure_ascii=True), encoding="utf-8")


def record_balance_snapshot(balance: float, source: str = "dashboard") -> None:
    snapshots = _read_snapshots()
    now_ms = int(time() * 1000)

    if snapshots:
        last = snapshots[-1]
        last_ts = int(last.get("timestamp", 0) or 0)
        last_balance = float(last.get("balance", 0.0) or 0.0)

        if (now_ms - last_ts) < MIN_SNAPSHOT_INTERVAL_SECONDS * 1000 and abs(last_balance - balance) < 1e-9:
            return

    snapshots.append(
        {
            "timestamp": now_ms,
            "balance": float(balance),
            "source": source,
        }
    )
    _write_snapshots(snapshots)


def get_balance_snapshots(limit: int = 120) -> list[dict]:
    snapshots = _read_snapshots()
    bounded_limit = max(1, min(limit, 1000))
    return snapshots[-bounded_limit:]
