# Data

The raw Moodle CSVs contain student data and are **not versioned**. Put each
course's files in `data/raw/{course}/`:

```
data/raw/{course}/
├── event_mapping.csv                      (required)
├── see_course{course}_logs_filtered.csv   (required)
├── see_course{course}_quiz_list.csv       (required)
└── see_course{course}_quiz_grades.csv     (optional)
```

These files are the only input to the pipeline. The columns of each file are
described in the [Input data](../README.md#input-data) section of the main README.
Other Moodle exports may sit in the same folder; they are ignored.
