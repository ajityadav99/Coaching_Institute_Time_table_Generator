# Universal Timetable Builder

Build a rule-checked weekly timetable for a coaching institute, school or college. Fill in one questionnaire (in Excel or Google Sheets), double-click **Build Timetable**, and get:

- an **interactive web page** with day tabs, teacher and subject filters, rooms and seats, and a weekly summary
- a **spreadsheet** that opens in Excel or imports into Google Sheets
- a **scheduling notes** tab that lists anything the builder couldn't fit, kept apart from the timetable

It never breaks a hard rule to fill a gap. If no valid teacher or room exists for a class, the class is left blank and explained in the notes.

![Tour of the generated timetable](docs/images/web_tour.gif)

## Contents

1. [What you need](#1-what-you-need)
2. [Set up (one time)](#2-set-up-one-time)
3. [Build a timetable in one click](#3-build-a-timetable-in-one-click)
4. [Filling in the questionnaire, tab by tab](#4-filling-in-the-questionnaire-tab-by-tab)
5. [Reading your timetable](#5-reading-your-timetable)
6. [Use case scenarios](#6-use-case-scenarios)
7. [Command line use (for power users)](#7-command-line-use-for-power-users)
8. [Troubleshooting](#8-troubleshooting)
9. [Rules the builder applies, and known limits](#9-rules-the-builder-applies-and-known-limits)
10. [What's in this repository](#10-whats-in-this-repository)

---

## 1. What you need

| | |
|---|---|
| A computer | Windows 10/11, macOS or Linux |
| Python 3.10 or newer | Free from [python.org/downloads](https://www.python.org/downloads/). On Windows, tick **"Add python.exe to PATH"** during install |
| Internet | Only the first time, to install the builder's one dependency |
| Your institute's details | Teachers and their subjects, batches and their teachers, rooms and seats, period timings. The questionnaire walks you through it |

## 2. Set up (one time)

**Step 1. Install Python.** Download it from [python.org/downloads](https://www.python.org/downloads/) and run the installer. On Windows, tick **Add python.exe to PATH** on the first screen.

**Step 2. Download the Timetable Builder.**

- Easiest: on this GitHub page click the green **Code** button, then **Download ZIP**, and unzip it somewhere easy such as your Desktop or Documents.
- Or, with Git:

  ```bash
  git clone https://github.com/ajityadav99/Coaching_Institute_Time_table_Generator.git
  ```

**Step 3. Run it once.** Double-click **`Build_Timetable.bat`** (Windows) or **`build_timetable.command`** (Mac). The first run sets itself up, which takes a minute and needs internet. Every run after that is offline and takes a few seconds.

> **Mac:** the first time, right-click `build_timetable.command` and choose **Open**, then confirm, because macOS asks before running downloaded files.
>
> **Linux:** run `./build_timetable.command` in a terminal.

If you prefer the terminal, this is what the setup does:

![Setting up from the terminal](docs/images/setup.png)

## 3. Build a timetable in one click

![Questionnaire to timetable in one click](docs/images/one_click.gif)

1. Open **`Timetable_Questionnaire.xlsx`** (in the folder you downloaded) in Excel, LibreOffice or Google Sheets.
2. Fill in tabs 1 to 9, and tab 10 for anything special. Grey rows that start with **"e.g."** are examples and are ignored.
3. Save it as `Timetable_Questionnaire.xlsx` in the same folder.
   *Google Sheets: File > Download > Microsoft Excel (.xlsx), then move the file into the folder.*
4. Double-click **`Build_Timetable.bat`** (Windows) or **`build_timetable.command`** (Mac).
5. The timetable opens in your browser. The spreadsheet version and the config it was built from are in the **`output`** folder.

![What the build window shows](docs/images/one_click_run.png)

Want to keep several questionnaires (one per branch or per week)? Drag any filled `.xlsx` onto `Build_Timetable.bat` and it builds from that file instead.

If something in the questionnaire is missing or wrong, the window names the **tab and row** to fix, for example:

```
Please fix the questionnaire: Tab '8 Batches', row 9: teacher 'CHE9' (Chemistry, RPT-3) is not on tab 5
```

A complete, filled example for a made-up institute, **Greenfield Academy** (10 batches across Class 11, Class 12 and repeaters, 10 teachers, 7 rooms), is in [`examples/Demo_Greenfield_Academy_Questionnaire.xlsx`](examples/Demo_Greenfield_Academy_Questionnaire.xlsx). Copy it over `Timetable_Questionnaire.xlsx` and double-click Build Timetable to see the whole flow working before you enter your own data. All screenshots and GIFs in this guide come from that demo.

## 4. Filling in the questionnaire, tab by tab

![Start here tab](docs/images/q_start.png)

| Tab | What to enter | Required? |
|---|---|---|
| **1 Institute & week** | Name, title, the week's start date, working days, closed days or holidays, and an arrangement number | Yes |
| **2 Periods & breaks** | Each period's start and end time in order, and breaks such as lunch or a doubt session. Mark "No" where a class must not run straight on into the next period | Yes |
| **3 Subjects** | Subject names, short forms and colours | Yes |
| **4 Working slots** | Teacher shifts, e.g. Slot 1 07:30–15:30. Skip it if teachers can work any time | Optional |
| **5 Teachers** | Code (P1, C2…), subject, and optionally a fixed shift, days not available and a personal class limit. Names are optional and never printed | Yes |
| **6 Rooms** | Room name, seats, and periods when someone else uses the room | If rooms are limited |
| **7 Batch types** | 11th, 12th, repeaters, foundation or anything else: classes per day, days per week, column order | Yes |
| **8 Batches** | Each batch's type, number of students, start period, preferred room, days off, and the teacher code for each subject | Yes |
| **9 Rules** | Max classes per teacher per day, max working hours, max rooms in use at once, teachers whose details are pending | Yes (defaults filled in) |
| **10 Special needs** | Anything not covered above, such as labs, merged lectures or weekly subject quotas. Listed in the build report for manual handling | Optional |

**Tab 1: institute and week.** With a start date the tabs and sheets carry real dates, and closed days are dropped. Leave the date blank for a reusable weekly template.

![Institute and week](docs/images/q_inst.png)

**Tab 6: rooms.** Seats are used to sit every batch in a room big enough for it.

![Rooms](docs/images/q_rooms.png)

**Tab 8: batches.** Put a teacher code under each subject the batch studies. The builder only ever assigns those teachers to that batch.

![Batches](docs/images/q_batches.png)

**Tab 10: special needs.** Write anything else in plain words. Nothing here is silently dropped: each row is listed in the build report.

![Special needs](docs/images/q_special.png)

## 5. Reading your timetable

### The web page

Each working day has its own tab. The **Room** row under the batch names shows the room, its seats and the seats the batch needs. Coloured cells show the teacher code and subject. A grey dash means the batch has no class that day, and an empty cream cell means no valid teacher could be found.

![A day of the timetable](docs/images/web_day.png)

Choose a **teacher** (or a subject) at the top to highlight every class they teach that day:

![Filtering by teacher](docs/images/web_filter.png)

**Weekly summary** shows classes per teacher per day and classes per batch per day:

![Weekly summary](docs/images/web_summary.png)

**Scheduling notes** lists every blank class and every day a batch was moved, with the reason:

![Scheduling notes](docs/images/web_notes.png)

The web page is a single file. You can email it, put it on a shared drive, or host it on any website or GitHub Pages; it needs no server.

### The spreadsheet

One sheet per day, a Summary sheet and a Scheduling notes sheet, with the same colours as the web page.

![A day in the spreadsheet](docs/images/sheet_day.png)

To use it in **Google Sheets**: open [sheets.google.com](https://sheets.google.com), then **File > Import > Upload**, choose the `.xlsx` from the `output` folder, and pick **Replace spreadsheet** or **Insert new sheet(s)**.

## 6. Use case scenarios

| Situation | What to do |
|---|---|
| **A new institute, starting from scratch** | Fill the whole questionnaire, double-click Build Timetable. Start with only a few batches to check that the periods and rules look right, then add the rest |
| **Next week's timetable** | Change the week start date on tab 1 (and any holidays), save, double-click. Everything else is reused |
| **A holiday inside the week** | Tab 1, question 6: enter the date (e.g. `26-01-2027`) or the day name. That day gets no classes and batches use their other days |
| **A teacher is on leave or only works some days** | Tab 5: put the days in *Days NOT available*. Their classes move to other teachers of the same batch where possible, otherwise they're left blank and noted |
| **A teacher only works one shift** | Define the shift on tab 4, then choose it in *Working slot* on tab 5 |
| **A new teacher whose details aren't final** | Add them on tab 5 and list their code under *Teachers whose details are pending* on tab 9. Their classes stay blank until you remove them from that list |
| **A batch grew and no longer fits its room** | Update *Students* on tab 8. The builder moves it to a big enough free room, or to another day if none is free, and says so in the notes |
| **A new kind of batch (e.g. foundation 8th–10th)** | Add a type on tab 7 with its classes per day and days per week, then add its batches on tab 8 |
| **A new subject (e.g. Mathematics)** | Add it on tab 3, add its teachers on tab 5, and add a column with exactly that subject name on tab 8 |
| **Several branches** | Keep one questionnaire per branch, e.g. `Kanpur.xlsx` and `Lucknow.xlsx`, and drag each onto Build_Timetable.bat |
| **You'd like a different arrangement** | Change the *Arrangement number* on tab 1. Every number gives a valid timetable; keep the one you like best. The same number always gives the same timetable |
| **Too many blank classes** | Open the Scheduling notes. Blanks usually come from one teacher shared by many batches at the same time, or too few rooms at one period. Add a teacher to the busy batches, move a batch's start period, or add a room |
| **Publishing the timetable online** | Upload the `.html` file from `output` to your website or GitHub Pages. See [docs/ORGANISATIONS.md](docs/ORGANISATIONS.md#hosting-the-html-output) |

## 7. Command line use (for power users)

Everything the questionnaire does can also be done from a terminal, and the questionnaire can be turned into a JSON config for version control.

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -e .

timetable-builder questionnaire --out my_institute.xlsx            # blank questionnaire
timetable-builder from-questionnaire --input my_institute.xlsx --out output --open
timetable-builder generate --config configs/demo_greenfield_academy.json --out output
```

![Command line run](docs/images/cli.gif)

| Command | What it does |
|---|---|
| `questionnaire` | Writes a blank questionnaire, or a pre-filled one with `--from-config cfg.json` |
| `from-questionnaire` | Builds straight from a filled questionnaire. Also writes the JSON config it produced |
| `generate` | Builds from a JSON config |
| `check-config` | Checks a JSON config without building |
| `init` | Writes a small starter JSON config |

Full details: [docs/INSTALL.md](docs/INSTALL.md), [docs/USAGE.md](docs/USAGE.md), [docs/CONFIG_REFERENCE.md](docs/CONFIG_REFERENCE.md), [docs/ORGANISATIONS.md](docs/ORGANISATIONS.md).

## 8. Troubleshooting

| Problem | Fix |
|---|---|
| "Python 3.10 or newer is needed" | Install Python from python.org. On Windows tick **Add python.exe to PATH**, then double-click again |
| The window closes too fast to read on Windows | Open the folder, click the address bar, type `cmd` and press Enter, then type `Build_Timetable.bat` and press Enter. The message stays on screen |
| Mac says the file can't be opened | Right-click `build_timetable.command` > **Open** > **Open** |
| "Can't find the questionnaire" | Save it as `Timetable_Questionnaire.xlsx` in the same folder as Build_Timetable, or drag your file onto Build_Timetable.bat |
| "Please fix the questionnaire: Tab … row …" | Go to that tab and row. Usually a typo in a teacher code, room name, period id or batch type |
| Times or dates read wrongly | Use 24-hour `HH:MM` times and `DD-MM-YYYY` dates, or format the cells as Time or Date |
| Many blank classes | See the last rows of [Use case scenarios](#6-use-case-scenarios) and the [scheduling notes guide](docs/USAGE.md#reading-the-scheduling-notes) |
| Need to start over | Delete the `.venv` folder and double-click Build_Timetable again |

## 9. Rules the builder applies, and known limits

Always applied (hard rules, re-checked by an independent validator after every build):

- A teacher is never in two batches at the same time, and only teaches the batches they're listed for.
- No teacher and no subject repeats inside one batch on the same day.
- Each batch's classes run back to back from its start period, with no gaps, and never during breaks.
- Daily class limit and working-hours limit per teacher; per-teacher shifts, days off and class limits when given.
- Classes per day and days per week for each batch type.
- Each batch sits in one room for its run, never double-booked, with at least as many seats as students.
- Nothing is invented: a class with no valid teacher is left blank and noted.

Tried where possible (soft): no back-to-back classes for a teacher, even load across teachers, keeping each batch in its preferred room.

Not yet automatic (write these on the Special needs tab): labs or room types, weekly subject quotas, merged lectures, exam weeks and substitutions. The builder is a fast heuristic, not a proof of the best possible timetable: try a few arrangement numbers if you want fewer blanks.

## 10. What's in this repository

| Path | What it is |
|---|---|
| `Timetable_Questionnaire.xlsx` | Blank questionnaire to fill in |
| `Build_Timetable.bat`, `build_timetable.command` | One-click builders for Windows and Mac/Linux |
| `examples/Demo_Greenfield_Academy_Questionnaire.xlsx` | Filled demo with made-up data: Greenfield Academy, 10 batches, 10 teachers, 7 rooms, week of 1–6 Feb 2027. Used for every screenshot in this guide |
| `examples/SOM_Jan_2027_Questionnaire.xlsx` | A larger filled example: 26 batches, 31 teacher codes, 18 rooms |
| `configs/` | JSON configs: the Greenfield Academy demo, a small generic school, and the SOM session configs |
| `src/timetable_builder/` | The engine, validator, questionnaire reader and exporters |
| `tests/` | Automated tests, run on every push by GitHub Actions |
| `docs/` | Install, usage, config reference and organisation guides |

### Privacy

The timetable, configs and examples use teacher codes only (P2, C3, B5…). Keep the mapping from codes to real names, staff IDs and contact details outside this public repository. The questionnaire's optional *Name* column is never printed and never written to the outputs.

### Development

```bash
pip install -e ".[dev]"
pytest
```

CI runs the tests on Python 3.10, 3.11 and 3.12 for every push and pull request.

### Licence

MIT. See [LICENSE](LICENSE).
