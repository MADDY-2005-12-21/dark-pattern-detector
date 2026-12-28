
from app.schemas import EvidencePayload
from app.detectors.timer import analyse_timer
from app.detectors.fusion import run_detectors, fuse
from conftest import timer_track, offer_track, payload, T0


def run(**kw):
    p = EvidencePayload(**payload(**kw))
    return analyse_timer(p.timers[0], p.offers), p


def test_consistent_countdown_is_normal():
    f, _ = run(timers=[timer_track([300 - i for i in range(40)])])
    assert f.verdict == "normal"
    assert any("not expired" in l for l in f.limitations)


def test_insufficient_observations_inconclusive():
    f, _ = run(timers=[timer_track([300, 299])])
    assert f.verdict == "inconclusive"


def test_short_span_inconclusive():
    f, _ = run(timers=[timer_track([300, 299, 298, 297, 296], step_s=1)])
    assert f.verdict == "inconclusive"


def test_single_reset_is_suspicious_never_strong():
    vals = [100 - i for i in range(30)] + [300 - i for i in range(30)]
    f, _ = run(timers=[timer_track(vals)], offers=[offer_track(60, 1)])
    assert f.verdict == "suspicious"
    assert any(e["type"] == "reset" for e in f.timer_events)


def test_single_reset_without_offer_data_notes_limitation():
    vals = [100 - i for i in range(30)] + [300 - i for i in range(30)]
    f, _ = run(timers=[timer_track(vals)])
    assert f.verdict == "suspicious"
    assert any("offer" in l.lower() for l in f.limitations)


def test_repeated_resets_with_same_offer_is_strong():
    vals = []
    for _ in range(3):
        vals += [60 - i for i in range(20)]

    f, _ = run(
        timers=[timer_track(vals)],
        offers=[offer_track(60, 1)]
    )

    assert f.verdict == "strong_evidence"
    assert f.evidence_strength in ("moderate", "high")


def test_repeated_resets_but_offer_changes_is_suspicious():
    vals = []
    for _ in range(3):
        vals += [60 - i for i in range(20)]

    offs = {
        "id": "o",
        "element": "p",
        "obs": [
            {
                "t": T0 + i * 1000,
                "price": 100.0 + i,
                "available": True
            }
            for i in range(60)
        ]
    }

    f, _ = run(timers=[timer_track(vals)], offers=[offs])
    assert f.verdict == "suspicious"


def test_expiry_with_persistent_offer_is_suspicious():
    vals = [20 - i for i in range(20)] + [0] * 20

    f, _ = run(
        timers=[timer_track(vals)],
        offers=[offer_track(40, 1)]
    )

    assert f.verdict == "suspicious"
    assert any(
        e["type"] == "offer_persists_after_expiry"
        for e in f.timer_events
    )


def test_expiry_with_offer_ending_is_normal():
    vals = [20 - i for i in range(20)] + [0] * 20

    f, _ = run(
        timers=[timer_track(vals)],
        offers=[
            offer_track(40, 1, available=lambda i: i < 21)
        ]
    )

    assert f.verdict == "normal"


def test_expiry_without_offer_data_is_inconclusive():
    vals = [20 - i for i in range(20)] + [0] * 20

    f, _ = run(timers=[timer_track(vals)])
    assert f.verdict == "inconclusive"


def test_restart_after_reload_detected_and_two_reloads_strong():
    # Timer restarts at 120 after each of two reloads.
    vals = [
        (0, 120),
        (1, 119),
        (2, 118),
        (3, 117),
        (10, 120),
        (11, 119),
        (12, 118),
        (13, 117),
        (20, 120),
        (21, 119),
        (22, 118)
    ]

    f, _ = run(
        timers=[timer_track(vals, reloads=(8, 18))],
        offers=[offer_track(25, 1)]
    )

    assert sum(
        1 for e in f.timer_events
        if e["type"] == "restart_after_reload"
    ) == 2

    assert f.verdict == "strong_evidence"


def test_timer_survives_reload_consistently_is_normal():
    vals = [
        (0, 120),
        (1, 119),
        (2, 118),
        (3, 117),
        (10, 110),
        (11, 109),
        (12, 108)
    ]

    f, _ = run(
        timers=[timer_track(vals, reloads=(6,))]
    )

    assert f.verdict == "normal"
    assert any(
        e["type"] == "consistent_across_reload"
        for e in f.timer_events
    )


