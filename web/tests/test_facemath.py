import numpy as np
import pytest

from facefinder_web.facemath import (
    Box, best_similarity, cosine_similarity, expand_and_clamp, photo_summary, scaled_size, standardize,
)


def test_cosine():
    assert cosine_similarity(np.array([1, 2, 3.0]), np.array([1, 2, 3.0])) == pytest.approx(1, abs=1e-5)
    assert cosine_similarity(np.array([1, 0.0]), np.array([0, 1.0])) == pytest.approx(0, abs=1e-5)
    assert cosine_similarity(np.array([1, 0.0]), np.array([-1, 0.0])) == pytest.approx(-1, abs=1e-5)
    assert cosine_similarity(np.array([0, 0.0]), np.array([1, 1.0])) == 0


def test_standardize():
    out = standardize(np.array([0, 255, 0, 255], np.float32))
    assert out.dtype == np.float32 and np.allclose(out, [-1, 1, -1, 1], atol=1e-5)
    assert np.allclose(standardize(np.array([5, 5, 5, 5], np.float32)), 0, atol=1e-5)


def test_expand_and_clamp():
    assert expand_and_clamp(Box(10, 10, 110, 110), 0.1, 200, 200) == Box(0, 0, 120, 120)
    assert expand_and_clamp(Box(150, 150, 250, 250), 0.1, 200, 200) == Box(140, 140, 200, 200)


def test_box_size():
    b = Box(10, 20, 40, 60)
    assert (b.width, b.height, b.area) == (30, 40, 1200)


def test_scaled_size():
    assert scaled_size(4000, 3000, 1280) == (1280, 960)
    assert scaled_size(3000, 4000, 1280) == (960, 1280)
    assert scaled_size(800, 600, 1280) == (800, 600)


def test_best_similarity():
    live = np.array([1, 0.0])
    refs = [np.array([0, 1.0]), np.array([1, 1.0]), np.array([1, 0.0])]
    assert best_similarity(live, refs) == pytest.approx(1, abs=1e-6)
    a, b = np.array([1, 2, 3.0]), np.array([3, 2, 1.0])
    assert best_similarity(a, [b]) == cosine_similarity(a, b)


def test_photo_summary():
    assert photo_summary(1, [1]) is None
    assert photo_summary(1, [3]) == "Found 3 faces, using the largest one."
    assert photo_summary(3, [1, 1]) == "Using 2 of 3 photos; 1 had no face or couldn't be opened."
    assert photo_summary(3, [2, 1, 4]) == "2 photos had several faces; using the largest face in each."
    assert photo_summary(3, [2, 1, 1]) == "1 photo had several faces; using the largest one."
    assert photo_summary(2, [1, 1]) is None
