#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODEL_PATH_DEFAULT="$ROOT_DIR/models/mahjong-yolon-best.pt"
CERT_DIR="$ROOT_DIR/certs"
CERT_FILE="$CERT_DIR/local-cert.pem"
KEY_FILE="$CERT_DIR/local-key.pem"

HOST="${HOST:-0.0.0.0}"
PORT="${PORT:-8443}"
MODEL_PATH="${MAHJONG_MODEL_PATH:-$MODEL_PATH_DEFAULT}"
DEVICE="${MAHJONG_YOLO_DEVICE:-mps}"
CONF="${MAHJONG_YOLO_CONF:-0.35}"
IOU="${MAHJONG_YOLO_IOU:-0.5}"
IMGSZ="${MAHJONG_YOLO_IMGSZ:-960}"

if [[ ! -f "$MODEL_PATH" ]]; then
  echo "model not found: $MODEL_PATH" >&2
  echo "Please download it first or set MAHJONG_MODEL_PATH." >&2
  exit 1
fi

if ! command -v openssl >/dev/null 2>&1; then
  echo "openssl not found. Please install openssl first." >&2
  exit 1
fi

mkdir -p "$CERT_DIR"
if [[ ! -f "$CERT_FILE" || ! -f "$KEY_FILE" ]]; then
  echo "Generating self-signed certificate under $CERT_DIR ..."
  openssl req -x509 -nodes -newkey rsa:2048 \
    -keyout "$KEY_FILE" \
    -out "$CERT_FILE" \
    -days 3650 \
    -subj "/C=US/ST=Local/L=Local/O=Mahjong/CN=localhost" >/dev/null 2>&1
fi

export MAHJONG_MODEL_PATH="$MODEL_PATH"
export MAHJONG_YOLO_DEVICE="$DEVICE"
export MAHJONG_YOLO_CONF="$CONF"
export MAHJONG_YOLO_IOU="$IOU"
export MAHJONG_YOLO_IMGSZ="$IMGSZ"

echo "Starting HTTPS web server with:"
echo "  MAHJONG_MODEL_PATH=$MAHJONG_MODEL_PATH"
echo "  MAHJONG_YOLO_DEVICE=$MAHJONG_YOLO_DEVICE"
echo "  MAHJONG_YOLO_CONF=$MAHJONG_YOLO_CONF"
echo "  MAHJONG_YOLO_IOU=$MAHJONG_YOLO_IOU"
echo "  MAHJONG_YOLO_IMGSZ=$MAHJONG_YOLO_IMGSZ"
echo "  CERT=$CERT_FILE"
echo "  KEY=$KEY_FILE"
echo "  URL=https://$HOST:$PORT"

cd "$ROOT_DIR"
exec uvicorn web.app:app \
  --host "$HOST" \
  --port "$PORT" \
  --ssl-certfile "$CERT_FILE" \
  --ssl-keyfile "$KEY_FILE"
