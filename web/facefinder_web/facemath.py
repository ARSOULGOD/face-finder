"""Face math ported from the Android app's FaceMath.kt and MultiPhoto.kt."""
from typing import NamedTuple

import numpy as np


class Box(NamedTuple):
    left: float
    top: float
    right: float
    bottom: float

    @property
    def width(self) -> float:
        return self.right - self.left

    @property
    def height(self) -> float:
        return self.bottom - self.top

    @property
    def area(self) -> float:
        return self.width * self.height


def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    """1 = same direction, 0 = unrelated, -1 = opposite. 0 if either vector is all zeros."""
    if a.shape != b.shape:
        raise ValueError(f"Vectors differ in size: {a.shape} vs {b.shape}")
    a, b = a.astype(np.float64), b.astype(np.float64)
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    return 0.0 if na == 0 or nb == 0 else float(a @ b / (na * nb))


def standardize(pixels: np.ndarray) -> np.ndarray:
    """FaceNet input normalisation: (x - mean) / max(std, 1/sqrt(n)), std = population std."""
    p = pixels.astype(np.float64)
    std = max(p.std(), 1.0 / np.sqrt(p.size))
    return ((p - p.mean()) / std).astype(np.float32)


def expand_and_clamp(box: Box, margin: float, max_w: int, max_h: int) -> Box:
    dx, dy = box.width * margin, box.height * margin
    return Box(
        min(max(box.left - dx, 0), max_w), min(max(box.top - dy, 0), max_h),
        min(max(box.right + dx, 0), max_w), min(max(box.bottom + dy, 0), max_h),
    )


def scaled_size(w: int, h: int, max_side: int) -> tuple[int, int]:
    """Fits the long edge within max_side, keeping the aspect ratio; never upscales."""
    longest = max(w, h)
    if longest <= max_side:
        return w, h
    s = max_side / longest
    return round(w * s), round(h * s)


def best_similarity(embedding: np.ndarray, refs: list[np.ndarray]) -> float:
    return max(cosine_similarity(embedding, r) for r in refs)


def photo_summary(picked: int, face_counts: list[int]) -> str | None:
    """Note shown under the chosen faces; face_counts has one entry per usable photo."""
    if picked == 1:
        n = face_counts[0]
        return f"Found {n} faces, using the largest one." if n > 1 else None
    lines = []
    skipped = picked - len(face_counts)
    if skipped > 0:
        lines.append(f"Using {len(face_counts)} of {picked} photos; {skipped} had no face or couldn't be opened.")
    group = sum(1 for n in face_counts if n > 1)
    if group == 1:
        lines.append("1 photo had several faces; using the largest one.")
    elif group > 1:
        lines.append(f"{group} photos had several faces; using the largest face in each.")
    return "\n".join(lines) or None
