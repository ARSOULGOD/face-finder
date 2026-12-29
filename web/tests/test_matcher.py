from pathlib import Path

import cv2
import numpy as np
import pytest

from facefinder_web.matcher import FaceMatcher, annotate, decode_jpeg, encode_jpeg

ROOT = Path(__file__).resolve().parents[2]
FACENET = ROOT / "app/src/main/assets/facenet_512.tflite"
YUNET = ROOT / "web/models/face_detection_yunet_2023mar.onnx"
DATA = Path(__file__).parent / "data"

pytestmark = pytest.mark.skipif(not FACENET.exists(), reason="facenet_512.tflite missing")


@pytest.fixture(scope="module")
def m():
    return FaceMatcher(FACENET, YUNET)


@pytest.fixture(scope="module")
def face_a():
    return cv2.imread(str(DATA / "face_a.jpg"))


@pytest.fixture(scope="module")
def face_b():
    return cv2.imread(str(DATA / "face_b.jpg"))


def test_embed_shape(m):
    e = m.embed(np.random.randint(0, 255, (160, 160, 3), np.uint8))
    assert e.shape == (512,) and e.dtype == np.float32 and np.isfinite(e).all()


def test_blank_has_no_face(m, face_a):
    img = np.zeros((480, 640, 3), np.uint8)
    ref = m.reference(face_a)[0]
    assert m.reference(img) is None and m.search(img, [ref]) == []


def test_reference_counts_one_face(m, face_a):
    emb, crop, count = m.reference(face_a)
    assert count == 1 and emb.shape == (512,) and crop.ndim == 3


def test_same_person_scores_high(m, face_a):
    ref = m.reference(face_a)[0]
    small = cv2.resize(face_a, None, fx=0.7, fy=0.7)
    assert m.search(small, [ref])[0].similarity >= 0.9


def test_different_people_score_low(m, face_a, face_b):
    ref_b = m.reference(face_b)[0]
    assert m.search(face_a, [ref_b])[0].similarity < 0.5


def test_decode_garbage():
    assert decode_jpeg(b"not a jpeg") is None
    assert decode_jpeg(b"") is None


def test_encode_decode_roundtrip(face_a):
    assert decode_jpeg(encode_jpeg(face_a)).shape == face_a.shape


def test_annotate_is_jpeg(m, face_a):
    ref = m.reference(face_a)[0]
    hit = m.search(face_a, [ref])[0]
    assert annotate(face_a, hit, "A").startswith(b"\xff\xd8")
