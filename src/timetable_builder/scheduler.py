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
    # rooms[day][batch] -> room id (only when the config defines rooms)
    rooms: dict = field(default_factory=dict)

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
    room_busy = defaultdict(set)            # (day, period) -> room ids
    room_of: dict = {d["id"]: {} for d in cfg.days}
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
        rule = cfg.teacher_rules.get(t)
        cap = cfg.max_classes
        if rule:
            if day in rule["days_off"]:
                return False
            if rule["window"] and not (rule["window"][0] <= cfg.period[period]["start"]
                                       and cfg.period[period]["end"] <= rule["window"][1]):
                return False
            if rule["max_classes"] is not None:
                cap = min(cap, rule["max_classes"])
        if day_load[t][day] >= cap:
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

    def strength(batch):
        v = batch.get("strength")
        return int(v) if v is not None else None

    def room_free(room, d, periods):
        return all(p not in room["blocked"] and room["id"] not in room_busy[(d, p)]
                   for p in periods)

    def allocate_rooms(d, day_index):
        """Give each batch that still needs days a room for its whole run.

        Batches that must run today to reach their weekly quota go first, then
        batches with a preferred room, then the largest batches. A batch keeps
        its preferred room when it is free and big enough; otherwise it gets
        the smallest free room that seats everyone (the biggest free room when
        its strength is unknown)."""
        days_left = len(cfg.days) - day_index
        wanted = []
        for b in cfg.batches:
            need = cfg.group[b["group"]]["days_per_week"] - batch_days[b["id"]]
            if need > 0 and d not in b.get("days_off", []):
                wanted.append((need >= days_left, b.get("room") is not None,
                               strength(b) or 0, rng.random(), b))
        wanted.sort(key=lambda x: x[:4], reverse=True)
        chosen = {}
        for *_, b in wanted:
            periods = cfg.batch_periods(b["id"])
            size = strength(b) or 0
            fits = [r for r in cfg.rooms if r["capacity"] >= size and room_free(r, d, periods)]
            if not fits:
                chosen[b["id"]] = None
                continue
            pref = [r for r in fits if r["id"] == b.get("room")]
            if pref:
                pick = pref[0]
            elif strength(b) is None:   # size unknown: give it the biggest free room
                pick = max(fits, key=lambda r: (r["capacity"], r["id"]))
            else:
                pick = min(fits, key=lambda r: (r["capacity"], r["id"]))
            chosen[b["id"]] = pick["id"]
            for p in periods:
                room_busy[(d, p)].add(pick["id"])
        return chosen

    def release_room(d, rid, periods):
        for p in periods:
            room_busy[(d, p)].discard(rid)

    for day_index, day in enumerate(cfg.days):
        d = day["id"]
        chosen = allocate_rooms(d, day_index) if cfg.rooms else {}
        for group in cfg.groups:
            members = [b for b in cfg.batches if b["group"] == group["name"]]
            rng.shuffle(members)
            for batch in members:
                bid = batch["id"]
                periods = cfg.batch_periods(bid)

                if batch_days[bid] >= group["days_per_week"] or d in batch.get("days_off", []):
                    for p in periods:
                        put(d, p, bid, SKIP)
                    continue
                if cfg.rooms and chosen.get(bid) is None:
                    for p in periods:
                        put(d, p, bid, SKIP)
                    size = strength(batch)
                    warnings.append(f"{d} {bid}: skipped, no free room"
                                    + (f" with {size}+ seats" if size else ""))
                    continue
                if any(rooms[(d, p)] >= cfg.max_rooms for p in periods):
                    for p in periods:
                        put(d, p, bid, SKIP)
                    if chosen.get(bid):
                        release_room(d, chosen[bid], periods)
                    warnings.append(f"{d} {bid}: skipped, room limit reached in its periods")
                    continue

                plan = plan_batch(batch, d, periods)
                blanks = sum(1 for t in plan if t is None)
                if blanks > len(periods) / 2:
                    for p in periods:
                        put(d, p, bid, SKIP)
                    if chosen.get(bid):
                        release_room(d, chosen[bid], periods)
                    warnings.append(f"{d} {bid}: skipped, not enough free teachers")
                    continue

                batch_days[bid] += 1
                if chosen.get(bid):
                    room_of[d][bid] = chosen[bid]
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

    return Result(cfg, grid, day_load, week_load, batch_days, warnings, room_of)
