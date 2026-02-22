from __future__ import annotations

import time
import uuid
import importlib.util
import os
from collections import Counter, defaultdict, deque
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from rules.harbin_official import TILE_TYPES, parse_hand, tile_to_index
from web.vision import MahjongYoloService

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
CAPTURE_DIR = BASE_DIR / "captures"
CAPTURE_DIR.mkdir(parents=True, exist_ok=True)
MAX_CAPTURE_FILES = 10
VOTE_WINDOW = int(os.getenv("MAHJONG_VOTE_WINDOW", "7"))
VOTE_MIN_COUNT = int(os.getenv("MAHJONG_VOTE_MIN_COUNT", "4"))

ANALYZE_PATH = BASE_DIR.parent / "scripts" / "analyze_13_shanten.py"
ANALYZE_SPEC = importlib.util.spec_from_file_location("mahjong_analyze_13", ANALYZE_PATH)
if ANALYZE_SPEC is None or ANALYZE_SPEC.loader is None:
    raise RuntimeError(f"cannot load analyze module: {ANALYZE_PATH}")
ANALYZE_MOD = importlib.util.module_from_spec(ANALYZE_SPEC)
ANALYZE_SPEC.loader.exec_module(ANALYZE_MOD)
recommend_next_discard = ANALYZE_MOD.recommend_next_discard
recommend_summary_line = ANALYZE_MOD.recommend_summary_line

app = FastAPI(title="Mahjong Camera Gateway")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
VISION = MahjongYoloService()
VOTE_STATE: dict[str, deque[tuple[str, ...] | None]] = defaultdict(lambda: deque(maxlen=VOTE_WINDOW))
VOTE_LOCK = Lock()


def _prune_old_captures(max_files: int = MAX_CAPTURE_FILES) -> None:
    files = [p for p in CAPTURE_DIR.iterdir() if p.is_file()]
    if len(files) <= max_files:
        return
    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    for p in files[max_files:]:
        try:
            p.unlink()
        except FileNotFoundError:
            continue


def _tokens_to_counts(tokens: tuple[str, ...]) -> list[int]:
    counts = [0] * TILE_TYPES
    for tok in tokens:
        idx = tile_to_index(tok)
        counts[idx] += 1
    return counts


def _update_vote_and_pick(client_id: str, tokens: list[str], raw_count: int) -> tuple[tuple[str, ...] | None, dict[str, int]]:
    # Only valid 13-tile snapshots participate in voting; invalid frames still consume a slot.
    snap: tuple[str, ...] | None = tuple(sorted(tokens)) if raw_count == 13 and len(tokens) == 13 else None
    with VOTE_LOCK:
        q = VOTE_STATE[client_id]
        q.append(snap)
        all_frames = len(q)
        valid = [x for x in q if x is not None]
        valid_frames = len(valid)
        if not valid:
            return None, {"all_frames": all_frames, "valid_frames": valid_frames, "best_count": 0}
        best_sig, best_count = Counter(valid).most_common(1)[0]
        if best_count >= VOTE_MIN_COUNT and (best_count * 2 >= all_frames):
            return best_sig, {"all_frames": all_frames, "valid_frames": valid_frames, "best_count": best_count}
        return None, {"all_frames": all_frames, "valid_frames": valid_frames, "best_count": best_count}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health() -> JSONResponse:
    return JSONResponse(
        {
            "ok": True,
            "yolo_enabled": VISION.enabled,
            "yolo_error": VISION.error,
            "model_path": VISION.model_path,
        }
    )


@app.post("/api/frame")
async def ingest_frame(
    frame: UploadFile = File(...),
    client_id: str = Form("anonymous"),
    sent_at_ms: int = Form(0),
    manual_hand: str = Form(""),
) -> JSONResponse:
    # Keep the latest frame for each client for debugging/inference handoff.
    safe_client = "".join(ch for ch in client_id if ch.isalnum() or ch in "-_")[:40] or "anonymous"
    ext = Path(frame.filename or "frame.jpg").suffix.lower() or ".jpg"
    now_ms = int(time.time() * 1000)
    out_name = f"{safe_client}_{now_ms}_{uuid.uuid4().hex[:6]}{ext}"
    out_path = CAPTURE_DIR / out_name

    content = await frame.read()
    out_path.write_bytes(content)
    _prune_old_captures()

    manual_hand = manual_hand.strip()
    source = "yolo"
    strategy = None
    infer = VISION.infer(out_path)
    raw_tokens: list[str] = infer["tokens"]
    raw_counts = infer["counts"]
    raw_count = sum(raw_counts)
    voted_tokens: list[str] = []
    vote_stats = {"all_frames": 0, "valid_frames": 0, "best_count": 0}
    counts: list[int] = [0] * TILE_TYPES

    if manual_hand:
        source = "manual_hand"
        counts = parse_hand(manual_hand)
        voted_tokens = []
    else:
        voted_sig, vote_stats = _update_vote_and_pick(safe_client, raw_tokens, raw_count)
        if voted_sig is not None:
            voted_tokens = list(voted_sig)
            counts = _tokens_to_counts(voted_sig)

    if sum(counts) == 13:
        strategy = recommend_next_discard(counts)
        strategy["summary_line"] = recommend_summary_line(counts)
    elif sum(counts) > 0:
        strategy = {
            "error": f"expected 13 tiles, got {sum(counts)}",
            "recognized_hand_tokens": tokens,
        }

    return JSONResponse(
        {
            "ok": True,
            "client_id": safe_client,
            "saved_file": str(out_path.relative_to(BASE_DIR)),
            "received_bytes": len(content),
            "sent_at_ms": sent_at_ms,
            "server_at_ms": now_ms,
            "source": source,
            "yolo_enabled": infer["enabled"],
            "yolo_error": infer["error"],
            "yolo_latency_ms": infer["latency_ms"],
            "recognized_tokens": voted_tokens,
            "recognized_tile_count": sum(counts),
            "raw_recognized_tokens": raw_tokens,
            "raw_recognized_tile_count": raw_count,
            "vote_window": VOTE_WINDOW,
            "vote_min_count": VOTE_MIN_COUNT,
            "vote_stats": vote_stats,
            "detections": infer["detections"],
            "strategy": strategy,
            "message": "frame received and processed",
        }
    )
