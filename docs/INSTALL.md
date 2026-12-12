# Installation

## Requirements

- Python 3.10 or newer
- `pip`
- Any modern browser to view the HTML output; Excel or Google Sheets for the spreadsheet

The only runtime dependency is `openpyxl`.

## Option 1: install from a clone (recommended)

```bash
git clone <this-repo-url>
cd timetable-builder
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -e .
timetable-builder --version
```

`-e` keeps the install linked to the folder, so edits to the configs or code take effect immediately.

## Option 2: install straight from GitHub

```bash
pip install "git+https://github.com/<owner>/<repo>.git"
timetable-builder init --out my_timetable.json
```

With this option the bundled configs are not copied to your machine. Use `init` to get a starter file, or download the two files in `configs/` from the repository.

## Option 3: no install

```bash
pip install -r requirements.txt
PYTHONPATH=src python -m timetable_builder generate --config configs/session_26_27_som.json
```

On Windows PowerShell use `$env:PYTHONPATH="src"; python -m timetable_builder ...`.

## Check that it works

```bash
pip install -e ".[dev]"
pytest
```

All tests should pass. Then generate the sample timetable:

```bash
timetable-builder generate --config configs/example_small_school.json --out output
```

The last line should read `validation passed: all hard rules satisfied`.

## Troubleshooting

| Problem | Fix |
|---|---|
| `timetable-builder: command not found` | Activate the virtual environment, or run `python -m timetable_builder` instead |
| `Config error: ...` | The message names the exact batch, teacher or period at fault. Fix the config and run `check-config` |
| `VALIDATION FAILED` | A hard rule was broken. This should not happen; please open an issue with your config attached (codes only) |
| Excel sheet names look cut off | Excel limits sheet names to 31 characters. Keep `days[].date` short |
