# Adapting it to your organisation

The engine knows nothing about medicine or coaching. Everything specific lives in the config, so adapting it means describing your own structure.

## Mapping your structure to the config

| In your organisation | In the config |
|---|---|
| Working days | `days` (omit the weekly off day) |
| Class timings, including breaks | `periods`, `breaks`, `non_consecutive_period_pairs` |
| Classes, sections, batches, cohorts | `batches` |
| Stream, year, programme or course type | `groups` (shared classes per day and days per week) |
| Subjects or departments | `subjects` |
| Staff | `teachers` (codes only) |
| Which staff teach which batch | `batches[].teachers` |
| Classroom count | `rules.max_rooms` |
| Staff workload policy | `rules.max_classes_per_teacher_per_day`, `rules.max_working_hours_per_day` |

## Common setups

### Coaching institute with several streams

One group per stream (for example NEET repeaters, 12th, 11th), each with its own `classes_per_day` and `days_per_week`. Give each batch the `start` period of its shift. See `configs/session_26_27_som.json`.

### School

One group per grade band. Use `classes_per_day` equal to the periods per day, one start at the first period, and as many days as the school week has. Put a lunch `break` and mark it in `non_consecutive_period_pairs` if lunch splits the day. See `configs/example_small_school.json`.

### College or university department

One group per year. Use one teacher per course in `batches[].teachers`; each course is a "subject" so the same course is not repeated within a day.

### Several branches or campuses

Keep one config per branch in a `configs/` folder, for example `configs/branch_north.json`. Each branch has its own rooms and teachers, so they are scheduled independently.

## Rolling out across an organisation

1. **One owner, one repo.** The academic coordinator owns the configs. Everyone else reads outputs.
2. **Configs are the source of truth.** Change the config, regenerate, review. Do not hand-edit the Excel output, or the next regeneration will overwrite the edit.
3. **Review the scheduling notes** every time. They list exactly which classes could not be filled and why.
4. **Publish the HTML** to staff on a static host (GitHub Pages, Netlify, an intranet folder) or share the Excel file. Both carry teacher codes only.
5. **Keep personal data out of the repo.** Names, employee IDs and phone numbers belong in a private sheet that maps code to person.
6. **Use a branch per term or session**, for example `session-26-27`, so the previous timetable stays reproducible.

## Hosting the HTML output

The generated page is a single static file.

- **GitHub Pages:** put the file in a `docs/` folder or a `gh-pages` branch, then Settings > Pages > choose the branch and folder.
- **Netlify:** drag the file onto netlify.com/drop.
- **Any web host with FTP or cPanel:** upload to `public_html`.
- **Intranet:** copy to a shared folder staff can open in a browser.

## Automating regeneration

A GitHub Actions workflow can regenerate and publish the files on every config change. Start from `.github/workflows/ci.yml` and add a step:

```yaml
- run: timetable-builder generate --config configs/session_26_27_som.json --out site
```

then upload `site/` as a Pages artifact.

## What it does not do yet

- Labs or room types (any room can host any batch that fits).
- Weekly subject quotas (e.g. "at least 4 Physics classes a week") and merged batches.
- Exam weeks, substitutions and one-off changes beyond closing a whole day.

Per-teacher shifts, days off and class caps, named rooms with seat checks, batch days off and closed days are supported. Anything else can be written on the questionnaire's **Special needs** tab; it is listed in the build report so nothing is silently dropped.

These are the natural next extensions; the config format leaves room to add them.
