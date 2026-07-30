# PharmaGuard AI models

Drop trained model weights here. The backend reads paths from
`YOLO_WEIGHTS` and `CLASSIFIER_WEIGHTS` (see `backend/.env.example`).

Expected files (names are conventions, adjust env vars if you use different ones):

- `yolov8_medicines.pt`   — YOLOv8 detector for medicine packages
- `mobilenet_classifier.pth` — MobileNetV2 classifier for brand / variant
- `paddleocr/`             — PaddleOCR model directory (optional; downloads on first run if omitted)

The `/api/status` endpoint reports each weight file as present / missing.
If a weight file is missing, the corresponding pipeline stage returns a
structured `weights_missing` error rather than a fabricated result.
