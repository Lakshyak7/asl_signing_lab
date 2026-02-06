from __future__ import annotations

import base64
import io
import threading
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
from PIL import Image
import mediapipe as mp

# Reuse the vendor model code
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
VENDOR_ROOT = PROJECT_ROOT / "vendor" / "sign-language"
if str(VENDOR_ROOT) not in sys.path:
    sys.path.insert(0, str(VENDOR_ROOT))

from src.backbone import TFLiteModel, get_model  # type: ignore
from src.landmarks_extraction import extract_coordinates  # type: ignore
from src.config import SEQ_LEN, THRESH_HOLD  # type: ignore

MATCH_THRESHOLD = 0.8
PRED_INTERVAL = 3


@dataclass
class LandmarkSet:
    face: List[List[float]]
    left_hand: List[List[float]]
    right_hand: List[List[float]]

@dataclass
class Prediction:
    sign: Optional[str]
    confidence: float
    matched: bool
    seq_count: int
    seq_len: int
    landmarks: Optional[LandmarkSet]


class SignRecognizer:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._sequence = deque(maxlen=SEQ_LEN)
        self._last_pred: Optional[str] = None
        self._last_conf = 0.0
        self._frame_counter = 0

        self._mp_holistic = mp.solutions.holistic
        self._holistic = self._mp_holistic.Holistic(
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )

        self._models = [get_model()]
        self.load_weights(
            str(VENDOR_ROOT / "models" / "islr-fp16-192-8-seed_all42-foldall-last.h5")
        )

        self._tflite_keras_model = TFLiteModel(islr_models=self._models)

        # Load label map
        import json

        with (VENDOR_ROOT / "src" / "sign_to_prediction_index_map.json").open() as f:
            s2p_map = {k.lower(): v for k, v in json.load(f).items()}
        self._p2s_map = {v: k for k, v in s2p_map.items()}

    def _decode_image(self, data_url: str) -> np.ndarray:
        header, encoded = data_url.split(",", 1)
        image_data = base64.b64decode(encoded)
        image = Image.open(io.BytesIO(image_data)).convert("RGB")
        return np.array(image)

    def load_weights(self, path: str) -> None:
        for model in self._models:
            model.load_weights(path)

    def _extract_landmarks(self, results: object) -> LandmarkSet:
        face = []
        left_hand = []
        right_hand = []

        if getattr(results, "face_landmarks", None):
            face = [[lm.x, lm.y] for lm in results.face_landmarks.landmark]
        if getattr(results, "left_hand_landmarks", None):
            left_hand = [[lm.x, lm.y] for lm in results.left_hand_landmarks.landmark]
        if getattr(results, "right_hand_landmarks", None):
            right_hand = [[lm.x, lm.y] for lm in results.right_hand_landmarks.landmark]

        return LandmarkSet(face=face, left_hand=left_hand, right_hand=right_hand)

    def _predict_from_frame(self, frame: np.ndarray) -> Prediction:
        # Mediapipe expects RGB frame
        results = self._holistic.process(frame)
        landmark_set = self._extract_landmarks(results)
        try:
            coords = extract_coordinates(results)
        except Exception:
            coords = np.zeros((468 + 21 + 33 + 21, 3))

        self._sequence.append(coords)
        self._frame_counter += 1

        if len(self._sequence) >= SEQ_LEN and (self._frame_counter % PRED_INTERVAL == 0):
            prediction = self._tflite_keras_model(
                np.array(self._sequence, dtype=np.float32)
            )["outputs"]
            conf = float(np.max(prediction.numpy(), axis=-1))
            idx = int(np.argmax(prediction.numpy(), axis=-1))
            self._last_conf = conf
            self._last_pred = self._p2s_map.get(idx)

        return Prediction(
            sign=self._last_pred,
            confidence=self._last_conf,
            matched=False,
            seq_count=len(self._sequence),
            seq_len=SEQ_LEN,
            landmarks=landmark_set,
        )

    def reset(self) -> None:
        self._sequence.clear()
        self._last_pred = None
        self._last_conf = 0.0
        self._frame_counter = 0

    def predict_frame(self, frame_rgb: np.ndarray, target: Optional[str] = None) -> Prediction:
        with self._lock:
            pred = self._predict_from_frame(frame_rgb)
            matched = bool(
                pred.sign
                and target
                and pred.sign.lower() == target.lower()
                and pred.confidence >= MATCH_THRESHOLD
            )
            return Prediction(
                sign=pred.sign,
                confidence=pred.confidence,
                matched=matched,
                seq_count=pred.seq_count,
                seq_len=pred.seq_len,
                landmarks=pred.landmarks,
            )

    def predict(self, data_url: str, target: Optional[str]) -> Prediction:
        with self._lock:
            frame = self._decode_image(data_url)
            pred = self._predict_from_frame(frame)
            matched = bool(
                pred.sign
                and target
                and pred.sign.lower() == target.lower()
                and pred.confidence >= MATCH_THRESHOLD
            )
            return Prediction(
                sign=pred.sign,
                confidence=pred.confidence,
                matched=matched,
                seq_count=pred.seq_count,
                seq_len=pred.seq_len,
                landmarks=pred.landmarks,
            )
