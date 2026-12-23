# Supplementary material

Results of the 24 preprocessing scenarios (Table IV of the paper) for the seven assignments of the two
courses: "Roles and Salaries" (course `2060`, assignments 1-4) and "Databases" (course `2065`,
assignments 1-3). Patterns were mined with PrefixSpan (minimum support 8%, minimum length 2). The
student logs are not included; every file below holds aggregated values only.

All CSV files use `;` as separator. `scenery` is the scenario number (0-23).

## `results/`

- `patterns.csv`: every mined pattern, one row per pattern, scenario and assignment.
  - `sequence`: the pattern, events joined by `>`.
  - `sequence_size`: Pattern Size (number of events).
  - `s_support`: Support (number of students whose sequence contains the pattern).
  - `i_support`: I-Support (number of occurrences of the pattern, counting repetitions within a sequence).
  - `avg_time_span`: Mean Time Span in seconds; `total` and `total_time_span` are the number of
    students and the sum of time spans it averages.
  - `grade_avg`, `grade_avg_deviation`, `grade_median`, `grade_mode`: grade of the students who exhibit
    the pattern (`max_grade` is the maximum possible grade).
  - `jaccard_distance`: per-pattern Jaccard Distance (%), against the other patterns of the same length.
- `top_k_patterns.csv`: same columns, highest-Support patterns of each scenario.
- `scenario_summary.csv`: one row per scenario and assignment. `total_sequences` is the number of mined
  patterns; values written as `mean (+- sd)` summarize the scenario.

## `stats/`

- `omnibus.csv`: per metric (`variable`), scenario count (`k_sceneries`), Levene, ANOVA, Welch and
  Kruskal-Wallis tests and effect sizes. The paper reports `eta2_H`. Scenarios with a single pattern
  are excluded (`k_sceneries` = 23).
- `posthoc/{course}_assignment{n}.csv`: pairwise comparisons between scenarios. The paper uses the
  `dunn_holm` rows (Dunn's test, Holm correction); `tamhane_t2` rows are given for reference.

## `figures/`

- `paper/`: Figures 2, 3 and 4 of the paper.
- `activities/`: number of patterns and metric distributions per scenario for each assignment (the
  layout of Figure 3).

## Reproducing

With access to the logs, `spm pipeline --course {course} --activity {n}` regenerates the patterns of an
assignment; see the main `README.md`.
