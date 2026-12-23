# Report 3 result analysis

Run from the repository root after all three campaigns have completed:

```sh
uv run --no-project --offline --python /usr/bin/python3 \
  reports/report-3/analysis/analyze_results.py \
  --manifest project/results/report3_campaign_warmup3_20261208/manifest.json \
  --reference-manifest project/results/report3_campaign_series_20261208/manifest.json \
  --diagnostics-archive project/results/dijkstra-bf-anomaly-research-20261208.tar.gz \
  --previews /tmp/opencode/report3-campaign-warmup3-20261208/previews
```

Requires Matplotlib and its NumPy dependency in the selected Python installation.
The analysis uses the existing system installation; it installs no packages.

The campaign manifest identifies the measured Git commit and frozen binaries.
Each raw campaign has a SHA-256 inventory and a separate `.tar.gz` backup in
`/tmp/opencode/report3-campaign-warmup3-20261208/`. The directory
`project/results/report3_campaign_warmup3_20261208/` contains the manifest, source
archive, uncommitted source patch, logs, binary copies and checksum inventories. Durable copies of the
archives are also in its `backups/` subdirectory, indexed by `local-backups.json`.
Raw CSV files are read-only. They are tracked in Git together with the manifest
and the checksum inventories. The archives, logs and binary copies are local only,
not an off-machine backup.

The script verifies source CSV hashes, all 30 configurations, repetition counts,
matching problem metadata and repeatable logical counts. The original campaigns
have three repetitions and 486,000 rows each; new timing campaigns have five
repetitions and 810,000 rows. The final procedure uses three warm-ups before the
whole five-run series; the preceding reference campaign used one. Three is a
fixed pragmatic choice, not a guarantee of steady-state timing.
New logical and memory campaigns have one execution and 162,000 rows each.
Repeated logical counts are checked only for campaigns with multiple repetitions.
It exports:

- `../data/aggregates.csv`: median of the recorded repetitions for each instance,
  then median and minimum/maximum of instance medians;
- `../data/validation.json`: validation results and reachable-task counts;
- `../data/analysis-environment.json`: Python/library versions, script and
  campaign-manifest hashes, and the command used;
- `../data/full-results-tables.tex`: seven full-text-width tables, one per
  metric, with explicit variant identifiers, vertex counts and six density
  columns. Each caption spells out its metric and unit. No numbered variant
  references or merged data cells are used. All 30 configurations, 27 variants
  and applicable metrics remain covered;
- `../data/summary-time-table.tex`, `floyd-time-table.tex` and
  `selected-counters-table.tex`: excerpts used in chapter 6 (timing of all
  variants at 500 vertices, Floyd–Warshall timing for every size, and selected
  logical counters at 500 vertices); the complete tables form appendix A;
- `../data/table-coverage.json`: automatic verification that every available
  all-instance aggregate metric appears in the complete tables, including the
  explicit variant identifiers and raw values of each row;
- `../data/timing-repetitions.csv`: per-repetition medians for every configuration
  and variant in the current and reference timing campaigns;
- `../data/hardware-diagnostics.json` and `hardware-diagnostics-tables.tex`:
  reaggregated supplemental hardware-counter research, separate from the
  primary campaign. The optional diagnostic archive retains research source,
  binaries, raw measurements, provenance and its own reproduction instructions;
- `../data/observations.json`: unrounded medians and ratios used in the report;
- `../data/procedure-comparison.json`: logical/memory aggregate comparison and
  within-instance timing spread before and after the procedure change;
- `../data/artifacts-sha256.json`: hashes of the analysis source, report text,
  derived data and vector figures;
- five vector figures in `../figures/results-*.pdf`, including early-repetition
  comparison with the preceding one-warm-up campaign.

Primary timing and memory figures include all 200 tasks. The A* heuristic
figure includes only reachable destinations and labels the cohort size.
Empty logical-counter fields remain absent rather than being replaced by zero.
Each metric table includes only the variants that collect it, rather than
printing placeholder rows for other algorithms. Time in the complete
tables uses microseconds, memory uses KiB (1024 bytes), and counters retain
their count units. Fixed display precision does not alter CSV aggregates;
unnecessary trailing zeroes are omitted, not additional significant digits.
Large values use thin spaces between groups of three digits.
No tests, measurements or report PDF build are performed by this script.
After restoring archived campaigns in `project/results/`, analysis also works
when the repository has moved to another directory.

The recorded analysis environment is Python 3.14.10, Matplotlib 3.11.2 and
NumPy 2.5.5. Use the same versions when reproducing figure rendering.
