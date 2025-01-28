from risk.tracking import Tracker


def simulate(speeds):
    tracker = Tracker(0.1)
    x, events = 0.0, []
    for i, v in enumerate(speeds):
        x += v / 0.1 / 8
        _, alerts = tracker.update(i / 8, [([x, 100, 35, 20], 0.9)])
        events.extend(alerts)
    return events


def test_sustained_braking_emits_one_alert():
    events = simulate([13] * 16 + [13 - i * 0.75 for i in range(17)] + [1] * 16)
    assert len(events) == 1 and events[0]["acceleration"] < -3


def test_constant_speed_is_quiet():
    assert simulate([9] * 64) == []
