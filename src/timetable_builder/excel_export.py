"""Excel export (opens in Excel and imports cleanly into Google Sheets)."""
from __future__ import annotations

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .scheduler import BLANK, SKIP, Result

NAVY, BLUE, PERIOD_BG, SKIP_BG, BLANK_BG, NA_BG = (
    "1F3864", "2E75B6", "D9E1F2", "EEEEEE", "FFF8F0", "FAFAFA")
_side = Side(style="thin", color="CCCCCC")
BORDER = Border(left=_side, right=_side, top=_side, bottom=_side)


def _cell(ws, row, col, value, bg=None, bold=False, color="000000", size=9,
          align="center", wrap=False):
    c = ws.cell(row=row, column=col, value=value)
    c.font = Font(name="Arial", bold=bold, color=color, size=size)
    c.alignment = Alignment(horizontal=align, vertical="center", wrap_text=wrap)
    if bg:
        c.fill = PatternFill("solid", start_color=bg)
    c.border = BORDER
    return c


def _label(day):
    return f"{day['id']} {day['date']}".strip() if day.get("date") else day["id"]


def _day_sheet(ws, result: Result, day: dict):
    cfg, d = result.cfg, day["id"]
    order = cfg.batch_order()
    ncols = 2 + len(order)

    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=ncols)
    _cell(ws, 1, 1, f"{cfg.name} — {_label(day)}", bg=NAVY, bold=True, color="FFFFFF", size=12)
    ws.row_dimensions[1].height = 22

    col = 3
    spans = {}
    for g in cfg.groups:
        n = sum(1 for b in cfg.batches if b["group"] == g["name"])
        spans[g["name"]] = (col, col + n - 1)
        if n:
            ws.merge_cells(start_row=2, start_column=col, end_row=2, end_column=col + n - 1)
            _cell(ws, 2, col, g.get("title", g["name"]), bg=g.get("color", "444444"),
                  bold=True, color="FFFFFF", size=10)
        col += n
    _cell(ws, 2, 1, "Period", bg=BLUE, bold=True, color="FFFFFF")
    _cell(ws, 2, 2, "Time", bg=BLUE, bold=True, color="FFFFFF")
    _cell(ws, 3, 1, "Period", bg=PERIOD_BG, bold=True)
    _cell(ws, 3, 2, "Time", bg=PERIOD_BG, bold=True)
    for i, bid in enumerate(order, start=3):
        g = cfg.group[cfg.batch[bid]["group"]]
        _cell(ws, 3, i, bid, bg=g.get("color", "444444"), bold=True, color="FFFFFF", size=8)

    row = 4
    if cfg.rooms:
        _cell(ws, row, 1, "Room", bg=PERIOD_BG, bold=True)
        _cell(ws, row, 2, "room seats / seats needed", bg=PERIOD_BG, size=8, align="left")
        for i, bid in enumerate(order, start=3):
            rid = result.rooms.get(d, {}).get(bid)
            if not rid:
                _cell(ws, row, i, "—", bg=SKIP_BG, color="AAAAAA", size=8)
                continue
            size = cfg.batch[bid].get("strength")
            _cell(ws, row, i, f"{rid}\n{cfg.room[rid]['capacity']} / {size if size is not None else '?'}",
                  bg="EEF3FB", size=8, wrap=True)
        ws.row_dimensions[row].height = 30
        row += 1
    for p in cfg.periods:
        _cell(ws, row, 1, p["id"], bg=PERIOD_BG, bold=True)
        _cell(ws, row, 2, p["label"], bg=PERIOD_BG, size=8, align="left")
        for i, bid in enumerate(order, start=3):
            if p["id"] not in cfg.batch_periods(bid):
                _cell(ws, row, i, "", bg=NA_BG)
                continue
            v = result.grid[d].get(p["id"], {}).get(bid, SKIP)
            if v == SKIP:
                _cell(ws, row, i, "—", bg=SKIP_BG, color="AAAAAA", size=8)
            elif v == BLANK:
                _cell(ws, row, i, "", bg=BLANK_BG)
            else:
                subj = cfg.subjects[cfg.teachers[v]]
                _cell(ws, row, i, f"{v}\n({subj.get('abbr', cfg.teachers[v][:3])})",
                      bg=subj.get("color", "FFFFFF"), bold=True, size=8, wrap=True)
        ws.row_dimensions[row].height = 28
        row += 1
        if p["id"] in cfg.breaks:
            ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=ncols)
            _cell(ws, row, 1, cfg.breaks[p["id"]], bg="FFF3E0", color="7B3F00", size=9)
            ws.row_dimensions[row].height = 14
            row += 1

    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=2)
    _cell(ws, row, 1, "Classes today", bg="2C3E50", bold=True, color="FFFFFF")
    for i, bid in enumerate(order, start=3):
        n = result.batch_count(bid, d)
        _cell(ws, row, i, n or "—", bg="2C3E50", bold=True, color="FFFFFF")

    ws.freeze_panes = "C5" if cfg.rooms else "C4"
    ws.column_dimensions["A"].width = 8
    ws.column_dimensions["B"].width = 20
    for i in range(3, ncols + 1):
        ws.column_dimensions[get_column_letter(i)].width = 10