def test_stalled_timer_flagged():
    vals = [(i, 300) for i in range(30)]

    f, _ = run(timers=[timer_track(vals)])

    assert f.verdict == "suspicious"
    assert any(
        e["type"] == "stalled"
        for e in f.timer_events
    )


def test_rate_mismatch_flagged():
    vals = [(i, 300 - i * 3) for i in range(30)]

    f, _ = run(timers=[timer_track(vals)])

    assert any(
        e["type"] == "rate_mismatch"
        for e in f.timer_events
    )

    assert f.verdict == "suspicious"


def test_timer_increase_flagged():
    vals = (
        [(i, 100 - i) for i in range(15)]
        + [
            (15 + i, 100 - 14 + 6 - i)
            for i in range(10)
        ]
    )

    f, _ = run(timers=[timer_track(vals)])
    assert f.verdict == "suspicious"


def test_recurring_promotion_wording_caps_strong():
    vals = []

    for _ in range(3):
        vals += [60 - i for i in range(20)]

    f, _ = run(
        timers=[
            timer_track(vals, label="Daily deal ends in")
        ],
        offers=[offer_track(60, 1)]
    )

    assert f.verdict == "suspicious"
    assert any(
        "recurring" in l.lower()
        for l in f.limitations
    )


def test_fusion_precedence_and_empty_page():
    p = EvidencePayload(**payload())
    r = fuse(p, run_detectors(p))

    assert r["verdict"] == "inconclusive"

    p = EvidencePayload(
        **payload(
            timers=[
                timer_track([300 - i for i in range(40)])
            ]
        )
    )

    assert fuse(p, run_detectors(p))["verdict"] == "normal"


def test_isolated_glitch_reading_is_ignored():
    # Placeholder value shown briefly after a reload.
    vals = [
        (0, 90),
        (1, 89),
        (2, 88),
        (3, 87),
        (4, 86),
        (5, 85),
        (5.5, 90),
        (6, 84),
        (7, 83),
        (8, 82),
        (12, 78)
    ]

    f, _ = run(
        timers=[timer_track(vals, reloads=(5.2,))]
    )

    assert f.verdict == "normal"
    assert any(
        "glitch" in l
        for l in f.limitations
    )


def test_real_reset_is_not_mistaken_for_glitch():
    vals = (
        [(i, 60 - i) for i in range(10)]
        + [(10 + i, 60 - i) for i in range(10)]
    )

    f, _ = run(timers=[timer_track(vals)])

    assert any(
        e["type"] == "reset"
        for e in f.timer_events
    )


def test_expired_persistent_offer_with_reloads_stays_suspicious():
    vals = (
        [(i, 20 - i) for i in range(21)]
        + [(i, 0) for i in range(21, 31)]
        + [(31, 25), (32, 24), (33, 23), (34, 22), (35, 21)]
        + [(36, 25), (37, 24), (38, 23), (39, 22), (40, 21)]
    )

    f, _ = run(
        timers=[
            timer_track(vals, reloads=(30, 35))
        ],
        offers=[offer_track(80, 1)]
    )

    assert f.verdict == "suspicious"
    assert any(
        e["type"] == "offer_persists_after_expiry"
        for e in f.timer_events
    )


def test_expiry_uses_first_post_expiry_offer_not_later_stale_reading():
    vals = [(i, 20 - i) for i in range(21)] + [(i, 0) for i in range(21, 31)]

    offers = [{
        "id": "o1",
        "element": "div.price",
        "obs": [
            {
                "t": T0 + 19_000,
                "price": 499.0,
                "original_price": 999.0,
                "available": True,
                "text": "Deal price"
            },
            {
                "t": T0 + 23_000,
                "price": 799.0,
                "original_price": None,
                "available": False,
                "text": "Regular price"
            },
            {
                "t": T0 + 25_000,
                "price": 499.0,
                "original_price": 999.0,
                "available": True,
                "text": "Deal price"
            }
        ]
    }]

    f, _ = run(
        timers=[timer_track(vals)],
        offers=offers
    )

    assert f.verdict == "normal"
    assert any(
        e["type"] == "offer_changed_after_expiry"
        for e in f.timer_events
    )
