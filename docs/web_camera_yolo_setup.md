# Web摄像头 + YOLO + Next Discard 本地落地说明

更新日期：2026-02-22

## 1. 场景目标
- 手机网页打开后申请摄像头权限。
- 每秒上传一帧到后端。
- 后端用 YOLO 识别手牌，转成 `1w..9w/1t..9t/1b..9b/z`。
- 识别到 13 张后调用规则引擎，返回 `next_discard`。

## 2. 局域网访问（同一Wi-Fi）
1. 启动服务：
```bash
uvicorn web.app:app --host 0.0.0.0 --port 8000
```
2. 查 Mac 当前局域网 IP（Wi‑Fi 通常是 `en0`）：
```bash
ipconfig getifaddr en0
```
3. 手机访问：
```text
http://<你的局域网IP>:8000
```
示例（本机当时IP）：`http://192.168.31.216:8000`

## 3. HTTPS与摄像头权限注意
- 部分手机浏览器对 `http` 的摄像头权限限制更严格。
- 若遇到“无法访问摄像头”，建议切 HTTPS（本地证书或反向隧道）。
- iOS Safari 通常要求更严格，建议优先用 HTTPS。

仓库已提供一键 HTTPS 启动脚本：
```bash
./scripts/start_web_https.sh
```
说明：
- 首次运行会在 `certs/` 下生成自签名证书。
- 默认端口 `8443`，访问示例：`https://192.168.31.216:8443`
- 手机首次访问可能提示证书不受信任，需要手动继续访问（开发环境正常现象）。

## 4. YOLO接入说明
后端读取以下环境变量：
- `MAHJONG_MODEL_PATH`：YOLO 权重文件路径（默认 `yolov8n.pt`，建议改成麻将专用模型）
- `MAHJONG_YOLO_CONF`：置信度阈值，默认 `0.35`
- `MAHJONG_YOLO_IOU`：NMS IoU 阈值，默认 `0.5`
- `MAHJONG_YOLO_IMGSZ`：推理尺寸，默认 `960`
- `MAHJONG_YOLO_DEVICE`：设备，默认 `mps`（Apple Silicon）

示例：
```bash
export MAHJONG_MODEL_PATH=/path/to/mahjong_yolo.pt
export MAHJONG_YOLO_DEVICE=mps
uvicorn web.app:app --host 0.0.0.0 --port 8000
```

## 5. 端到端调试建议
当模型未准备好时，可先用前端 `manual_hand` 字段验证业务链路：
- 在网页输入 `manual_hand`（例如 `123456789w111tz`）
- 后端会跳过识别结果，直接按该手牌返回策略

这可先验证：上传 -> 后端 -> 规则策略输出 的完整流程。

## 5.1 稳定性参数（已实现）
- 前端采样频率：`5 FPS`（每 `200ms` 采一帧）
- 前端展示节流：`2 FPS`（每 `500ms` 更新一次文案）
- 前端请求策略：单飞请求 + 丢弃排队旧帧（只保留最新意图）
- 后端帧间投票：默认窗口 `7` 帧，最少 `4` 帧一致才确认

后端投票可通过环境变量调整：
- `MAHJONG_VOTE_WINDOW`（默认 `7`）
- `MAHJONG_VOTE_MIN_COUNT`（默认 `4`）

## 6. API说明
- `GET /api/health`：查看 YOLO 是否启用、模型加载状态
- `POST /api/frame`：
  - 入参：`frame`(jpg), `client_id`, `sent_at_ms`, `manual_hand`(可选)
  - 出参：识别结果、`recognized_tile_count`、`strategy.next_discard`
