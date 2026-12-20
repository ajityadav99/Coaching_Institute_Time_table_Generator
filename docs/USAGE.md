# Usage

## Commands

```bash
timetable-builder questionnaire       --out Timetable_Questionnaire.xlsx [--from-config cfg.json] [--force]
timetable-builder from-questionnaire  --input Timetable_Questionnaire.xlsx --out output [--open]
timetable-builder init          --out my_timetable.json [--force]
timetable-builder check-config  --config my_timetable.json
timetable-builder generate      --config my_timetable.json --out output
                                [--formats xlsx,html,json] [--seed 7] [--name my_week]
```

| Command | What it does |
|---|---|
| `questionnaire` | Writes the questionnaire workbook, blank or pre-filled from a config |
| `from-questionnaire` | Reads a filled questionnaire, writes the config it produced, and builds the timetable. `--open` opens the web page. This is what `Build_Timetable.bat` / `build_timetable.command` run |
| `init` | Writes a small, editable starter config |
| `check-config` | Validates the config only (unknown teachers, impossible period runs, duplicate ids) |
| `generate` | Schedules, validates, and writes the chosen formats. `--open` opens the web page. Exit code is 0 on success, 1 if a hard rule is broken, 2 for a bad config |

## Typical workflow

1. `init` to get a starter file, or copy `configs/session_26_27_som.json`.
2. Edit the file: your days, periods, subjects, teachers, groups and batches. See [CONFIG_REFERENCE.md](CONFIG_REFERENCE.md).
3. `check-config` until it prints `config OK`.
4. `generate`. Read the scheduling notes printed at the end.
5. Open the HTML to review, or import the Excel file into Google Sheets.
6. Change the `seed` (or pass `--seed`) to get a different but still valid arrangement, and keep the one you prefer.

## Outputs

| File | Contents |
|---|---|
| `<name>.xlsx` | A Summary sheet (teacher load per day and week, classes per batch) and one sheet per day, colour-coded by subject, with break banners |
| `<name>.html` | One self-contained file. Day tabs, weekly summary tab, filter by teacher or subject, scheduling notes at the top. Works offline |
| `<name>.json` | The full result as data, for your own tools |

### Importing the Excel file into Google Sheets

Google Sheets > File > Import > Upload > choose the `.xlsx` > Import location: Create new spreadsheet.

### Sharing the HTML

The HTML needs no server. Email it, put it on a shared drive, or host it with GitHub Pages, Netlify or any static host. It contains teacher codes only.

## Reading the scheduling notes

`generate` prints notes such as the ones below. The same notes are on the **Scheduling notes** tab of the web page and the **Scheduling notes** sheet of the spreadsheet, kept apart from the timetable itself.

```
Mon RM06 P2: left blank, no valid teacher
Mon RM05: skipped, no free room in its periods
Tue RM02: skipped, not enough free teachers
```

| Note | Meaning | What to change |
|---|---|---|
| `left blank, no valid teacher` | Every teacher mapped to that batch is already busy, at their daily cap, or would exceed the working-hours limit in that period | Add a teacher to the batch, move the batch's `start`, or raise the cap if policy allows |
| `skipped, no free room` / `no free room with N+ seats` | Every room big enough for the batch is taken in its periods, or `max_rooms` is reached. The batch runs on another day instead | Add or free a big enough room, raise `max_rooms`, or move a batch's start period |
| `skipped, not enough free teachers` | More than half the batch's periods could not be filled, so the day was dropped and retried the next day | Same as the first row; the shared teacher is usually the bottleneck |

A skipped day is not counted towards the batch's weekly days, so the engine tries again on the next working day. If a batch ends the week below its target, one of the above is the reason.

### Finding the bottleneck

Count how many batches share a period and a teacher. In the 26-27 config, 19 batches occupy P3 against 18 rooms, and teachers such as B5 and C3 are mapped to 7 or 8 batches that all start in P3. Those two facts explain most of the blanks and skipped days.

## Re-running safely

Output is deterministic for a given config and seed, so you can regenerate whenever the config changes without surprises. Keep configs in version control: the diff of a config is the diff of your timetable rules.
