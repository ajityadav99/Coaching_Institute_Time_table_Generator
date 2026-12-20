"""Institute questionnaire: an Excel/Google Sheets workbook that non-programmers
fill in, and the converter that turns it into a timetable config.

``write_questionnaire`` creates the workbook (blank, or pre-filled from an
existing config). ``read_questionnaire`` reads a filled workbook back and
returns a config dict plus a list of notes for the person who filled it in.

Layout contract (shared by writer and reader): every table tab has its column
headings on row 4 and data from row 5. Rows whose first cell starts with
"e.g." are examples and are ignored.
"""
from __future__ import annotations

import datetime as dt
import re

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from .config import ConfigError, fmt12, to_minutes

HEAD_ROW, DATA_ROW = 4, 5
EXAMPLE = "e.g."
WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

T_START = "Start here"
T_INST = "1 Institute & week"
T_PER = "2 Periods & breaks"
T_SUBJ = "3 Subjects"
T_SLOT = "4 Working slots"
T_TEACH = "5 Teachers"
T_ROOM = "6 Rooms"
T_TYPE = "7 Batch types"
T_BATCH = "8 Batches"
T_RULE = "9 Rules"
T_SPEC = "10 Special needs"

INST_Q = [
    ("Institute name", "Greenfield Academy"),
    ("Stream / school (optional)", "Medical and Engineering"),
    ("Title printed on the timetable", "Greenfield Academy – Week of 1-6 Feb 2027"),
    ("Week start date (DD-MM-YYYY)", "01-02-2027. Leave blank for an undated weekly template"),
    ("Working days", "Mon, Tue, Wed, Thu, Fri, Sat (leave out the weekly off day)"),
    ("Closed days or holidays this week", "05-02-2027 or Fri. Blank if none"),
    ("Arrangement number", "Any whole number. Change it to get a different valid timetable"),
]
RULE_Q = [
    ("Max classes per teacher per day", "4", "Hard limit"),
    ("Max working hours per teacher per day", "9", "From a teacher's first class start to last class end"),
    ("Max classrooms in use at the same time", "", "Blank = number of rooms on tab 6 (or no limit)"),
    ("Teachers whose details are pending", "", "Codes, e.g. PHY3. Their classes are left blank"),
]
ALWAYS = [
    "A teacher is never in two batches at the same time.",
    "A teacher only teaches the batches listed for them on tab 8.",
    "No teacher and no subject repeats inside one batch on the same day.",
    "A batch's classes run back to back from its start period, with no gaps.",
    "No classes during breaks (lunch, doubt session).",
    "Each batch sits in a room with at least as many seats as it has students.",
    "If no allowed teacher is free, the class is left blank and listed in the notes. Nothing is invented.",
    "Teachers avoid back-to-back classes and load is spread evenly where possible.",
]
COLOR_NAMES = {
    "powder blue": "B0E0E6", "light blue": "ADD8E6", "blue": "9DC3E6", "light yellow": "FFFACD",
    "yellow": "FFF2A8", "light green": "90EE90", "green": "A9D18E", "lavender": "DDA0DD",
    "purple": "D5A6E6", "peach": "FFDAB9", "orange": "F8CBAD", "pink": "F4C2D7", "grey": "D9D9D9",
    "gray": "D9D9D9", "teal": "A2D9CE", "white": "FFFFFF",
}
SUBJECT_PALETTE = ["ADD8E6", "FFFACD", "90EE90", "DDA0DD", "FFDAB9", "A2D9CE", "F4C2D7", "D9D9D9"]
GROUP_PALETTE = ["1A5276", "145A32", "7D6608", "6C3483", "922B21", "1B4F72", "4D5656"]

NAVY, BLUE, EX_BG, ANS_BG = "1F3864", "2E75B6", "F2F2F2", "FFFFE0"
_side = Side(style="thin", color="BFBFBF")
_border = Border(left=_side, right=_side, top=_side, bottom=_side)


