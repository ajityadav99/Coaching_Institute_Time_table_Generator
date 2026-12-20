"""Configuration loading and validation."""
from __future__ import annotations

import json
from pathlib import Path


class ConfigError(ValueError):
    """Raised when a configuration file is invalid."""


def to_minutes(text: str) -> int:
    try:
        h, m = text.split(":")
        return int(h) * 60 + int(m)
    except Exception as exc:  # noqa: BLE001
        raise ConfigError(f"Bad time '{text}', expected HH:MM in 24h format") from exc


def fmt12(minutes: int) -> str:
    h, m = divmod(minutes, 60)
    return f"{h % 12 or 12:02d}:{m:02d} {'AM' if h < 12 else 'PM'}"


class Config:
    """Validated, normalised view of a timetable configuration."""

    REQUIRED = ["name", "days", "periods", "subjects", "teachers", "groups", "batches"]

    def __init__(self, raw: dict):
        self.raw = raw
        for key in self.REQUIRED:
            if key not in raw:
                raise ConfigError(f"Missing required key '{key}'")

        self.name = raw["name"]
        self.seed = int(raw.get("seed", 1))

        rules = raw.get("rules", {})
        self.max_classes = int(rules.get("max_classes_per_teacher_per_day", 4))
        self.max_rooms = int(rules.get("max_rooms", 10**6))
        self.max_hours = float(rules.get("max_working_hours_per_day", 9))
        self.pending_teachers = set(rules.get("pending_teachers", []))
        self.no_cross = {tuple(p) for p in rules.get("non_consecutive_period_pairs", [])}

        self.days = [d if isinstance(d, dict) else {"id": d} for d in raw["days"]]
        if not self.days:
            raise ConfigError("'days' must not be empty")

        self.periods = []
        for p in raw["periods"]:
            start, end = to_minutes(p["start"]), to_minutes(p["end"])
            if end <= start:
                raise ConfigError(f"Period {p['id']} ends before it starts")
            self.periods.append(
                {"id": p["id"], "start": start, "end": end,
                 "label": f"{fmt12(start)} – {fmt12(end)}"}
            )
        self.period_ids = [p["id"] for p in self.periods]
        self.period = {p["id"]: p for p in self.periods}
        if len(set(self.period_ids)) != len(self.period_ids):
            raise ConfigError("Duplicate period ids")

        self.breaks = {b["after"]: b["label"] for b in raw.get("breaks", [])}
        for pid in self.breaks:
            if pid not in self.period:
                raise ConfigError(f"Break refers to unknown period '{pid}'")

        self.subjects = {
            k: {**v, "color": str(v.get("color", "FFFFFF")).lstrip("#")}
            for k, v in raw["subjects"].items()
        }
        self.teachers = dict(raw["teachers"])
        for code, subj in self.teachers.items():
            if subj not in self.subjects:
                raise ConfigError(f"Teacher {code} has unknown subject '{subj}'")

        self.groups = [
            {**g, "color": str(g.get("color", "444444")).lstrip("#")} for g in raw["groups"]
        ]
        self.group = {g["name"]: g for g in self.groups}
        for g in self.groups:
            for key in ("name", "classes_per_day", "days_per_week"):
                if key not in g:
                    raise ConfigError(f"Group is missing '{key}': {g}")

        self.batches = raw["batches"]
        self.batch = {b["id"]: b for b in self.batches}
        if len(self.batch) != len(self.batches):
            raise ConfigError("Duplicate batch ids")
        for b in self.batches:
            if b["group"] not in self.group:
                raise ConfigError(f"Batch {b['id']}: unknown group '{b['group']}'")
            if b["start"] not in self.period:
                raise ConfigError(f"Batch {b['id']}: unknown start period '{b['start']}'")
            for t in b["teachers"]:
                if t not in self.teachers:
                    raise ConfigError(f"Batch {b['id']}: unknown teacher '{t}'")
        self._periods_cache = {b["id"]: self._run(b) for b in self.batches}

        # optional per-teacher limits: days off, working window, own class cap
        day_ids = {d["id"] for d in self.days}
        self.teacher_rules = {}
        for code, tr in raw.get("teacher_rules", {}).items():
            if code not in self.teachers:
                raise ConfigError(f"teacher_rules: unknown teacher '{code}'")
            rule = {"days_off": set(tr.get("days_off", [])), "window": None,
                    "max_classes": int(tr["max_classes"]) if tr.get("max_classes") else None}
            if tr.get("window"):
                a, b = tr["window"]
                rule["window"] = (to_minutes(a), to_minutes(b))
            self.teacher_rules[code] = rule
        for b in self.batches:
            for d in b.get("days_off", []):
                if d not in day_ids:
                    raise ConfigError(f"Batch {b['id']}: days_off has unknown day '{d}'")

        # optional named rooms with seat capacity
        self.rooms = []
        for r in raw.get("rooms", []):
            if "id" not in r or "capacity" not in r:
                raise ConfigError(f"Room needs 'id' and 'capacity': {r}")
            blocked = r.get("blocked", {})
            if isinstance(blocked, list):
                blocked = {p: "reserved" for p in blocked}
            for pid in blocked:
                if pid not in self.period:
                    raise ConfigError(f"Room {r['id']}: blocked period '{pid}' is unknown")
            self.rooms.append({"id": r["id"], "capacity": int(r["capacity"]), "blocked": dict(blocked)})
        self.room = {r["id"]: r for r in self.rooms}
        if len(self.room) != len(self.rooms):
            raise ConfigError("Duplicate room ids")
        for b in self.batches:
            if b.get("room") is not None and b["room"] not in self.room:
                raise ConfigError(f"Batch {b['id']}: unknown room '{b['room']}'")
            if b.get("strength") is not None and int(b["strength"]) < 0:
                raise ConfigError(f"Batch {b['id']}: strength must be 0 or more")

    # ------------------------------------------------------------------
    def consecutive(self, a: str, b: str) -> bool:
        ia, ib = self.period_ids.index(a), self.period_ids.index(b)
        return ib == ia + 1 and (a, b) not in self.no_cross

    def _run(self, batch: dict) -> list[str]:
        n = self.group[batch["group"]]["classes_per_day"]
        run = [batch["start"]]
        idx = self.period_ids.index(batch["start"])
        while len(run) < n:
            idx += 1
            if idx >= len(self.period_ids) or not self.consecutive(run[-1], self.period_ids[idx]):
                raise ConfigError(
                    f"Batch {batch['id']} needs {n} consecutive periods from "
                    f"{batch['start']} but the day structure does not allow it"
                )
            run.append(self.period_ids[idx])
        return run

    def batch_periods(self, batch_id: str) -> list[str]:
        return self._periods_cache[batch_id]

    def batch_order(self) -> list[str]:
        """Batches ordered by group order in the config, then batch order."""
        return [b["id"] for g in self.groups for b in self.batches if b["group"] == g["name"]]


def load_config(path: str | Path) -> Config:
    with open(path, encoding="utf-8") as fh:
        return Config(json.load(fh))
