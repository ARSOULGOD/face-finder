import struct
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


def closeup(face, fill, size):
    """face_a re-framed so the face fills `fill` of the width, like a close-up selfie, resized to `size`."""
    h, w = face.shape[:2]
    det = cv2.FaceDetectorYN.create(str(YUNET), "", (w, h))
    x, y, bw, bh = det.detect(face)[1][0][:4]
    cw = bw / fill
    ch = cw * size[1] / size[0]
    x0, y0 = max(0, int(x + bw / 2 - cw / 2)), max(0, int(y + bh / 2 - ch / 2))
    return cv2.resize(face[y0:int(y0 + ch), x0:int(x0 + cw)], size)


def test_closeup_photo_still_has_a_face(m, face_a):
    # A face filling 65% of a 900x1600 photo scored below YuNet's 0.9 at 720x1280 and was missed.
    emb, crop, count = m.reference(closeup(face_a, 0.65, (900, 1600)))
    assert count == 1 and emb.shape == (512,)


def test_closeup_phone_frame_matches(m, face_a):
    ref = m.reference(face_a)[0]
    frame = closeup(face_a, 0.65, (640, 1138))  # portrait phone frame, 640 px wide
    hits = m.search(frame, [ref])
    assert len(hits) == 1 and hits[0].similarity >= 0.9
    b = hits[0].box  # box is in the frame's own pixels, around the face
    assert 0.5 * 640 <= b.right - b.left <= 0.8 * 640 and b.bottom <= 1138


def test_face_filling_the_whole_photo_is_found(m, face_a):
    emb, _, count = m.reference(closeup(face_a, 1.0, (900, 1080)))
    assert count == 1 and emb.shape == (512,)


def test_small_face_in_a_big_photo_is_found(m, face_a):
    big = np.full((3000, 4000, 3), 128, np.uint8)
    small = cv2.resize(face_a, None, fx=0.25, fy=0.25)
    big[1200:1200 + small.shape[0], 1800:1800 + small.shape[1]] = small
    assert m.reference(big) is not None


@pytest.mark.parametrize("turn", [cv2.ROTATE_90_CLOCKWISE, cv2.ROTATE_180, cv2.ROTATE_90_COUNTERCLOCKWISE])
def test_turned_photo_matches_the_upright_face(m, face_a, turn):
    upright = m.reference(face_a)[0]
    emb, crop, count = m.reference(cv2.rotate(face_a, turn))
    assert count == 1 and float(np.dot(emb, upright) / np.linalg.norm(emb) / np.linalg.norm(upright)) >= 0.9


def test_phone_photo_rotation_flag_is_applied(face_a):
    # Phones often store the pixels sideways with an EXIF Orientation tag; decoding must turn them upright.
    jpg = encode_jpeg(cv2.rotate(face_a, cv2.ROTATE_90_COUNTERCLOCKWISE))
    tiff = b"II*\x00" + struct.pack("<I", 8) + struct.pack("<HHHIHI", 1, 0x0112, 3, 1, 6, 0) + struct.pack("<I", 0)
    app1 = b"Exif\x00\x00" + tiff
    img = decode_jpeg(jpg[:2] + b"\xff\xe1" + struct.pack(">H", len(app1) + 2) + app1 + jpg[2:])
    assert img.shape[:2] == face_a.shape[:2]


def test_annotate_is_jpeg(m, face_a):
    ref = m.reference(face_a)[0]
    hit = m.search(face_a, [ref])[0]
    assert annotate(face_a, hit, "A").startswith(b"\xff\xd8")
