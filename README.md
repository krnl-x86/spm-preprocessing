# Sequence Simplification for Pattern Mining in Moodle Logs

`spm` turns Moodle activity logs into per-student event sequences, simplifies them
in 24 different ways (the *scenarios*), mines the frequent patterns with
**PrefixSpan**, and computes metrics to compare the scenarios (support, grades,
time spans and Jaccard diversity).

It was built for a master's research on two courses (**2060** and **2065**), but it
works for any course whose CSVs follow the [input format](#input-data).

## Installation

Requires Python 3.10 or newer.

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e .            # the library and the `spm` command
```

Optional extras:

| Extra      | Installs                                  | Needed for                          |
|------------|-------------------------------------------|-------------------------------------|
| `dev`      | black, pytest                             | development and tests               |
| `viz`      | matplotlib, seaborn                       | plotting scripts in `scripts/viz/`  |
| `stats`    | scipy, statsmodels, scikit-posthocs       | `scripts/stats/`                    |
| `notebook` | notebook, nbconvert, ipykernel, matplotlib | local notebooks                     |

Example: `pip install -e ".[dev,viz]"`.

## Quick start

Put the raw CSVs in `data/raw/{course}/` and run, from the repository root:

```bash
spm pipeline --course 2060 --activity 2
```

This runs the three steps for all 24 scenarios and writes everything to `outputs/`.
You can also run each step on its own:

```bash
spm simplify --course 2060 --activity 2   # logs -> simplified sequences
spm mine     --course 2060 --activity 2   # sequences -> frequent patterns
spm metrics  --course 2060 --activity 2   # patterns -> metrics and reports
```

Useful options (see `spm <command> --help` for all of them):

| Option                     | Default                    | Meaning                                         |
|----------------------------|----------------------------|-------------------------------------------------|
| `-co`, `--course`          | required                   | Course number                                   |
| `-act`, `--activity`       | required                   | Activity number                                 |
| `-id`, `--assignment-id`   | from course/activity       | Moodle assignment ID of the activity            |
| `-ms`, `--minsup`          | `0.08`                     | Minimum support, as a fraction of sequences     |
| `-ts`, `--total-sequences` | from course/activity       | Number of sequences counted as 100% support     |
| `--use-split`              | off                        | Also split students into high/low grade groups  |
| `--variant`                | `F0`                       | `F0`, `F1`, `F2` or `F2-P75` (see [Event durations](#event-durations)) |

The assignment IDs and sequence totals of courses 2060 and 2065 are stored in
`src/spm/pipeline.py` (`ASSIGNMENT_IDS` and `TOTAL_SEQUENCES`). For any other
course, pass `--assignment-id` and `--total-sequences` yourself.

## Using it from Python

The core functions work on your own DataFrames, in memory:

```python
import pandas as pd
from spm import simplify, mine, metrics, SCENERY_DEFINITIONS
from spm.simplification import get_dates

base = "data/raw/2060"
logs = pd.read_csv(f"{base}/see_course2060_logs_filtered.csv", index_col="id")
mapping = pd.read_csv(f"{base}/event_mapping.csv")
grades = pd.read_csv(f"{base}/see_course2060_quiz_grades.csv")
quiz = pd.read_csv(f"{base}/see_course2060_quiz_list.csv")

assignment_id = 12842
start, end = get_dates(quiz, assignment_id)
scenario = SCENERY_DEFINITIONS[1]  # scenario "1-first"

sequences = simplify(logs, mapping, scenario, assignment_id=assignment_id,
                     initial_date=start, final_date=end, grades_df=grades)
patterns = mine(sequences, minsup=0.08)
per_pattern, summary = metrics(patterns, sequences, scenery=scenario["path"], minsup=0.08)
```

To run the whole file-based pipeline from Python, use
`run_pipeline(course=2060, activity=2)`. `run_simplification`, `run_mining` and
`run_metrics` run one step each.

## Input data

The raw CSVs contain student data and are **not versioned**. Place them in
`data/raw/{course}/`:

| File                                 | Required | Content                                         |
|--------------------------------------|:--------:|-------------------------------------------------|
| `event_mapping.csv`                  | yes      | Maps Moodle `(component, action, target)` to an event class |
| `see_course{course}_logs_filtered.csv` | yes    | One row per logged event                        |
| `see_course{course}_quiz_list.csv`   | yes      | Activities and their open/close dates           |
| `see_course{course}_quiz_grades.csv` | no       | Student grades (enables grade metrics and `--use-split`) |

Columns used by the pipeline:

- **`event_mapping.csv`**: `component`, `action`, `target`, `class`. Event classes
  in use: `course_vis`, `resource_vis`, `assignment_vis`, `assignment_try`,
  `assignment_sub`, `forum_vis`, `forum_participation`, `forum_followup`,
  `message_sent`, `message_read`.
- **logs**: `id`, `userid`, `t` (Unix time), `component`, `action`, `target`,
  `assignment_id`. Other Moodle columns are ignored.
- **quiz list**: `id` (the assignment ID), `t_open`, `t_close`. The activity's
  time window comes from these dates.
- **quiz grades**: `id` (the assignment ID), `userid`, `student_grade`, `max_grade`.

## Outputs

Everything goes to `outputs/` (not versioned):

```
outputs/
├── sceneries/{course}/{activity}/{scenario}.json              # simplified sequences
├── mining_results/{course}/{activity}/{scenario}_mining.json  # frequent patterns
└── results/{course}/{activity}/
    ├── csv/{scenario}.csv   # one row per pattern, with its metrics
    ├── json/{scenario}.json # same data, as JSON
    ├── general_info.csv     # one summary row per scenario
    ├── total.csv            # all patterns of all scenarios
    └── top_k.csv            # the 5 most frequent patterns per scenario
```

CSV files use `;` as separator. With `--use-split`, scenario names get a `_high`
or `_low` suffix.

## The 24 scenarios

Each scenario switches a set of simplification techniques on or off:

| Technique              | What it does                                                         |
|------------------------|----------------------------------------------------------------------|
| `multilevel`           | Adds `_START` or `_END` to each event, depending on which half of the activity period it happened in |
| `spell`                | Collapses runs of the same event, tagging runs of 3–5 as `_SOME` and longer ones as `_MANY` |
| `coalescing_repeating` | Removes consecutive repeated events                                  |
| `coalescing_hidden`    | Removes steps implied by the next one (`vis` before `try`/`sub`, `try` before `sub`) |
| `tf` (temporal folding)| Splits a student's sequence into sessions at gaps longer than 1 hour |

Each activity's sequences hold, for every student who submitted its quiz within the activity's
time window, the events of that window up to the submission: quiz events of that quiz only (other
quizzes open at the same time are left out), plus forum, resource and chat events. Course page views
(`core`, `mod_page`) are left out.

Scenario `0-zero` applies no technique and is the baseline. The full list is in
`src/spm/sceneries.py`.

## Event durations

Each event gets a duration in seconds (`src/spm/duration.py`): the gap to the student's
next event, or to the previous one for submissions and posts. Gaps above 1 hour end
the session, and outliers (above Q3 + 1.5·IQR of log(1 + duration), per action in the
activity) get the median of their action instead.

The pipeline runs in one of two variants:

| Variant | Scenarios | Filter | Output root |
|---------|-----------|--------|-------------|
| `F0` | all 24 | none (the current pipeline) | `outputs/` |
| `F1` | 0, 3, 4, 7, 8, 9, 10, 11, 18, 19, 22, 23 | removes events shorter than the P10 of their action in the activity | `outputs/F1/` |
| `F1-P5`, `F1-P15` | same as F1 | the F1 filter at the P5 or P15 (sensitivity check) | `outputs/F1_P5/`, `outputs/F1_P15/` |
| `F2` | same as F1 | the F1 filter, plus `:long` on events longer than the P90 of their action in the activity | `outputs/F2/` |
| `F2-P75` | same as F1 | as F2, with the P75 (sensitivity check) | `outputs/F2_P75/` |

```bash
spm pipeline --course 2060 --activity 2 --variant F1
```

The F1 filter runs after temporal folding and before the other techniques, and never
removes quiz attempts, submissions, forum posts or chat messages. Time spans are computed from the
unfiltered sessions. In F2 the `:long` suffix is added after the filter and before the other
techniques, which treat `forum_vis:long` and `forum_vis` as different events (so Spell does not join
them and CHCE does not remove a long view). `--filter-percentile`, `--long-percentile`, `--outlier-k`
and `--outlier-scale` change the defaults; each run saves its settings in
`sceneries/{course}/{activity}/run_params.json`, and F1 and F2 also write `filter_stats.csv`
there with the minimum and removed events per action (and, in F2, the `:long` threshold and count).

## Project layout

```
src/spm/        the library
  simplification.py   simplify(): logs -> sequences
  mining.py           mine(): PrefixSpan
  metrics.py          metrics(): supports, grades, time spans, Jaccard
  pipeline.py         file-based steps and per-course constants
  sceneries.py        the 24 scenario definitions
  cli.py              the `spm` command
  io.py, paths.py     file reading/writing and default paths
  config.py           settings used only by the scripts
scripts/        analysis and plotting scripts (not part of the library)
configs/        parameters of the runs used in the paper
tests/          pytest suite
data/raw/       input CSVs (not versioned)
outputs/        generated files (not versioned)
```

## Scripts

The scripts in `scripts/` are run from the repository root after the pipeline.
They read `outputs/results/` (and, for the variant comparison, `outputs/F1/`, `outputs/F2/`
and `outputs/F2_P75/`) and are not part of the library.

| Script                                   | Purpose                                                    |
|------------------------------------------|------------------------------------------------------------|
| `stats/scenario_hypothesis_tests.py`     | Tests whether the scenarios differ (Welch's ANOVA, Kruskal–Wallis, post-hoc tests). Needs `stats`. |
| `merge_results.py`                       | Merges the results of every variant and course/activity into `outputs/results/merged/`, with `variant`, `course` and `activity` columns |
| `stats/variant_tests.py`                 | Compares the variants on the base scenarios (paired Wilcoxon over activity x scenario) into `outputs/stats/variants/`. Needs `stats`. |
| `stats/grade_association.py`             | Tests each pattern's association with the grade (Mann–Whitney, BH, students with grade > 0) and compares the variants. Needs `stats`. |
| `stats/minsup_sensitivity.py`            | Number of F0 patterns with other minimum supports, into `outputs/stats/sensitivity/`. Needs `stats`. |
| `stats/session_gap_sensitivity.py`       | Number of Temporal Folding sessions with other session gaps, into `outputs/stats/sensitivity/` |
| `viz/variant_comparison.py`              | Figures of the variant comparison into `outputs/figures/variants/`. Needs `viz`. |
| `viz/combined_patterns_boxplots.py`      | Pattern bar charts and boxplots used in the paper. Needs `viz`. |
| `aggregate_supplementary.py`             | Collects CSVs, figures and stats into `outputs/supplementary/` |
| `viz/`, `scenario_metrics.py`, others    | Older analysis and plotting helpers                        |

Example: `python scripts/stats/scenario_hypothesis_tests.py -c 2065 -a 1`.

## Tests

```bash
pip install -e ".[dev]"
pytest
```

## License

MIT. See [LICENSE](LICENSE).