# ---------------------------------------------------------------- writing
def _title(ws, text, sub, ncols):
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=ncols)
    c = ws.cell(1, 1, text)
    c.font = Font(bold=True, size=14, color="FFFFFF")
    c.fill = PatternFill("solid", start_color=NAVY)
    c.alignment = Alignment(vertical="center")
    ws.row_dimensions[1].height = 26
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=ncols)
    c = ws.cell(2, 1, sub)
    c.font = Font(italic=True, size=10, color="444444")
    c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.row_dimensions[2].height = 46


def _header(ws, cols, widths):
    for i, (h, w) in enumerate(zip(cols, widths), 1):
        c = ws.cell(HEAD_ROW, i, h)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", start_color=BLUE)
        c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
        c.border = _border
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.row_dimensions[HEAD_ROW].height = 34
    ws.freeze_panes = ws.cell(DATA_ROW, 1)


def _rows(ws, data, ncols, blank=25, examples=()):
    r = DATA_ROW
    for ex in examples:
        for i in range(ncols):
            v = ex[i] if i < len(ex) else None
            if i == 0:
                v = f"{EXAMPLE} {v}"
            c = ws.cell(r, i + 1, v)
            c.border = _border
            c.fill = PatternFill("solid", start_color=EX_BG)
            c.font = Font(italic=True, color="7F7F7F")
        r += 1
    for d in data:
        for i in range(ncols):
            v = d[i] if i < len(d) else None
            c = ws.cell(r, i + 1, v)
            c.border = _border
            c.alignment = Alignment(vertical="top", wrap_text=isinstance(v, str) and len(v) > 30)
        r += 1
    for _ in range(blank):
        for i in range(ncols):
            ws.cell(r, i + 1).border = _border
        r += 1
    return r


def _qa(ws, questions, answers, with_help=True):
    for i, q in enumerate(questions):
        r = DATA_ROW + i
        vals = [i + 1, q[0], answers[i] if i < len(answers) else None, q[-1] if with_help else None]
        for col, v in enumerate(vals, 1):
            c = ws.cell(r, col, v)
            c.border = _border
            c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.cell(r, 3).fill = PatternFill("solid", start_color=ANS_BG)
        ws.cell(r, 4).font = Font(italic=True, color="666666")


def _list(ws, formula, rng):
    v = DataValidation(type="list", formula1=formula, allow_blank=True)
    ws.add_data_validation(v)
    v.add(rng)


def _parse_label_times(label):
    found = re.findall(r"(\d{1,2}):(\d{2})\s*([AaPp][Mm])?", label or "")
    out = []
    for h, m, ampm in found[:2]:
        h = int(h)
        if ampm:
            h = h % 12 + (12 if ampm.lower() == "pm" else 0)
        out.append(f"{h:02d}:{m}")
    return out if len(out) == 2 else [None, None]


