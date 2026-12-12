# timetable-builder

Generate weekly timetables for coaching institutes, schools and colleges from a single JSON file.
It enforces your hard rules, checks the result independently, and exports to Excel (Google Sheets compatible), a standalone interactive web page, and JSON.

Built for the SOM (School of Medicine) 26-27 session at an NEET coaching institute, then generalised so any organisation can describe its own days, periods, batches, teachers and rules in a config file.

## What it does

- Reads one JSON config: days, periods, breaks, subjects, teachers, batch groups, batches and rules.
- Assigns a teacher to every class period of every batch, using each batch's own teacher list only.
- Enforces these hard rules, then re-checks them with a separate validator:
  - a teacher is never in two batches at the same time
  - no teacher or subject repeats within a batch on the same day
  - maximum classes per teacher per day (default 4) and maximum working span per day (default 9 hours)
  - maximum rooms in use at the same time
  - classes per day and days per week for each batch group
  - each batch only uses its own fixed run of consecutive periods
  - nothing is scheduled in breaks, lunch or doubt sessions
- Leaves a period blank instead of inventing an assignment when no valid teacher exists.
- Spreads load across teachers and avoids back-to-back classes for a teacher where it can.
- Is deterministic: the same config and seed always give the same timetable.

## Quick start

```bash
git clone <this-repo-url>
cd timetable-builder
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e .

timetable-builder generate --config configs/session_26_27_som.json --out output
```

Open `output/session_26_27_som.html` in a browser, or import `output/session_26_27_som.xlsx` into Google Sheets (File > Import > Upload).

To start your own timetable:

```bash
timetable-builder init --out my_timetable.json     # writes an editable starter config
timetable-builder check-config --config my_timetable.json
timetable-builder generate --config my_timetable.json --out output
```

Full instructions: [docs/INSTALL.md](docs/INSTALL.md), [docs/USAGE.md](docs/USAGE.md), [docs/CONFIG_REFERENCE.md](docs/CONFIG_REFERENCE.md), [docs/ORGANISATIONS.md](docs/ORGANISATIONS.md).

## Included configs

| File | Purpose |
|---|---|
| `configs/session_26_27_som.json` | SOM session 26-27: 26 batches (OR, TR, RM), 7 periods, 6 working days |
| `configs/example_small_school.json` | Small generic school: 4 batches, 6 teachers, 5 periods. Good to learn the format |

## Known limits

- It is a heuristic, not a proof of optimality. If your constraints cannot all be satisfied, the engine skips a batch for that day or leaves a period blank and reports it. It never breaks a hard rule to fill a gap.
- Capacity problems in the input are reported, not fixed. For the 26-27 config, 19 batches are fixed to start in or run through P3 while the room limit is 18, so at least one batch is dropped from P3 every day. Either raise `max_rooms`, move a batch's `start`, or accept the skipped class. See [docs/USAGE.md](docs/USAGE.md#reading-the-scheduling-notes).
- Teacher slot preferences (for example "this teacher works the 09:00 slot only") are not modelled yet. Only the daily class cap and the working-hours span are enforced.
- It builds one repeating week. It does not handle exam weeks, holidays or substitutions.

## Privacy

Configs and outputs use teacher codes only (P2, C3, B5, ...). Keep the mapping from codes to real names, employee IDs and contact details outside the repository.

## Development

```bash
pip install -e ".[dev]"
pytest
```

CI runs the tests on Python 3.10, 3.11 and 3.12 for every push and pull request.

## Licence

MIT. See [LICENSE](LICENSE).
