from pathlib import Path

import pytest
from openpyxl import load_workbook

from timetable_builder.config import Config, ConfigError, load_config
from timetable_builder.questionnaire import read_questionnaire, write_questionnaire
from timetable_builder.scheduler import schedule
from timetable_builder.validate import validate

CONFIGS = Path(__file__).resolve().parent.parent / "configs"


@pytest.mark.parametrize("name", ["som_2027_week1.json", "example_small_school.json", "demo_greenfield_academy.json"])
def test_round_trip_gives_the_same_timetable(tmp_path, name):
    original = load_config(CONFIGS / name)
    path = tmp_path / "q.xlsx"
    write_questionnaire(path, original.raw)
    raw, _ = read_questionnaire(path)
    rebuilt = Config(raw)
    a, b = schedule(original), schedule(rebuilt)
    assert validate(b) == []
    assert a.grid == b.grid
    assert a.rooms == b.rooms


def test_blank_questionnaire_asks_for_working_days(tmp_path):
    path = tmp_path / "blank.xlsx"
    write_questionnaire(path)
    with pytest.raises(ConfigError, match="working days"):
        read_questionnaire(path)


def test_unknown_teacher_names_tab_and_row(tmp_path):
    path = tmp_path / "q.xlsx"
    write_questionnaire(path, load_config(CONFIGS / "example_small_school.json").raw)
    wb = load_workbook(path)
    ws = wb["8 Batches"]
    head = [c.value for c in ws[4]]
    ws.cell(5, head.index("Teacher code") + 1 if "Teacher code" in head else 7, "ZZ9")
    wb.save(path)
    with pytest.raises(ConfigError, match=r"8 Batches', row 5"):
        read_questionnaire(path)


def test_teacher_slot_days_off_and_cap_are_respected(tmp_path):
    path = tmp_path / "q.xlsx"
    cfg = load_config(CONFIGS / "som_2027_week1.json")
    write_questionnaire(path, cfg.raw)
    wb = load_workbook(path)
    slots = wb["4 Working slots"]
    for col, v in enumerate(["Late", "10:30", "19:30"], 1):
        slots.cell(5, col, v)
    ws = wb["5 Teachers"]
    for r in range(5, ws.max_row + 1):
        if ws.cell(r, 1).value == "C3":
            ws.cell(r, 5, "Late")
            ws.cell(r, 6, "Mon")
            ws.cell(r, 7, 2)
    wb.save(path)
    raw, _ = read_questionnaire(path)
    result = schedule(Config(raw))
    assert validate(result) == []
    for day, periods in result.grid.items():
        used = [p for p, row in periods.items() if "C3" in row.values()]
        assert len(used) <= 2
        if day == "Mon":
            assert not used
        assert "P1" not in used and "P2" not in used