def _summary_sheet(ws, result: Result):
    cfg = result.cfg
    ncols = 2 + len(cfg.days)
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=ncols)
    _cell(ws, 1, 1, f"{cfg.name} — weekly statistics", bg=NAVY, bold=True,
          color="FFFFFF", size=12)

    def header(row, first):
        _cell(ws, row, 1, first, bg=BLUE, bold=True, color="FFFFFF")
        for i, day in enumerate(cfg.days, start=2):
            _cell(ws, row, i, _label(day), bg=BLUE, bold=True, color="FFFFFF", wrap=True)
        _cell(ws, row, 2 + len(cfg.days), "Week", bg="1A5276", bold=True, color="FFFFFF")

    header(2, "Teacher")
    row = 3
    for t in sorted(cfg.teachers):
        subj = cfg.subjects[cfg.teachers[t]]
        bg = subj.get("color", "FFFFFF")
        _cell(ws, row, 1, t, bg=bg, bold=True)
        for i, day in enumerate(cfg.days, start=2):
            n = result.day_load[t][day["id"]]
            _cell(ws, row, i, n or "—", bg=bg)
        w = result.week_load[t]
        _cell(ws, row, 2 + len(cfg.days), w or "—", bg="D6E4F0", bold=True)
        row += 1

    row += 1
    header(row, "Batch")
    row += 1
    for bid in cfg.batch_order():
        g = cfg.group[cfg.batch[bid]["group"]]
        _cell(ws, row, 1, bid, bg="F2F2F2", bold=True, align="left")
        total = 0
        for i, day in enumerate(cfg.days, start=2):
            n = result.batch_count(bid, day["id"])
            total += n
            _cell(ws, row, i, n or "—", bg="F2F2F2")
        _cell(ws, row, 2 + len(cfg.days), total or "—", bg="D6E4F0", bold=True)
        row += 1

    ws.column_dimensions["A"].width = 16
    for i in range(2, ncols + 1):
        ws.column_dimensions[get_column_letter(i)].width = 11
    ws.freeze_panes = "B3"


def _notes_sheet(ws, result: Result):
    cfg = result.cfg
    labels = {d["id"]: _label(d) for d in cfg.days}
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=2)
    _cell(ws, 1, 1, f"{cfg.name} — scheduling notes", bg=NAVY, bold=True, color="FFFFFF", size=12)
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=2)
    _cell(ws, 2, 1, "Left blank = no allowed teacher was free. Skipped = the batch runs on "
          "another day of the week instead.", size=9, align="left", wrap=True)
    ws.row_dimensions[2].height = 28
    _cell(ws, 3, 1, "Day", bg=BLUE, bold=True, color="FFFFFF")
    _cell(ws, 3, 2, "Note", bg=BLUE, bold=True, color="FFFFFF")
    if not result.warnings:
        _cell(ws, 4, 1, "—")
        _cell(ws, 4, 2, "No notes: every class was filled.", align="left")
    for row, w in enumerate(result.warnings, start=4):
        day, _, rest = w.partition(" ")
        _cell(ws, row, 1, labels.get(day, day), bold=True)
        _cell(ws, row, 2, rest, align="left")
    ws.column_dimensions["A"].width = 18
    ws.column_dimensions["B"].width = 70


def export_excel(result: Result, path: str) -> str:
    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    _summary_sheet(ws, result)
    for day in result.cfg.days:
        _day_sheet(wb.create_sheet(title=_label(day)[:31]), result, day)
    _notes_sheet(wb.create_sheet(title="Scheduling notes"), result)
    wb.save(path)
    return path
