"""Server-side face matcher: OpenCV YuNet finds faces, a TFLite face model (FaceNet-512 by default, see
web/model.env) turns each face into numbers."""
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
# YuNet loses confidence on faces filling over half a large image (a close-up scored 0.89 < 0.9 at 720x1280),
# so faces are found on a copy this size and cut from the full image.
DETECT_MAX_SIDE = 640
PHOTO_MAX_SIDE = 4096  # uploads keep this much detail, so a small face in a big or group photo is still found
REFERENCE_TRIES = ((DETECT_MAX_SIDE, 0.0), (REFERENCE_MAX_SIDE, 0.0), (PHOTO_MAX_SIDE, 0.0), (DETECT_MAX_SIDE, 0.25))
TURNED_TRIES = ((DETECT_MAX_SIDE, 0.0), (REFERENCE_MAX_SIDE, 0.0))  # full size only for upright photos (speed)
REFERENCE_TURNS = (None, cv2.ROTATE_90_CLOCKWISE, cv2.ROTATE_180, cv2.ROTATE_90_COUNTERCLOCKWISE)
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


def prepare(face_rgb: np.ndarray, normalize: str) -> np.ndarray:
    """Face pixels as the model expects them: 'per-image' (FaceNet) or '127.5' ((x - 127.5) / 128)."""
    if normalize == "127.5":
        return (face_rgb.astype(np.float32) - 127.5) / 128
    return standardize(face_rgb.reshape(-1)).reshape(face_rgb.shape)


class FaceMatcher:
    def __init__(self, face_model: Path, detector: Path, normalize: str = "per-image", detector_score: float = 0.9):
        self._lock = threading.Lock()
        try:
            self._interp = Interpreter(model_path=str(face_model), num_threads=4)
            self._interp.allocate_tensors()
        except Exception as e:
            raise ValueError(f"{face_model} is not a face model this server can use: {e}") from e
        self._in = self._interp.get_input_details()[0]
        self._out = self._interp.get_output_details()[0]
        shape_in, shape_out = list(self._in["shape"]), list(self._out["shape"])
        if (len(shape_in) != 4 or shape_in[0] != 1 or shape_in[3] != 3 or len(shape_out) != 2 or shape_out[0] != 1
                or self._in["dtype"] != np.float32):
            raise ValueError(f"{face_model} is not a face model this server can use: it takes {shape_in} "
                             f"{self._in['dtype'].__name__} and gives {shape_out}; expected float32 [1, height, "
                             f"width, 3] and [1, N]")
        self.input_size = (int(shape_in[2]), int(shape_in[1]))  # (width, height), read from the model file
        self.embedding_size = int(shape_out[1])
        self._normalize = normalize
        self._detector = cv2.FaceDetectorYN.create(str(detector), "", (320, 320), score_threshold=detector_score)

    def embed(self, face_rgb: np.ndarray) -> np.ndarray:
        w, h = self.input_size
        x = prepare(face_rgb, self._normalize).reshape(1, h, w, 3)
        with self._lock:
            self._interp.set_tensor(self._in["index"], x)
            self._interp.invoke()
            return self._interp.get_tensor(self._out["index"])[0].astype(np.float32)

    def _faces(self, image_bgr: np.ndarray, max_side: int = DETECT_MAX_SIDE, pad: float = 0.0) -> list[Box]:
        """Face boxes in image_bgr's own pixels, largest first. `pad` adds a grey border (as a fraction of
        the long side) so a face filling the whole picture looks like an ordinary one to the detector."""
        p = round(pad * max(image_bgr.shape[:2]))
        img = cv2.copyMakeBorder(image_bgr, p, p, p, p, cv2.BORDER_CONSTANT, value=(128, 128, 128)) if p else image_bgr
        h, w = img.shape[:2]
        dw, dh = scaled_size(w, h, max_side)
        small = img if (dw, dh) == (w, h) else cv2.resize(img, (dw, dh), interpolation=cv2.INTER_AREA)
        sx, sy = w / dw, h / dh
        with self._lock:
            self._detector.setInputSize((dw, dh))
            _, found = self._detector.detect(small)
        boxes = [Box(float(x * sx - p), float(y * sy - p), float((x + bw) * sx - p), float((y + bh) * sy - p))
                 for x, y, bw, bh in (f[:4] for f in found)] if found is not None else []
        return sorted(boxes, key=lambda b: b.area, reverse=True)

    def _embed_box(self, image_bgr: np.ndarray, box: Box) -> tuple[np.ndarray, np.ndarray] | None:
        h, w = image_bgr.shape[:2]
        c = expand_and_clamp(box, CROP_MARGIN, w, h)
        l, t, r, b = int(c.left), int(c.top), int(c.right), int(c.bottom)
        if r - l < 1 or b - t < 1:
            return None
        crop = image_bgr[t:b, l:r]
        rgb = cv2.resize(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB), self.input_size, interpolation=cv2.INTER_LINEAR)
        return self.embed(rgb), crop

    def reference(self, image_bgr: np.ndarray) -> tuple[np.ndarray, np.ndarray, int] | None:
        h, w = image_bgr.shape[:2]
        nw, nh = scaled_size(w, h, PHOTO_MAX_SIDE)
        if (nw, nh) != (w, h):
            image_bgr = cv2.resize(image_bgr, (nw, nh), interpolation=cv2.INTER_AREA)
        # A clear photo should always work, so keep trying: the usual size, full size for small faces,
        # a border for faces that fill the picture, then the photo turned for ones taken sideways.
        for turn in REFERENCE_TURNS:
            img = image_bgr if turn is None else cv2.rotate(image_bgr, turn)
            for side, pad in REFERENCE_TRIES if turn is None else TURNED_TRIES:
                faces = self._faces(img, side, pad)
                got = self._embed_box(img, faces[0]) if faces else None
                if got is not None:
                    return got[0], got[1], len(faces)
        return None

    def search(self, image_bgr: np.ndarray, refs: list[np.ndarray]) -> list[FaceHit]:
        hits = []
        for box in self._faces(image_bgr)[:MAX_FACES]:
            got = self._embed_box(image_bgr, box)
            if got is not None:
                hits.append(FaceHit(box, best_similarity(got[0], refs)))
        return hits
