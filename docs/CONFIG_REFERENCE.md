# Config reference

A config is one JSON file. Every key below is required unless marked optional.

```json
{
  "name": "My Institute - Weekly Timetable",
  "seed": 1,
  "days":    [{"id": "Mon"}, {"id": "Tue", "date": "24 Mar"}],
  "periods": [{"id": "P1", "start": "09:00", "end": "10:00"}],
  "breaks":  [{"after": "P3", "label": "LUNCH 12:20 - 13:30"}],
  "rules":   { "...": "see below" },
  "subjects": { "Maths": {"abbr": "Mat", "color": "ADD8E6"} },
  "teachers": { "M1": "Maths" },
  "groups":  [{"name": "JR", "title": "Junior", "color": "1A5276",
               "classes_per_day": 2, "days_per_week": 5}],
  "batches": [{"id": "JR-A", "group": "JR", "start": "P1", "teachers": ["M1", "S1"]}]
}
```

## Top level

| Key | Type | Notes |
|---|---|---|
| `name` | string | Shown in the HTML title and Excel headings |
| `seed` | integer, optional | Changes the arrangement; same seed gives the same result. Default 1 |
| `days` | list | Working days in order. Leave out weekly off days. `id` required, `date` optional |
| `periods` | list | In time order. `id`, `start`, `end` (24-hour `HH:MM`) |
| `breaks` | list, optional | `after` = period id, `label` = banner text shown under that period |
| `rules` | object, optional | See below |
| `subjects` | object | Name to `{abbr, color}`. `color` is a hex code without `#` |
| `teachers` | object | Teacher code to subject name. Subject must exist in `subjects` |
| `groups` | list | Batch families with shared rules |
| `batches` | list | Individual batches |

## rules

| Key | Default | Meaning |
|---|---|---|
| `max_classes_per_teacher_per_day` | 4 | Hard cap |
| `max_working_hours_per_day` | 9 | Hard cap on the span from a teacher's first class start to last class end that day |
| `max_rooms` | unlimited | Maximum batches running in the same period |
| `non_consecutive_period_pairs` | none | Pairs like `["P5","P6"]` that are adjacent in the list but separated by a long gap (doubt session, lunch). A batch's run of classes cannot cross such a pair |
| `pending_teachers` | none | Codes that exist but must not be scheduled yet, for example a teacher whose details are still being confirmed. Their slots are left blank |

## groups

| Key | Meaning |
|---|---|
| `name` | Short id used by batches, for example `OR` |
| `title` | Column heading shown in outputs (optional, defaults to `name`) |
| `color` | Hex heading colour without `#` (optional) |
| `classes_per_day` | Classes per scheduled day for every batch in the group |
| `days_per_week` | Maximum days per week the batch has classes |

Column order in every output follows the order of `groups`, then the order of `batches` inside each group.

## batches

| Key | Meaning |
|---|---|
| `id` | Unique batch name |
| `group` | Must match a group `name` |
| `start` | First period of the batch's daily run. The run is `classes_per_day` consecutive periods from here |
| `teachers` | Codes allowed to teach this batch. One per subject normally. Only these codes are ever assigned to it |

A batch's periods are fixed by `start` and `classes_per_day`. The engine never moves a batch to a different time. To change a batch's time, change its `start`.

## Validation errors you may see

| Message | Cause |
|---|---|
| `Missing required key 'X'` | A required top-level key is absent |
| `Teacher T has unknown subject 'S'` | `teachers` refers to a subject not in `subjects` |
| `Batch B: unknown group / start period / teacher` | A typo in the batch entry |
| `Batch B needs N consecutive periods from P but the day structure does not allow it` | The run would run past the last period or across a `non_consecutive_period_pairs` gap |
| `Duplicate batch ids` / `Duplicate period ids` | An id appears twice |
