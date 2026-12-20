from pathlib import Path

import pytest

from timetable_builder.config import Config, ConfigError, load_config
from timetable_builder.scheduler import BLANK, SKIP, schedule
from timetable_builder.validate import validate

CONFIGS = Path(__file__).resolve().parent.parent / "configs"


@pytest.fixture(params=["session_26_27_som.json", "example_small_school.json", "som_2027_week1.json", "demo_greenfield_academy.json"])
def cfg(request):
    return load_config(CONFIGS / request.param)


def test_no_rule_violations(cfg):
    result = schedule(cfg)
    assert validate(result) == []


def test_deterministic_for_same_seed(cfg):
    a, b = schedule(cfg, seed=7), schedule(cfg, seed=7)
    assert a.grid == b.grid


def test_group_class_counts(cfg):
    result = schedule(cfg)
    for bid in cfg.batch_order():
        group = cfg.group[cfg.batch[bid]["group"]]
        days_with_class = 0
        for day in cfg.days:
            periods = cfg.batch_periods(bid)
            vals = [result.grid[day["id"]][p][bid] for p in periods]
            if any(v != SKIP for v in vals):
                days_with_class += 1
                assert len(vals) == group["classes_per_day"]
        assert days_with_class <= group["days_per_week"]


def test_batches_stay_in_their_fixed_periods(cfg):
    result = schedule(cfg)
    for day in cfg.days:
        for period, row in result.grid[day["id"]].items():
            for bid in row:
                assert period in cfg.batch_periods(bid)


def test_pending_teacher_is_never_scheduled():
    raw = load_config(CONFIGS / "session_26_27_som.json").raw
    raw = {**raw, "rules": {**raw["rules"], "pending_teachers": ["B7"]}}
    result = schedule(Config(raw))
    used = {
        v for day in result.grid.values() for row in day.values()
        for v in row.values() if v not in (SKIP, BLANK)
    }
    assert "B7" not in used
    assert validate(result) == []


def test_bad_config_is_rejected():
    raw = load_config(CONFIGS / "example_small_school.json").raw
    broken = {**raw, "batches": [{"id": "X", "group": "NOPE", "start": "P1", "teachers": ["M1"]}]}
    with pytest.raises(ConfigError):
        Config(broken)


def test_run_that_does_not_fit_is_rejected():
    raw = load_config(CONFIGS / "example_small_school.json").raw
    broken = {**raw, "batches": [{"id": "X", "group": "SR", "start": "P5", "teachers": ["M1", "S1", "E1"]}]}
    with pytest.raises(ConfigError):
        Config(broken)


def _with_rooms(strengths, rooms):
    raw = load_config(CONFIGS / "example_small_school.json").raw
    batches = [{**b, "strength": strengths.get(b["id"])} for b in raw["batches"]]
    return Config({**raw, "batches": batches, "rooms": rooms})


def test_rooms_fit_strength_and_are_not_double_booked():
    raw = load_config(CONFIGS / "example_small_school.json").raw
    ids = [b["id"] for b in raw["batches"]]
    rooms = [{"id": f"R{i}", "capacity": 30 + 10 * i} for i in range(len(ids))]
    cfg = _with_rooms({b: 30 + 10 * i for i, b in enumerate(ids)}, rooms)
    result = schedule(cfg)
    assert validate(result) == []
    for d, by_batch in result.rooms.items():
        for bid, rid in by_batch.items():
            assert cfg.room[rid]["capacity"] >= cfg.batch[bid]["strength"]


def test_batch_too_big_for_every_room_is_skipped():
    raw = load_config(CONFIGS / "example_small_school.json").raw
    big = raw["batches"][0]["id"]
    rooms = [{"id": f"R{i}", "capacity": 40} for i in range(len(raw["batches"]))]
    result = schedule(_with_rooms({big: 500}, rooms))
    assert validate(result) == []
    assert all(big not in by_batch for by_batch in result.rooms.values())
    assert any(big in w and "no free room" in w for w in result.warnings)


def test_unknown_preferred_room_is_rejected():
    raw = load_config(CONFIGS / "example_small_school.json").raw
    batches = [{**raw["batches"][0], "room": "Nowhere"}] + raw["batches"][1:]
    with pytest.raises(ConfigError):
        Config({**raw, "batches": batches, "rooms": [{"id": "R1", "capacity": 10}]})
