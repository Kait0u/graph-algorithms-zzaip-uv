# Full application runs for the preliminary comparison

## Scope and provenance

The two release programs executed all 30 scenarios on 3 December 2026:
25, 50, 100, 250 and 500 vertices at densities 1%, 5%, 20%, 50%, 90% and
100%. Each scenario used 200 graphs, three repetitions, graph and problem
seeds 42, and maximum weight factor 1.1.

The programs were built using:

```sh
cargo test --release --locked -p experiment-shared --lib
cargo build --release --locked -p performance-experiments -p memory-experiments
```

They were then run sequentially as `target/release/performance-experiments`
and `target/release/memory-experiments`, with `RUST_LOG=info`.
The shared matrix was a working-tree change on top of commit
`6ad139049c899f622bd992d13db4c80a75a65f19`.
The source patch, source and binary hashes, compiler versions and machine
information captured immediately before execution are retained locally under
`project/results/comparison-run-McZxMQfP/`.
Only formatting of the runner changed after that capture.

The recorded environment was Rust 1.96.0, Cargo 1.96.0, Linux x86-64 kernel
7.3.4-1-cachyos, AMD Ryzen 7 260 with 16 logical CPUs.

## Complete and incomplete results

- Complete timing and logic run:
  `project/results/performance_plan_20261203_014151/`.
- Complete memory run:
  `project/results/memory_plan_20261203_014526/`.
- A preceding memory run was interrupted by the execution tool's 120-second
  timeout after timing had finished. It is not included in the report analysis.
  The complete memory rerun used a longer execution limit.
- Raw outputs remain in the ignored `project/results/` directory; they are
  not automatically included in commits. Preserve these directories separately
  when distributing the measurement data.

Both complete runs were checked for 30 scenarios, 3,600 successful records per
scenario, and three unique repetitions per algorithm and problem. Each run
contains 108,000 successful measurement records, 200 problems per scenario and
21 explicitly skipped configurations per scenario. All 30 pairs of problem
metadata files match byte-for-byte between timing and memory runs.

Timing units are nanoseconds and memory units bytes. The timing program also
collects logical metrics in separate invocations. Unimplemented A* and
Floyd–Warshall configurations are skipped rather than timed as no-ops.
The PB1 and PB2 programs remain placeholders and were not used.

## Aggregation used in Report 2

For each scenario, algorithm and graph, take the median of the three
measurements, then take the median of those 200 per-graph values.
Reported memory ranges are minimum and maximum of the per-graph medians.
Timing tables round nanoseconds to three decimal places in microseconds;
the chart expresses the same values in milliseconds.

At 500 vertices and 50% density:

| Configuration | Time median (µs) | Memory median (bytes) | Memory range (bytes) |
|---|---:|---:|---:|
| DIJK-MAT-LIN | 943.536 | 16,500 | 16,500–16,500 |
| DIJK-MAT-HEAP | 974.159 | 40,576 | 40,576–65,152 |
| DIJK-LST-LIN | 335.777 | 16,500 | 16,500–16,500 |
| DIJK-LST-HEAP | 188.980 | 40,576 | 40,576–65,152 |
| BF-MAT | 2,988.860 | 16,000 | 16,000–16,000 |
| BF-LST | 544.220 | 16,000 | 16,000–16,000 |

For both Bellman–Ford representations, the median iteration count was four,
with a per-graph range of three to five. At 500 vertices and 100% density,
DIJK-MAT-HEAP and DIJK-LST-HEAP medians were 241.349 µs and 353.947 µs.

These are full application runs with preliminary descriptive analysis.
They are separate from the tiny-batch feasibility pilot. No report build
was performed as part of this work.