def write_questionnaire(path, raw: dict | None = None) -> str:
    """Write the questionnaire. With ``raw`` (a config dict) it is pre-filled."""
    raw = raw or {}
    examples = not raw
    wb = Workbook()

    # Start here ----------------------------------------------------------
    ws = wb.active
    ws.title = T_START
    _title(ws, "Timetable Builder — institute questionnaire",
           "Fill the tabs 1 to 10 in order. Grey rows starting with \"e.g.\" are examples and are ignored. "
           "Yellow cells are answers. Teacher codes (P1, C2…) are printed on the timetable; names never are.", 4)
    steps = [
        ("1", "Fill tabs 1 to 9. Tab 10 is for anything special not covered elsewhere."),
        ("2", "Save the file as Timetable_Questionnaire.xlsx inside the Timetable Builder folder. "
              "In Google Sheets: File > Download > Microsoft Excel (.xlsx)."),
        ("3", "Double-click Build_Timetable (Windows: Build_Timetable.bat, Mac: build_timetable.command)."),
        ("4", "Your timetable opens in the browser. The spreadsheet version is in the output folder, "
              "ready to import into Google Sheets."),
        ("5", "If something in the questionnaire is wrong or missing, the window says which tab and row to fix."),
    ]
    _header(ws, ["Step", "What to do"], [7, 95])
    for i, (n, t) in enumerate(steps):
        r = DATA_ROW + i
        ws.cell(r, 1, n).font = Font(bold=True)
        ws.cell(r, 1).alignment = Alignment(horizontal="center", vertical="top")
        c = ws.cell(r, 2, t)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[r].height = 30
    r = DATA_ROW + len(steps) + 1
    ws.cell(r, 1, "Rules the builder always applies").font = Font(bold=True, size=11)
    for i, t in enumerate(ALWAYS, 1):
        ws.cell(r + i, 1, "•")
        ws.cell(r + i, 2, t).alignment = Alignment(wrap_text=True)

    # 1 Institute ---------------------------------------------------------
    ws = wb.create_sheet(T_INST)
    _title(ws, "1. Institute and week", "Answer in the yellow column.", 4)
    _header(ws, ["#", "Question", "Answer", "Example / help"], [5, 40, 36, 60])
    ans = []
    if raw:
        days = raw.get("days", [])
        start = ""
        dated = [d for d in days if d.get("date")]
        if dated:
            first = dt.datetime.strptime(dated[0]["date"], "%d %b %Y").date()
            start = first.strftime("%d-%m-%Y")
        ans = ["", "", raw.get("name", ""), start, ", ".join(d["id"] for d in days), "", raw.get("seed", 1)]
    _qa(ws, INST_Q, ans)

    # 2 Periods -----------------------------------------------------------
    ws = wb.create_sheet(T_PER)
    _title(ws, "2. Periods and breaks",
           "List rows in time order. 24-hour times (HH:MM). Put \"No\" in the last column when a class "
           "must not run straight on into the next period, e.g. because a long doubt session comes between.", 6)
    _header(ws, ["Type", "ID / name", "Start", "End", "Class may continue into next period?", "Notes"],
            [12, 18, 10, 10, 20, 40])
    data = []
    if raw:
        no_cross = {tuple(p)[0] for p in raw.get("rules", {}).get("non_consecutive_period_pairs", [])}
        brk = {b["after"]: b["label"] for b in raw.get("breaks", [])}
        for p in raw["periods"]:
            data.append(["Period", p["id"], p["start"], p["end"], "No" if p["id"] in no_cross else "Yes"])
            if p["id"] in brk:
                label = brk[p["id"]]
                a, b = _parse_label_times(label)
                name = re.split(r"\s{2,}|\d", label)[0].strip().title() or "Break"
                data.append(["Break", name, a, b, "", ""])
    _rows(ws, data, 6, examples=[("Period", "P1", "09:00", "10:00", "Yes"),
                                  ("Break", "Lunch", "13:00", "13:30")] if examples else ())
    _list(ws, '"Period,Break"', "A5:A80")
    _list(ws, '"Yes,No"', "E5:E80")

    # 3 Subjects ----------------------------------------------------------
    ws = wb.create_sheet(T_SUBJ)
    _title(ws, "3. Subjects", "Colour: a name such as light blue, or a hex code such as ADD8E6. "
           "Blank = picked for you.", 4)
    _header(ws, ["Subject", "Short form", "Colour", "Notes"], [20, 12, 16, 40])
    data = [[k, v.get("abbr", k[:3]), v.get("color", "")] for k, v in raw.get("subjects", {}).items()]
    _rows(ws, data, 4, blank=12, examples=[("Physics", "Phy", "light blue")] if examples else ())

    # 4 Slots -------------------------------------------------------------
    ws = wb.create_sheet(T_SLOT)
    _title(ws, "4. Teacher working slots (shifts)",
           "Optional. Name each shift here, then give a teacher a shift on tab 5 to keep all their classes "
           "inside it. Teachers with \"Any\" can be used at any time.", 4)
    _header(ws, ["Slot", "Start", "End", "Notes"], [14, 10, 10, 40])
    windows = []
    for tr in raw.get("teacher_rules", {}).values():
        if tr.get("window") and list(tr["window"]) not in windows:
            windows.append(list(tr["window"]))
    slot_name = {tuple(w): f"Slot {i + 1}" for i, w in enumerate(windows)}
    _rows(ws, [[slot_name[tuple(w)], w[0], w[1]] for w in windows], 4, blank=8,
          examples=[("Slot 1", "07:30", "15:30")] if examples else ())

    # 5 Teachers ----------------------------------------------------------
    ws = wb.create_sheet(T_TEACH)
    _title(ws, "5. Teachers", "One row per teacher. The code is what the timetable shows. "
           "Name is optional and never printed.", 8)
    _header(ws, ["Code", "Subject", "Stream", "Name (optional, never printed)", "Working slot",
                 "Days NOT available", "Max classes per day (blank = tab 9)", "Notes"],
            [9, 14, 10, 26, 13, 20, 16, 34])
    data = []
    for c, subj in raw.get("teachers", {}).items():
        tr = raw.get("teacher_rules", {}).get(c, {})
        data.append([c, subj, "", "", slot_name[tuple(tr["window"])] if tr.get("window") else "Any",
                     ", ".join(tr.get("days_off", [])), tr.get("max_classes")])
    _rows(ws, data, 8, blank=60, examples=[("CHE1", "Chemistry", "Medical", "", "Slot 2", "Sat", 3)] if examples else ())
    _list(ws, '"Any,Slot 1,Slot 2,Slot 3"', "E5:E200")

    # 6 Rooms -------------------------------------------------------------
    ws = wb.create_sheet(T_ROOM)
    _title(ws, "6. Classrooms", "One row per room. Seats = how many students it holds. "
           "List periods when the room is used by someone else.", 4)
    _header(ws, ["Room name", "Seats", "Periods NOT available", "Notes"], [18, 8, 24, 40])
    data = [[r["id"], r["capacity"], ", ".join(r.get("blocked", {}) or [])] for r in raw.get("rooms", [])]
    _rows(ws, data, 4, blank=40, examples=[("Room 101", 60, "P2")] if examples else ())

    # 7 Batch types -------------------------------------------------------
    ws = wb.create_sheet(T_TYPE)
    _title(ws, "7. Batch types", "Rules shared by all batches of one type, for example 11th, 12th, "
           "repeaters. Column order = order of the types in the timetable.", 6)
    _header(ws, ["Type code", "Full name", "Classes per day", "Days per week", "Column order", "Notes"],
            [10, 34, 10, 10, 10, 30])
    data = [[g["name"], g.get("title", g["name"]), g["classes_per_day"], g["days_per_week"], i + 1]
            for i, g in enumerate(raw.get("groups", []))]
    _rows(ws, data, 6, blank=8, examples=[("RPT", "Repeaters", 3, 5, 1)] if examples else ())

    # 8 Batches -----------------------------------------------------------
    ws = wb.create_sheet(T_BATCH)
    subjects = list(raw.get("subjects", {})) or ["Physics", "Chemistry", "Biology", "Mathematics"]
    cols = ["Batch ID", "Type", "Students", "Start period", "Preferred room", "Days NOT available"] \
        + subjects + ["Notes"]
    _title(ws, "8. Batches", "One row per batch. Under each subject put the code of the teacher who "
           "teaches it to this batch (blank if the batch doesn't study it). Subject columns must match "
           "tab 3; add a column for any extra subject.", len(cols))
    _header(ws, cols, [10, 8, 9, 10, 16, 16] + [11] * len(subjects) + [30])
    data = []
    teachers = raw.get("teachers", {})
    for b in raw.get("batches", []):
        by_subj = {}
        for t in b["teachers"]:
            by_subj.setdefault(teachers[t], []).append(t)
        data.append([b["id"], b["group"], b.get("strength"), b["start"], b.get("room"),
                     ", ".join(b.get("days_off", []))]
                    + [", ".join(by_subj.get(s, [])) for s in subjects])
    _rows(ws, data, len(cols), blank=60,
          examples=[("XII-A", "XII", 58, "P1", "Room 101", "", "PHY1", "CHE1", "BIO1")] if examples else ())

    # 9 Rules -------------------------------------------------------------
    ws = wb.create_sheet(T_RULE)
    _title(ws, "9. Rules", "Change the yellow answers where your institute differs. "
           "The rules listed below the table are always applied.", 4)
    _header(ws, ["#", "Rule", "Answer", "Help"], [5, 44, 16, 56])
    rules = raw.get("rules", {})
    ans = [rules.get("max_classes_per_teacher_per_day", 4), rules.get("max_working_hours_per_day", 9),
           rules.get("max_rooms", ""), ", ".join(rules.get("pending_teachers", []))] if raw else \
        [q[1] for q in RULE_Q]
    _qa(ws, RULE_Q, ans)
    r = DATA_ROW + len(RULE_Q) + 1
    ws.cell(r, 2, "Always applied").font = Font(bold=True)
    for i, t in enumerate(ALWAYS, 1):
        ws.cell(r + i, 2, t).alignment = Alignment(wrap_text=True)
        ws.merge_cells(start_row=r + i, start_column=2, end_row=r + i, end_column=4)

    # 10 Special needs ----------------------------------------------------
    ws = wb.create_sheet(T_SPEC)
    _title(ws, "10. Special needs not covered elsewhere",
           "One need per row. These are not applied automatically: they are listed in the build report "
           "so they can be handled by hand or added to the builder later.", 7)
    _header(ws, ["#", "Need (in plain words)", "Applies to", "Which ones?", "Hard or soft?", "Priority", "Notes"],
            [5, 48, 16, 18, 11, 10, 30])
    _rows(ws, [], 7, blank=40, examples=[
        (1, "Practicals must be in a lab", "Room", "Lab 1", "Hard", "High"),
        (2, "Sunday morning is a weekly test, no classes before 12:00", "Day", "Sun", "Hard", "High"),
        (3, "Two batches share one lecture in the hall", "Batch", "XI-A, XI-B", "Soft", "Medium"),
        (4, "At least 4 Physics classes per batch per week", "Batch", "All RPT", "Hard", "High"),
    ])
    _list(ws, '"Teacher,Batch,Room,Day,Subject,Whole institute"', "C5:C60")
    _list(ws, '"Hard,Soft"', "E5:E60")
    _list(ws, '"High,Medium,Low"', "F5:F60")

    for s in wb.worksheets:
        s.sheet_view.showGridLines = False
    wb.save(path)
    return str(path)


