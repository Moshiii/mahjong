from __future__ import annotations

import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from rules.harbin_official import TILE_TYPES, tile_to_index

try:
    from ultralytics import YOLO  # type: ignore
except Exception:  # pragma: no cover
    YOLO = None


@dataclass(frozen=True)
class Detection:
    token: str
    conf: float
    x1: float
    y1: float
    x2: float
    y2: float


def _normalize_tile_label(label: str) -> str | None:
    s = label.strip().lower().replace("_", "").replace("-", "").replace(" ", "")
    alias = {
        "z": "z",
        "zhong": "z",
        "red": "z",
        "reddragon": "z",
        "hongzhong": "z",
    }
    if s in alias:
        return alias[s]

    # e.g. 1w, w1, 1wan, wan1, 1m, m1, 1bamboo...
    if len(s) >= 2 and s[0].isdigit():
        rank = s[0]
        tail = s[1:]
    elif len(s) >= 2 and s[-1].isdigit():
        rank = s[-1]
        tail = s[:-1]
    else:
        return None

    if rank < "1" or rank > "9":
        return None
    if tail == "z":
        # Riichi honor numbering commonly uses 7z as red dragon.
        if rank in {"7", "5"}:
            return "z"
        return None
    suit_map = {
        "w": "w",
        "wan": "w",
        "m": "w",
        "man": "w",
        "character": "w",
        "characters": "w",
        "t": "t",
        "s": "t",
        "sou": "t",
        "suo": "t",
        "bamboo": "t",
        "bamboos": "t",
        "b": "b",
        "p": "b",
        "pin": "b",
        "tong": "b",
        "dot": "b",
        "dots": "b",
        "circle": "b",
        "circles": "b",
    }
    suit = suit_map.get(tail)
    if suit is None:
        return None
    return f"{rank}{suit}"


class MahjongYoloService:
    def __init__(self) -> None:
        # Default to a generic YOLO model for local smoke test.
        # Replace with a mahjong-specific model via MAHJONG_MODEL_PATH.
        self.model_path = os.getenv("MAHJONG_MODEL_PATH", "yolov8n.pt").strip()
        self.conf = float(os.getenv("MAHJONG_YOLO_CONF", "0.35"))
        self.iou = float(os.getenv("MAHJONG_YOLO_IOU", "0.5"))
        self.imgsz = int(os.getenv("MAHJONG_YOLO_IMGSZ", "960"))
        self.device = os.getenv("MAHJONG_YOLO_DEVICE", "mps").strip() or "mps"
        self.model: Any | None = None
        self.error: str | None = None
        self.enabled = False
        self._load_model()

    def _load_model(self) -> None:
        if YOLO is None:
            self.error = "ultralytics not installed"
            return
        path = Path(self.model_path)
        try:
            source = str(path) if path.exists() else self.model_path
            self.model = YOLO(source)
            self.enabled = True
            self.error = None
        except Exception as exc:  # pragma: no cover
            self.error = f"failed to load model: {exc}"

    def infer(self, image_path: Path) -> dict[str, Any]:
        if not self.enabled or self.model is None:
            return {
                "enabled": False,
                "error": self.error,
                "detections": [],
                "tokens": [],
                "counts": [0] * TILE_TYPES,
                "latency_ms": 0,
            }

        started = time.time()
        try:
            result = self.model.predict(
                source=str(image_path),
                conf=self.conf,
                iou=self.iou,
                imgsz=self.imgsz,
                device=self.device,
                verbose=False,
            )[0]
            latency_ms = int((time.time() - started) * 1000)
        except Exception as exc:
            return {
                "enabled": False,
                "error": f"inference failed: {exc}",
                "detections": [],
                "tokens": [],
                "counts": [0] * TILE_TYPES,
                "latency_ms": int((time.time() - started) * 1000),
            }

        names = result.names
        out: list[Detection] = []
        for b in result.boxes:
            cls_id = int(b.cls.item())
            label = names.get(cls_id, str(cls_id))
            token = _normalize_tile_label(label)
            if token is None:
                continue
            x1, y1, x2, y2 = b.xyxy[0].tolist()
            out.append(
                Detection(
                    token=token,
                    conf=float(b.conf.item()),
                    x1=float(x1),
                    y1=float(y1),
                    x2=float(x2),
                    y2=float(y2),
                )
            )

        # Pick top detections by confidence with tile-count cap, then sort left-to-right.
        out.sort(key=lambda d: d.conf, reverse=True)
        counts = [0] * TILE_TYPES
        kept: list[Detection] = []
        for d in out:
            idx = tile_to_index(d.token)
            if counts[idx] >= 4:
                continue
            counts[idx] += 1
            kept.append(d)
            if len(kept) >= 13:
                break
        kept.sort(key=lambda d: (d.y1, d.x1))
        tokens = [d.token for d in kept]

        return {
            "enabled": True,
            "error": None,
            "detections": [
                {
                    "token": d.token,
                    "conf": round(d.conf, 4),
                    "x1": round(d.x1, 1),
                    "y1": round(d.y1, 1),
                    "x2": round(d.x2, 1),
                    "y2": round(d.y2, 1),
                }
                for d in kept
            ],
            "tokens": tokens,
            "counts": counts,
            "latency_ms": latency_ms,
        }
