"""Core scheduling engine.

Strategy
--------
Days are processed in order. Inside a day, groups are processed in the order
given in the config and batches inside a group are shuffled (seeded) for
fairness. For each batch the engine tries every permutation of its eligible
teachers over the batch's fixed periods and keeps the valid one with the
lowest "cost" (least loaded teachers, fewest back-to-back classes). If no full
permutation is valid it falls back to a partial assignment and leaves the
unfillable periods blank. If more than half the periods would be blank the
batch is skipped for that day and tried again the next day.

This is a heuristic, not an exact solver: it is deterministic for a given seed
and always respects the hard rules, but it does not prove optimality.
"""
from __future__ import annotations

import itertools
import random
from collections import defaultdict
from dataclasses import dataclass, field

from .config import Config

SKIP = "--"    # batch has no class on this day
BLANK = ""     # period belongs to the batch but no valid teacher was found


@dataclass
class Result:
    cfg: Config
    # grid[day][period][batch] -> teacher code, BLANK or SKIP
    grid: dict
    day_load: dict
    week_load: dict
    batch_days: dict
    warnings: list = field(default_factory=list)

    def batch_count(self, batch: str, day: str) -> int:
        return sum(
            1
            for p in self.cfg.batch_periods(batch)
            if self.grid[day].get(p, {}).get(batch, SKIP) not in (SKIP, BLANK)
        )


def schedule(cfg: Config, seed: int | None = None) -> Result:
    rng = random.Random(cfg.seed if seed is None else seed)

    grid: dict = {d["id"]: {} for d in cfg.days}
    day_load = defaultdict(lambda: defaultdict(int))
    day_periods = defaultdict(lambda: defaultdict(set))
    busy: set = set()
    week_load = defaultdict(int)
    batch_days = defaultdict(int)
    rooms = defaultdict(int)
    warnings: list = []
    ids = cfg.period_ids
    max_span = cfg.max_hours * 60

    def put(day, period, batch, value):
        grid[day].setdefault(period, {})[batch] = value

    def teacher_ok(t, day, period):
        if t in cfg.pending_teachers:
            return False
        if (t, day, period) in busy:
            return False
        if day_load[t][day] >= cfg.max_classes:
            return False
        ps = day_periods[t][day] | {period}
        span = max(cfg.period[p]["end"] for p in ps) - min(cfg.period[p]["start"] for p in ps)
        return span <= max_span

    def adjacency_penalty(t, day, period):
        i = ids.index(period)
        pen = 0
        for j in (i - 1, i + 1):
            if 0 <= j < len(ids) and (t, day, ids[j]) in busy:
                pen += 5
        return pen

    def plan_batch(batch, day, periods):
        eligible = [t for t in batch["teachers"] if t not in cfg.pending_teachers]
        n = len(periods)

        # 1) try every full permutation, keep the cheapest valid one
        best, best_cost = None, None
        if len(eligible) >= n:
            perms = list(itertools.permutations(eligible, n))
            rng.shuffle(perms)
            for perm in perms:
                subjects = [cfg.teachers[t] for t in perm]
                if len(set(subjects)) != n:
                    continue
                if not all(teacher_ok(t, day, p) for t, p in zip(perm, periods)):
                    continue
                cost = sum(week_load[t] + adjacency_penalty(t, day, p)
                           for t, p in zip(perm, periods))
                if best_cost is None or cost < best_cost:
                    best, best_cost = list(perm), cost
            if best:
                return best

        # 2) partial greedy fallback
        plan, used_t, used_s = [], set(), set()
        for p in periods:
            options = [
                t for t in eligible
                if t not in used_t and cfg.teachers[t] not in used_s and teacher_ok(t, day, p)
            ]
            options.sort(key=lambda t: (week_load[t] + adjacency_penalty(t, day, p), rng.random()))
            if options:
                plan.append(options[0])
                used_t.add(options[0])
                used_s.add(cfg.teachers[options[0]])
            else:
                plan.append(None)
        return plan

    for day in cfg.days:
        d = day["id"]
        for group in cfg.groups:
            members = [b for b in cfg.batches if b["group"] == group["name"]]
            rng.shuffle(members)
            for batch in members:
                bid = batch["id"]
                periods = cfg.batch_periods(bid)

                if batch_days[bid] >= group["days_per_week"]:
                    for p in periods:
                        put(d, p, bid, SKIP)
                    continue
                if any(rooms[(d, p)] >= cfg.max_rooms for p in periods):
                    for p in periods:
                        put(d, p, bid, SKIP)
                    warnings.append(f"{d} {bid}: skipped, no free room in its periods")
                    continue

                plan = plan_batch(batch, d, periods)
                blanks = sum(1 for t in plan if t is None)
                if blanks > len(periods) / 2:
                    for p in periods:
                        put(d, p, bid, SKIP)
                    warnings.append(f"{d} {bid}: skipped, not enough free teachers")
                    continue

                batch_days[bid] += 1
                for p, t in zip(periods, plan):
                    rooms[(d, p)] += 1
                    if t is None:
                        put(d, p, bid, BLANK)
                        warnings.append(f"{d} {bid} {p}: left blank, no valid teacher")
                        continue
                    put(d, p, bid, t)
                    busy.add((t, d, p))
                    day_load[t][d] += 1
                    day_periods[t][d].add(p)
                    week_load[t] += 1

    return Result(cfg, grid, day_load, week_load, batch_days, warnings)