# ---------------------------------------------------------------- reading
def _s(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip()


def _time(v, where) -> str:
    if isinstance(v, dt.datetime):
        v = v.time()
    if isinstance(v, dt.time):
        return f"{v.hour:02d}:{v.minute:02d}"
    if isinstance(v, (int, float)) and 0 <= v < 1:     # Excel fraction of a day
        mins = round(v * 24 * 60)
        return f"{mins // 60:02d}:{mins % 60:02d}"
    text = _s(v).upper().replace(".", ":")
    m = re.fullmatch(r"(\d{1,2}):(\d{2})\s*(AM|PM)?", text)
    if not m:
        raise ConfigError(f"{where}: '{_s(v)}' is not a time. Use HH:MM, for example 09:30 or 16:15")
    h, mi = int(m.group(1)), int(m.group(2))
    if m.group(3):
        h = h % 12 + (12 if m.group(3) == "PM" else 0)
    return f"{h:02d}:{mi:02d}"


def _date(v, where) -> dt.date:
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    text = _s(v)
    for fmt in ("%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y", "%Y-%m-%d", "%d %b %Y", "%d %B %Y"):
        try:
            return dt.datetime.strptime(text, fmt).date()
        except ValueError:
            pass
    raise ConfigError(f"{where}: '{text}' is not a date. Use DD-MM-YYYY, for example 04-01-2027")


def _weekday(token: str) -> str | None:
    t = token.strip()[:3].title()
    return t if t in WEEKDAYS else None


def _split(text) -> list[str]:
    return [t for t in re.split(r"[,\s/;]+", _s(text)) if t]


def _table(wb, name):
    if name not in wb.sheetnames:
        raise ConfigError(f"The questionnaire has no '{name}' tab. Start from a fresh questionnaire.")
    ws = wb[name]
    head = [_s(c.value) for c in ws[HEAD_ROW]]
    out = []
    for r in range(DATA_ROW, ws.max_row + 1):
        vals = [ws.cell(r, i + 1).value for i in range(len(head))]
        if not any(_s(v) for v in vals):
            continue
        if _s(vals[0]).lower().startswith(EXAMPLE):
            continue
        out.append((r, dict(zip(head, vals))))
    return out


def _answers(wb, name, n):
    ws = wb[name]
    return [ws.cell(DATA_ROW + i, 3).value for i in range(n)]


def _color(text, fallback):
    t = _s(text).lower().lstrip("#")
    if re.fullmatch(r"[0-9a-f]{6}", t):
        return t.upper()
    return COLOR_NAMES.get(t, fallback)


def read_questionnaire(path) -> tuple[dict, list[str]]:
    """Return (config dict, notes). Raises ConfigError naming the tab and row to fix."""
    wb = load_workbook(path, data_only=True)
    notes: list[str] = []

    # 1 Institute & week
    a = _answers(wb, T_INST, len(INST_Q))
    institute, stream, title, start, working, closed, seed = (a + [None] * 7)[:7]
    name = _s(title) or " – ".join(x for x in (_s(institute), _s(stream)) if x) or "Timetable"
    work = [_weekday(t) for t in _split(working)]
    if not _s(working) or None in work:
        raise ConfigError(f"Tab '{T_INST}', question 5: list the working days, e.g. Mon, Tue, Thu, Fri, Sat")
    closed_days, closed_dates = set(), set()
    for tok in [t.strip() for t in re.split(r"[,;]+", _s(closed)) if t.strip()]:
        if _weekday(tok):
            closed_days.add(_weekday(tok))
        else:
            closed_dates.add(_date(tok, f"Tab '{T_INST}', question 6"))
    days = []
    if _s(start):
        d0 = _date(start, f"Tab '{T_INST}', question 4")
        for i in range(7):
            d = d0 + dt.timedelta(days=i)
            wid = WEEKDAYS[d.weekday()]
            if wid in work and wid not in closed_days and d not in closed_dates:
                days.append({"id": wid, "date": d.strftime("%d %b %Y")})
            elif wid in work:
                notes.append(f"{wid} {d.strftime('%d %b %Y')} is closed, so it has no classes")
    else:
        days = [{"id": w} for w in work if w not in closed_days]
    if not days:
        raise ConfigError(f"Tab '{T_INST}': no working days are left in the week")

    # 2 Periods & breaks
    periods, breaks, no_cross, pending_break = [], [], [], []
    for r, row in _table(wb, T_PER):
        kind = _s(row.get("Type")).lower()
        pid = _s(row.get("ID / name"))
        where = f"Tab '{T_PER}', row {r}"
        if not pid:
            raise ConfigError(f"{where}: give the period or break a name")
        s, e = _time(row.get("Start"), where), _time(row.get("End"), where)
        if kind == "period":
            periods.append({"id": pid, "start": s, "end": e})
            if _s(row.get("Class may continue into next period?")).lower() == "no":
                no_cross.append(pid)
        elif kind == "break":
            pending_break.append((pid, s, e, where))
        else:
            raise ConfigError(f"{where}: Type must be Period or Break")
    if not periods:
        raise ConfigError(f"Tab '{T_PER}': add at least one period")
    ids = [p["id"] for p in periods]
    for pid, s, e, where in pending_break:
        before = [p["id"] for p in periods if to_minutes(p["start"]) < to_minutes(s)]
        if not before:
            raise ConfigError(f"{where}: a break must come after at least one period")
        breaks.append({"after": before[-1],
                       "label": f"{pid.upper()}  {fmt12(to_minutes(s))} - {fmt12(to_minutes(e))}"})
    pairs = [[p, ids[ids.index(p) + 1]] for p in no_cross if ids.index(p) + 1 < len(ids)]

    # 3 Subjects
    subjects = {}
    for i, (r, row) in enumerate(_table(wb, T_SUBJ)):
        sname = _s(row.get("Subject"))
        subjects[sname] = {"abbr": _s(row.get("Short form")) or sname[:4],
                           "color": _color(row.get("Colour"), SUBJECT_PALETTE[i % len(SUBJECT_PALETTE)])}
    if not subjects:
        raise ConfigError(f"Tab '{T_SUBJ}': add at least one subject")

    # 4 Slots
    slots = {}
    for r, row in _table(wb, T_SLOT):
        where = f"Tab '{T_SLOT}', row {r}"
        slots[_s(row.get("Slot")).lower()] = [_time(row.get("Start"), where), _time(row.get("End"), where)]

    # 5 Teachers
    day_ids = {d["id"] for d in days}
    teachers, teacher_rules = {}, {}
    for r, row in _table(wb, T_TEACH):
        where = f"Tab '{T_TEACH}', row {r}"
        code, subj = _s(row.get("Code")), _s(row.get("Subject"))
        if subj not in subjects:
            raise ConfigError(f"{where}: subject '{subj}' for {code} is not on tab 3")
        if code in teachers:
            raise ConfigError(f"{where}: teacher code {code} appears twice")
        teachers[code] = subj
        rule = {}
        slot = _s(row.get("Working slot"))
        if slot and slot.lower() != "any":
            if slot.lower() not in slots:
                raise ConfigError(f"{where}: working slot '{slot}' is not on tab 4")
            rule["window"] = slots[slot.lower()]
        off = [_weekday(t) for t in _split(row.get("Days NOT available"))]
        if None in off:
            raise ConfigError(f"{where}: days not available must be day names, e.g. Sat, Sun")
        if off:
            rule["days_off"] = [d for d in off if d in day_ids]
        cap = _s(row.get("Max classes per day (blank = tab 9)"))
        if cap:
            rule["max_classes"] = int(cap)
        if rule:
            teacher_rules[code] = rule

    # 6 Rooms
    rooms = []
    for r, row in _table(wb, T_ROOM):
        where = f"Tab '{T_ROOM}', row {r}"
        seats = _s(row.get("Seats"))
        if not seats.isdigit():
            raise ConfigError(f"{where}: Seats must be a whole number")
        blocked = [t for t in _split(row.get("Periods NOT available")) if t in ids]
        rooms.append({"id": _s(row.get("Room name")), "capacity": int(seats),
                      "blocked": {p: "not available" for p in blocked}})

    # 7 Batch types
    groups = []
    for i, (r, row) in enumerate(_table(wb, T_TYPE)):
        where = f"Tab '{T_TYPE}', row {r}"
        try:
            cpd, dpw = int(_s(row.get("Classes per day"))), int(_s(row.get("Days per week")))
        except ValueError:
            raise ConfigError(f"{where}: classes per day and days per week must be whole numbers") from None
        order = _s(row.get("Column order"))
        groups.append((int(order) if order.isdigit() else 100 + i,
                       {"name": _s(row.get("Type code")), "title": _s(row.get("Full name")) or _s(row.get("Type code")),
                        "color": GROUP_PALETTE[i % len(GROUP_PALETTE)],
                        "classes_per_day": cpd, "days_per_week": dpw}))
    groups = [g for _, g in sorted(groups, key=lambda x: x[0])]
    group_names = {g["name"] for g in groups}

    # 8 Batches
    batches = []
    room_ids = {r_["id"] for r_ in rooms}
    for r, row in _table(wb, T_BATCH):
        where = f"Tab '{T_BATCH}', row {r}"
        bid, gname = _s(row.get("Batch ID")), _s(row.get("Type"))
        if gname not in group_names:
            raise ConfigError(f"{where}: batch type '{gname}' for {bid} is not on tab 7")
        start_p = _s(row.get("Start period"))
        if start_p not in ids:
            raise ConfigError(f"{where}: start period '{start_p}' for {bid} is not on tab 2")
        codes = []
        for subj in subjects:
            for code in _split(row.get(subj)):
                if code not in teachers:
                    raise ConfigError(f"{where}: teacher '{code}' ({subj}, {bid}) is not on tab 5")
                if teachers[code] != subj:
                    raise ConfigError(f"{where}: {code} teaches {teachers[code]}, not {subj}")
                codes.append(code)
        extra = [h for h in row if h and h not in subjects and h not in (
            "Batch ID", "Type", "Students", "Start period", "Preferred room", "Days NOT available", "Notes")
            and _s(row.get(h))]
        for h in extra:
            notes.append(f"{bid}: column '{h}' is not a subject on tab 3, so it was ignored")
        if not codes:
            raise ConfigError(f"{where}: {bid} has no teachers. Put a teacher code under each subject")
        b = {"id": bid, "group": gname, "start": start_p, "teachers": codes}
        students = _s(row.get("Students"))
        if students:
            if not students.isdigit():
                raise ConfigError(f"{where}: Students must be a whole number")
            b["strength"] = int(students)
        else:
            notes.append(f"{bid}: no student count, so it gets the biggest free room")
        room = _s(row.get("Preferred room"))
        if room:
            if room not in room_ids:
                raise ConfigError(f"{where}: preferred room '{room}' is not on tab 6")
            b["room"] = room
        off = [_weekday(t) for t in _split(row.get("Days NOT available"))]
        if None in off:
            raise ConfigError(f"{where}: days not available must be day names, e.g. Sun")
        if off:
            b["days_off"] = [d for d in off if d in day_ids]
        batches.append(b)
    if not batches:
        raise ConfigError(f"Tab '{T_BATCH}': add at least one batch")

    # 9 Rules
    a = _answers(wb, T_RULE, len(RULE_Q))
    rules = {"max_classes_per_teacher_per_day": int(_s(a[0]) or 4),
             "max_working_hours_per_day": float(_s(a[1]) or 9),
             "non_consecutive_period_pairs": pairs,
             "pending_teachers": [t for t in _split(a[3]) if t in teachers]}
    if _s(a[2]):
        rules["max_rooms"] = int(_s(a[2]))
    elif rooms:
        rules["max_rooms"] = len(rooms)

    # 10 Special needs
    for r, row in _table(wb, T_SPEC):
        need = _s(row.get("Need (in plain words)"))
        if need:
            notes.append(f"Special need not applied automatically: {need}")

    raw = {"name": name, "seed": int(_s(seed) or 1), "days": days, "periods": periods, "breaks": breaks,
           "rules": rules, "subjects": subjects, "teachers": teachers, "groups": groups, "batches": batches}
    if teacher_rules:
        raw["teacher_rules"] = teacher_rules
    if rooms:
        raw["rooms"] = rooms
    return raw, notes
