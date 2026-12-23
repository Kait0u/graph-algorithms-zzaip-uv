# Report 3 result analysis

Run from the repository root:

```sh
uv run --no-project --offline --python /usr/bin/python3 \
  reports/report-3/analysis/analyze_results.py \
  --manifest project/results/report3_campaign_warmup3_20261208/manifest.json \
  --previews /tmp/report3-previews
```

The selected Python installation needs Matplotlib and NumPy. The command
installs no packages. The script does not run measurements or tests and does
not build the report PDF.

The recorded results were produced with Python 3.14.10, Matplotlib 3.11.2 and
NumPy 2.5.5. Use the same versions to reproduce the figures.

## Input

`project/results/report3_campaign_warmup3_20261208/` contains the campaign
manifest and the SHA-256 inventories of the raw CSV files. The manifest
identifies the measured Git commit and the binaries. The CSV files are tracked
in Git and the script does not change them. The source archive, logs, binaries
and backup archives of the campaign are not in the repository.

| Campaign | Repetitions | Rows |
| --- | --- | --- |
| Time | 5 | 810,000 |
| Logical counters | 1 | 162,000 |
| Memory | 1 | 162,000 |

Each timing series starts with three warm-ups. This number is a fixed choice
and does not guarantee stable timing.

The script checks the CSV hashes, all 30 configurations, the repetition counts
and that the problem metadata match between campaigns. It compares repeated
logical counts only if a campaign has more than one repetition.

## Output

Files in `../data/`:

| File | Contents |
| --- | --- |
| `aggregates.csv` | Median of the repetitions for each instance, then the median, minimum and maximum of the instance medians |
| `validation.json` | Validation results and counts of tasks with a reachable destination |
| `observations.json` | Unrounded medians and ratios used in the report |
| `full-results-tables.tex` | Appendix A: seven tables, one per metric, for all 30 configurations and 27 variants |
| `summary-time-table.tex` | Chapter 6: time of all variants at 500 vertices |
| `floyd-time-table.tex` | Chapter 6: Floyd–Warshall time for every size |
| `selected-counters-table.tex` | Chapter 6: selected logical counters at 500 vertices |
| `table-coverage.json` | Check that the full tables contain every aggregate computed over all instances, with the raw values of each row |
| `analysis-environment.json` | Python and library versions, script and manifest hashes, and the command used |
| `artifacts-sha256.json` | Hashes of the analysis script, this README, the report text, the derived data and the figures |

The script also writes four figures to `../figures/results-*.pdf`.

## Reading the tables and figures

- The main time and memory figures include all 200 tasks. The A* heuristic
  figure includes only tasks with a reachable destination and gives their
  number.
- A table lists only the variants that collect its metric. Empty counter
  fields stay empty and are not replaced by zero.
- The full tables give time in microseconds, memory in KiB (1024 bytes) and
  counters as counts. Values are rounded only in the tables, not in
  `aggregates.csv`.
