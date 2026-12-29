"""Server-side face matcher: OpenCV YuNet finds faces, FaceNet-512 (TFLite) fingerprints them."""
import threading
from pathlib import Path
from typing import NamedTuple

import cv2
import numpy as np
from ai_edge_litert.interpreter import Interpreter

from .facemath import Box, best_similarity, expand_and_clamp, scaled_size, standardize

MAX_FACES = 3
CROP_MARGIN = 0.1
REFERENCE_MAX_SIDE = 1280
GREEN = (113, 204, 46)  # BGR


class FaceHit(NamedTuple):
    box: Box
    similarity: float


def decode_jpeg(data: bytes) -> np.ndarray | None:
    if not data:  # imdecode raises on an empty buffer
        return None
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    return img if img is not None and img.size else None


def encode_jpeg(image_bgr: np.ndarray) -> bytes:
    ok, buf = cv2.imencode(".jpg", image_bgr, [cv2.IMWRITE_JPEG_QUALITY, 85])
    if not ok:
        raise ValueError("Couldn't encode image")
    return buf.tobytes()


def annotate(image_bgr: np.ndarray, hit: FaceHit, name: str) -> bytes:
    """Same look as the app's snapshot: green box, label on a half-black background."""
    img = image_bgr.copy()
    unit = img.shape[1] / 120
    thick = max(1, round(unit))
    b = hit.box
    cv2.rectangle(img, (round(b.left), round(b.top)), (round(b.right), round(b.bottom)), GREEN, thick)
    label = f"{name} {hit.similarity:.2f}"
    scale = unit * 5 / 30  # Hershey font height is about 30 px at scale 1
    (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, scale, thick)
    pad = round(unit)
    top = max(round(b.top - th - 2 * pad), 0)
    x, y1, y2 = round(b.left), top, top + th + 2 * pad
    roi = img[y1:y2, x:x + tw + 2 * pad]
    roi[:] = (roi * 0.5).astype(np.uint8)
    cv2.putText(img, label, (x + pad, y2 - pad), cv2.FONT_HERSHEY_SIMPLEX, scale, GREEN, thick, cv2.LINE_AA)
    return encode_jpeg(img)


class FaceMatcher:
    def __init__(self, facenet_path: Path, yunet_path: Path):
        self._lock = threading.Lock()
        self._interp = Interpreter(model_path=str(facenet_path), num_threads=4)
        self._interp.allocate_tensors()
        self._in = self._interp.get_input_details()[0]
        self._out = self._interp.get_output_details()[0]
        if list(self._in["shape"]) != [1, 160, 160, 3] or list(self._out["shape"]) != [1, 512]:
            raise ValueError("Wrong model file")
        self._detector = cv2.FaceDetectorYN.create(str(yunet_path), "", (320, 320))

    def embed(self, face_rgb: np.ndarray) -> np.ndarray:
        x = standardize(face_rgb.reshape(-1)).reshape(1, 160, 160, 3)
        with self._lock:
            self._interp.set_tensor(self._in["index"], x)
            self._interp.invoke()
            return self._interp.get_tensor(self._out["index"])[0].astype(np.float32)

    def _faces(self, image_bgr: np.ndarray) -> list[Box]:
        h, w = image_bgr.shape[:2]
        with self._lock:
            self._detector.setInputSize((w, h))
            _, found = self._detector.detect(image_bgr)
        boxes = [Box(x, y, x + bw, y + bh) for x, y, bw, bh in (f[:4] for f in found)] if found is not None else []
        return sorted(boxes, key=lambda b: b.area, reverse=True)

    def _embed_box(self, image_bgr: np.ndarray, box: Box) -> tuple[np.ndarray, np.ndarray] | None:
        h, w = image_bgr.shape[:2]
        c = expand_and_clamp(box, CROP_MARGIN, w, h)
        l, t, r, b = int(c.left), int(c.top), int(c.right), int(c.bottom)
        if r - l < 1 or b - t < 1:
            return None
        crop = image_bgr[t:b, l:r]
        rgb = cv2.resize(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB), (160, 160), interpolation=cv2.INTER_LINEAR)
        return self.embed(rgb), crop

    def reference(self, image_bgr: np.ndarray) -> tuple[np.ndarray, np.ndarray, int] | None:
        h, w = image_bgr.shape[:2]
        nw, nh = scaled_size(w, h, REFERENCE_MAX_SIDE)
        if (nw, nh) != (w, h):
            image_bgr = cv2.resize(image_bgr, (nw, nh), interpolation=cv2.INTER_AREA)
        faces = self._faces(image_bgr)
        if not faces:
            return None
        got = self._embed_box(image_bgr, faces[0])
        return None if got is None else (got[0], got[1], len(faces))

    def search(self, image_bgr: np.ndarray, refs: list[np.ndarray]) -> list[FaceHit]:
        hits = []
        for box in self._faces(image_bgr)[:MAX_FACES]:
            got = self._embed_box(image_bgr, box)
            if got is not None:
                hits.append(FaceHit(box, best_similarity(got[0], refs)))
        return hits
