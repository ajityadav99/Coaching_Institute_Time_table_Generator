"""Independent validation of a generated timetable against the hard rules."""
from __future__ import annotations

from collections import defaultdict

from .scheduler import BLANK, SKIP, Result


def validate(result: Result) -> list[str]:
    cfg, grid = result.cfg, result.grid
    errors: list[str] = []
    teacher_slots = defaultdict(list)       # (teacher, day, period) -> batches
    teacher_day = defaultdict(set)          # (teacher, day) -> periods
    room_use = defaultdict(int)             # (day, period) -> batches
    group_days = defaultdict(int)           # batch -> days with at least one class

    for day in cfg.days:
        d = day["id"]
        for bid in cfg.batch_order():
            batch = cfg.batch[bid]
            group = cfg.group[batch["group"]]
            fixed = cfg.batch_periods(bid)

            # no class outside the batch's fixed periods
            for p, row in grid[d].items():
                if bid in row and p not in fixed:
                    errors.append(f"{d} {bid}: has an entry in {p}, outside its fixed periods")

            values = [grid[d].get(p, {}).get(bid, SKIP) for p in fixed]
            taught = [v for v in values if v not in (SKIP, BLANK)]
            if not taught and all(v == SKIP for v in values):
                continue
            group_days[bid] += 1
            if d in batch.get("days_off", []):
                errors.append(f"{d} {bid}: has classes on its day off")
            if len(values) != group["classes_per_day"]:
                errors.append(f"{d} {bid}: wrong number of periods")

            if len(set(taught)) != len(taught):
                errors.append(f"{d} {bid}: same teacher used more than once")
            subjects = [cfg.teachers[t] for t in taught]
            if len(set(subjects)) != len(subjects):
                errors.append(f"{d} {bid}: same subject used more than once")
            for t in taught:
                if t not in batch["teachers"]:
                    errors.append(f"{d} {bid}: {t} is not mapped to this batch")
                if t in cfg.pending_teachers:
                    errors.append(f"{d} {bid}: pending teacher {t} was scheduled")
            for p, v in zip(fixed, values):
                room_use[(d, p)] += 1
                if v not in (SKIP, BLANK):
                    teacher_slots[(v, d, p)].append(bid)
                    teacher_day[(v, d)].add(p)

    for (t, d, p), batches in teacher_slots.items():
        if len(batches) > 1:
            errors.append(f"{d} {p}: teacher {t} is in two batches at once {batches}")

    for (t, d), ps in teacher_day.items():
        rule = cfg.teacher_rules.get(t)
        cap = cfg.max_classes
        if rule and rule["max_classes"] is not None:
            cap = min(cap, rule["max_classes"])
        if len(ps) > cap:
            errors.append(f"{d}: teacher {t} has {len(ps)} classes (max {cap})")
        if rule and d in rule["days_off"]:
            errors.append(f"{d}: teacher {t} is scheduled on a day off")
        if rule and rule["window"]:
            for p in ps:
                if not (rule["window"][0] <= cfg.period[p]["start"] and cfg.period[p]["end"] <= rule["window"][1]):
                    errors.append(f"{d} {p}: teacher {t} is outside their working slot")
        span = max(cfg.period[p]["end"] for p in ps) - min(cfg.period[p]["start"] for p in ps)
        if span > cfg.max_hours * 60:
            errors.append(f"{d}: teacher {t} works {span / 60:.1f} h (max {cfg.max_hours})")

    for (d, p), n in room_use.items():
        if n > cfg.max_rooms:
            errors.append(f"{d} {p}: {n} rooms in use (max {cfg.max_rooms})")

    if cfg.rooms:
        held = defaultdict(list)            # (day, period, room) -> batches
        for d, by_batch in result.rooms.items():
            for bid, rid in by_batch.items():
                room = cfg.room.get(rid)
                if room is None:
                    errors.append(f"{d} {bid}: unknown room {rid}")
                    continue
                size = cfg.batch[bid].get("strength")
                if size is not None and int(size) > room["capacity"]:
                    errors.append(f"{d} {bid}: {size} students in {rid} ({room['capacity']} seats)")
                for p in cfg.batch_periods(bid):
                    if p in room["blocked"]:
                        errors.append(f"{d} {bid}: {rid} is reserved in {p}")
                    held[(d, p, rid)].append(bid)
        for (d, p, rid), bs in held.items():
            if len(bs) > 1:
                errors.append(f"{d} {p}: {rid} is double-booked {bs}")
        for day in cfg.days:
            d = day["id"]
            for bid in cfg.batch_order():
                vals = [grid[d].get(p, {}).get(bid, SKIP) for p in cfg.batch_periods(bid)]
                if any(v != SKIP for v in vals) and bid not in result.rooms.get(d, {}):
                    errors.append(f"{d} {bid}: has classes but no room")

    for bid, n in group_days.items():
        limit = cfg.group[cfg.batch[bid]["group"]]["days_per_week"]
        if n > limit:
            errors.append(f"{bid}: scheduled on {n} days (max {limit})")

    return errors
