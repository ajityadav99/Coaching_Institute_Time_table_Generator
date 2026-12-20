"""Standalone HTML and JSON export."""
from __future__ import annotations

import json
from importlib import resources

from .scheduler import Result


def result_to_dict(result: Result) -> dict:
    cfg = result.cfg
    return {
        "name": cfg.name,
        "days": cfg.days,
        "periods": [{"id": p["id"], "label": p["label"]} for p in cfg.periods],
        "breaks": cfg.breaks,
        "subjects": cfg.subjects,
        "teachers": cfg.teachers,
        "groups": [
            {
                "name": g["name"],
                "title": g.get("title", g["name"]),
                "color": "#" + g["color"],
                "batches": [
                    {"id": b["id"], "periods": cfg.batch_periods(b["id"]),
                     "strength": b.get("strength")}
                    for b in cfg.batches if b["group"] == g["name"]
                ],
            }
            for g in cfg.groups
        ],
        "grid": result.grid,
        "rooms": {r["id"]: r["capacity"] for r in cfg.rooms},
        "room_of": result.rooms,
        "day_load": {t: dict(v) for t, v in result.day_load.items()},
        "week_load": dict(result.week_load),
        "warnings": result.warnings,
    }


def export_json(result: Result, path: str) -> str:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(result_to_dict(result), fh, indent=2)
    return path


def export_html(result: Result, path: str) -> str:
    template = resources.files("timetable_builder").joinpath("templates/viewer.html").read_text(
        encoding="utf-8")
    payload = json.dumps(result_to_dict(result)).replace("</", "<\\/")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(template.replace("__DATA__", payload).replace("__TITLE__", result.cfg.name))
    return path
