from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from .recognizer import SignRecognizer, Prediction as ModelPrediction
from .dev_store import (
    add_upload,
    create_version,
    ensure_base_version,
    ensure_tables,
    list_versions,
    load_uploads,
    add_landmarks,
    set_active_version,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SIGN_MAP_PATH = PROJECT_ROOT / "vendor" / "sign-language" / "src" / "sign_to_prediction_index_map.json"
TUTORIALS_PATH = Path(__file__).resolve().parent / "data" / "tutorials.json"
FRONTEND_DIR = PROJECT_ROOT / "frontend"

class Tutorial(BaseModel):
    title: str
    url: str
    summary: str
    source: str
    coaching: Optional[list[str]] = None

class SignItem(BaseModel):
    name: str
    tutorial: Optional[Tutorial] = None

class LandmarkSetModel(BaseModel):
    face: list[list[float]]
    left_hand: list[list[float]]
    right_hand: list[list[float]]

class Prediction(BaseModel):
    sign: Optional[str]
    confidence: float
    matched: bool
    seq_count: int = 0
    seq_len: int = 0
    landmarks: Optional[LandmarkSetModel] = None

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def load_signs() -> List[SignItem]:
    with SIGN_MAP_PATH.open() as f:
        raw_map: Dict[str, int] = json.load(f)
    labels = sorted(raw_map.keys())

    phrases = [
        "I love you",
        "Mom",
        "I'm hungry",
        "Help me",
        "Thank you",
        "Please",
        "Where is the bathroom",
        "I'm tired",
    ]
    labels.extend(phrases)

    tutorials: Dict[str, Any] = {}
    if TUTORIALS_PATH.exists():
        with TUTORIALS_PATH.open() as f:
            tutorials = json.load(f)

    items: List[SignItem] = []
    for name in labels:
        tdata = tutorials.get(name.lower())
        if tdata:
            tutorial = Tutorial(**tdata)
        else:
            slug = (
                name.lower()
                .replace("'", "")
                .replace("/", " ")
                .replace("_", " ")
            )
            slug = "-".join(slug.split())
            tutorial = Tutorial(
                title=f"ASL Sign for {name}",
                url=f"https://www.signasl.org/sign/{slug}",
                summary="Auto-linked dictionary page for this sign.",
                source="SignASL",
            )
        items.append(SignItem(name=name, tutorial=tutorial))

    return items


SIGNS: List[SignItem] = load_signs()
SIGN_NAMES = [s.name for s in SIGNS]

recognizer: Optional[SignRecognizer] = None


@app.on_event("startup")
def startup() -> None:
    global recognizer
    recognizer = SignRecognizer()
    # Try to load active model from DB
    try:
        ensure_tables()
        registry = ensure_base_version(
            str(PROJECT_ROOT / "vendor" / "sign-language" / "models" / "islr-fp16-192-8-seed_all42-foldall-last.h5")
        )
        active_id = registry.get("active")
        if active_id:
            for item in registry.get("versions", []):
                if item.get("id") == active_id:
                    recognizer.load_weights(item.get("path"))
                    break
    except Exception:
        pass


@app.get("/api/signs", response_model=List[SignItem])
def get_signs() -> List[SignItem]:
    return SIGNS


@app.get("/api/prediction", response_model=Prediction)
def get_prediction() -> Prediction:
    # Deprecated for direct polling; kept for compatibility
    return Prediction(sign=None, confidence=0.0, matched=False, seq_count=0, seq_len=0, landmarks=None)


class PredictRequest(BaseModel):
    image: str
    target: Optional[str] = None


@app.post("/api/predict", response_model=Prediction)
def predict(req: PredictRequest) -> Prediction:
    if recognizer is None:
        return Prediction(sign=None, confidence=0.0, matched=False, seq_count=0, seq_len=0, landmarks=None)

    pred: ModelPrediction = recognizer.predict(req.image, req.target)
    landmarks = None
    if pred.landmarks is not None:
        landmarks = LandmarkSetModel(
            face=pred.landmarks.face,
            left_hand=pred.landmarks.left_hand,
            right_hand=pred.landmarks.right_hand,
        )
    return Prediction(
        sign=pred.sign,
        confidence=pred.confidence,
        matched=pred.matched,
        seq_count=pred.seq_count,
        seq_len=pred.seq_len,
        landmarks=landmarks,
    )


@app.get("/api/models")
def get_models() -> dict:
    return list_versions()


class ModelSelectRequest(BaseModel):
    id: str


@app.post("/api/models/select")
def select_model(req: ModelSelectRequest) -> dict:
    data = set_active_version(req.id)
    if recognizer is not None:
        for item in data.get("versions", []):
            if item.get("id") == req.id:
                recognizer.load_weights(item.get("path"))
                break
    return data


@app.get("/api/dev/uploads")
def dev_uploads() -> list:
    return load_uploads()


@app.post("/api/dev/upload")
def dev_upload(file: UploadFile = File(...), label: str = Form("")) -> dict:
    uploads_dir = (Path(__file__).resolve().parent / "data" / "uploads")
    uploads_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{int(time.time())}_{file.filename}"
    path = uploads_dir / filename
    with path.open("wb") as f:
        f.write(file.file.read())
    entry = add_upload(str(path), label)
    return entry


class VideoPredictRequest(BaseModel):
    upload_id: int


@app.post("/api/dev/predict_video")
def dev_predict_video(req: VideoPredictRequest) -> dict:
    # Find upload by id
    uploads = load_uploads()
    entry = next((u for u in uploads if u["id"] == req.upload_id), None)
    if not entry:
        return {"error": "upload not found"}

    path = entry["file_path"]
    if recognizer is None:
        return {"error": "model not ready"}

    # Use a fresh recognizer to avoid interfering with live predictions
    local_recognizer = SignRecognizer()
    # Try to load active model
    try:
        registry = list_versions()
        active_id = registry.get("active")
        if active_id:
            for item in registry.get("versions", []):
                if item.get("id") == active_id:
                    local_recognizer.load_weights(item.get("path"))
                    break
    except Exception:
        pass

    try:
        import cv2

        cap = cv2.VideoCapture(path)
        if not cap.isOpened():
            return {"error": "unable to open video"}

        local_recognizer.reset()
        count = 0
        max_frames = 120
        step = 2
        last_pred = None
        last_conf = 0.0

        while count < max_frames:
            ok, frame = cap.read()
            if not ok:
                break
            if count % step == 0:
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                pred = local_recognizer.predict_frame(rgb)
                if pred.sign:
                    last_pred = pred.sign
                    last_conf = pred.confidence
            count += 1

        cap.release()
        return {"prediction": last_pred, "confidence": last_conf}
    except Exception as exc:
        return {"error": str(exc)}


class ExtractRequest(BaseModel):
    upload_id: int


@app.post("/api/dev/extract_landmarks")
def dev_extract_landmarks(req: ExtractRequest) -> dict:
    uploads = load_uploads()
    entry = next((u for u in uploads if u["id"] == req.upload_id), None)
    if not entry:
        return {"error": "upload not found"}

    path = entry["file_path"]
    try:
        import cv2
        import numpy as np
        import mediapipe as mp
        from src.landmarks_extraction import extract_coordinates  # type: ignore

        cap = cv2.VideoCapture(path)
        if not cap.isOpened():
            return {"error": "unable to open video"}

        coords_list = []
        count = 0
        max_frames = 120
        step = 2
        holistic = mp.solutions.holistic.Holistic(
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )

        while count < max_frames:
            ok, frame = cap.read()
            if not ok:
                break
            if count % step == 0:
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                results = holistic.process(rgb)
                coords = extract_coordinates(results)
                coords_list.append(coords)
            count += 1

        cap.release()
        holistic.close()

        lm_dir = Path(__file__).resolve().parent / "data" / "landmarks"
        lm_dir.mkdir(parents=True, exist_ok=True)
        npz_path = lm_dir / f"landmarks_{req.upload_id}.npz"
        np.savez_compressed(npz_path, coords=np.array(coords_list, dtype=np.float32))
        add_landmarks(req.upload_id, str(npz_path))
        return {"status": "ok", "frames": len(coords_list), "path": str(npz_path)}
    except Exception as exc:
        return {"error": str(exc)}


class TrainRequest(BaseModel):
    label: str = "Custom fine-tune"
    notes: Optional[str] = None
    epochs: int = 1
    batch_size: int = 4


@app.post("/api/dev/train")
def dev_train(req: TrainRequest) -> dict:
    import numpy as np
    import tensorflow as tf
    from src.config import MAX_LEN  # type: ignore
    from src.backbone import get_model  # type: ignore

    uploads = load_uploads()
    labeled = [u for u in uploads if u.get("label") and u.get("landmarks_path")]
    if not labeled:
        return {"error": "No labeled videos with extracted landmarks."}

    # Load label map
    with SIGN_MAP_PATH.open() as f:
        sign_map = json.load(f)
    label_to_idx = {k.lower(): v for k, v in sign_map.items()}

    X = []
    y = []
    skipped = 0

    for item in labeled:
        label = (item.get("label") or "").lower()
        if label not in label_to_idx:
            skipped += 1
            continue
        npz_path = item.get("landmarks_path")
        if not npz_path or not Path(npz_path).exists():
            skipped += 1
            continue
        data = np.load(npz_path, allow_pickle=True)
        coords = data["coords"]  # shape: (T, 543, 3)
        t = coords.shape[0]
        padded = np.full((MAX_LEN, coords.shape[1], coords.shape[2]), np.nan, dtype=np.float32)
        length = min(MAX_LEN, t)
        padded[:length] = coords[:length]
        X.append(padded)
        y.append(label_to_idx[label])

    if not X:
        return {"error": "No usable training samples after filtering labels."}

    X = np.stack(X, axis=0)
    y = np.array(y, dtype=np.int32)

    model = get_model()
    model.compile(
        optimizer=tf.keras.optimizers.Adam(1e-4),
        loss=tf.keras.losses.SparseCategoricalCrossentropy(),
        metrics=["accuracy"],
    )

    history = model.fit(
        X,
        y,
        epochs=req.epochs,
        batch_size=req.batch_size,
        validation_split=0.1 if len(X) > 5 else 0.0,
        verbose=0,
    )

    model_dir = Path(__file__).resolve().parent / "data" / "models"
    model_dir.mkdir(parents=True, exist_ok=True)
    weights_path = model_dir / f"{int(time.time())}_finetuned.h5"
    model.save_weights(weights_path)

    entry = create_version(req.label, str(weights_path), notes=req.notes)
    return {
        "status": "trained",
        "version": entry,
        "labeled_count": len(y),
        "skipped": skipped,
        "loss": float(history.history["loss"][-1]) if history.history.get("loss") else None,
    }


class FeedbackRequest(BaseModel):
    target: Optional[str]
    prediction: Optional[str]
    confidence: Optional[float]
    seq_count: Optional[int]
    seq_len: Optional[int]
    summary: Optional[dict]
    model: Optional[str] = None
    base_url: Optional[str] = None


@app.post("/api/feedback")
def feedback(req: FeedbackRequest) -> dict:
    import os
    import requests

    base_url = req.base_url or os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
    model = req.model or os.environ.get("OLLAMA_MODEL", "qwen2.5:3b")

    if not req.prediction:
        return {"text": "Show your hands clearly and hold the sign steady."}

    system = (
        "You are a concise ASL coach. The user wants feedback on the sign they are "
        "actually making right now. Use layman's language and avoid technical labels "
        "like 'handshape 5' or coded names. Give 1-2 short tips that are specific to "
        "finger positions, palm orientation, motion, and placement. If the predicted "
        "sign differs from the target, say that briefly and explain one concrete difference."
    )
    user = {
        "target": req.target,
        "prediction": req.prediction,
        "confidence": req.confidence,
        "sequence": f"{req.seq_count}/{req.seq_len}",
        "summary": req.summary,
    }

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": str(user)},
        ],
        "stream": False,
    }

    try:
        resp = requests.post(f"{base_url}/api/chat", json=payload, timeout=4)
        resp.raise_for_status()
        data = resp.json()
        text = data.get("message", {}).get("content", "").strip()
        return {"text": text or "Hold steady and keep your handshape clear."}
    except Exception:
        return {"text": "Live feedback unavailable. Make sure Ollama is running locally."}


if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="static")
