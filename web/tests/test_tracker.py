from facefinder_web.tracker import PhoneTracker


def test_three_of_five_fires_once():
    t = PhoneTracker()
    assert [t.update("a", h, i * 100) for i, h in enumerate([1, 0, 1, 1])] == [0, 0, 0, 1]


def test_two_hits_never_fire():
    t = PhoneTracker()
    assert not any(t.update("a", h, i) for i, h in enumerate([1, 1, 0, 0, 0, 0]))


def test_miss_frame_never_fires():
    t = PhoneTracker()
    for i in range(3):
        t.update("a", True, i)
    assert t.update("b", False, 10) is False


def test_window_forgets_old_hits():
    t = PhoneTracker()
    results = [t.update("a", h, i * 10_000) for i, h in enumerate([1, 1, 0, 0, 0, 0, 1])]
    assert not any(results)  # the two early hits left the 5-frame window


def test_cooldown_per_phone():
    t = PhoneTracker()
    for i in range(2):
        t.update("a", True, 0)
    assert t.update("a", True, 0) is True
    assert t.update("a", True, 4999) is False
    assert t.update("a", True, 5000) is True
    for i in range(2):
        t.update("b", True, 100)
    assert t.update("b", True, 100) is True  # a's cooldown does not touch b


def test_reset_clears():
    t = PhoneTracker()
    t.update("a", True, 0); t.update("a", True, 1)
    t.reset()
    assert t.update("a", True, 2) is False
