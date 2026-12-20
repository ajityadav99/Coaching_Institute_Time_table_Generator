# Timetable Builder: notes for Claude Code

Config-driven timetable generator (Python 3.10+). Engine and CLI live in `src/timetable_builder/`.

## Commands
- Install: `pip install -e ".[dev]"`
- Tests: `pytest`
- Generate: `timetable-builder generate --config configs/session_26_27_som.json --out output`

## Rules
- This repo is public. Use teacher codes only (P1, C3, B2, Z6...). Never commit teacher names,
  staff IDs, or the source parameters document (.docx).
- Generated files go in `output/`, which is git-ignored. Don't commit them.
- Main real config: `configs/session_26_27_som.json`. `configs/example_small_school.json` is the
  demo used by CI; `src/timetable_builder/templates/example_config.json` is what `init` copies,
  so keep the two examples in sync.
- Run `pytest` before committing.
