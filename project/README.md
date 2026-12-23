# Graph algorithms

Rust implementations of four shortest-path algorithms and the programs that
measure them. Dijkstra, Bellman–Ford and A* run on adjacency lists and
matrices. Floyd–Warshall runs on an adjacency matrix.

You need Rust and Cargo. Run all commands below from `project/`.

## Build and test

```sh
cargo build
cargo test
```

To print the correctness results:

```sh
cargo test -p graph-core -- --nocapture
```

## Experiments

Three programs measure time, logical operation counts and peak tracked heap
allocation. Run them separately:

```sh
cargo run --release -p performance-experiments -- general
cargo run --release -p logic-experiments -- general
cargo run --release -p memory-experiments -- general
```

The argument after `--` is the experiment suite. It is required.

| Suite | What it runs | Variants |
| --- | --- | --- |
| `general` | The experiments of Reports 2 and 3 | 27 |
| `rq1` | PB1: Bellman–Ford with different arc orders | 9 |
| `rq2` | PB2: repeated Dijkstra and Floyd–Warshall for all pairs | 2 |

### Variants

`general` has four Dijkstra variants, two Bellman–Ford variants, 20 A* variants
and one Floyd–Warshall variant. The A* variants combine linear or heap
selection, a list or a matrix, and heuristic scales of 0%, 25%, 50%, 75% and
100%.

A* searches from the generated source to the destination. Dijkstra and
Bellman–Ford compute distances from one source. Floyd–Warshall computes
distances between all pairs. If A* cannot reach the destination, its time,
memory and counters are still recorded.

`rq1` runs Bellman–Ford over an arc list in eight orders: `RQ1-BF-SRC`, `-REV`,
`-RND`, `-SRCDEG-DESC`, `-SRCDEG-ASC`, `-DSTDEG-DESC`, `-DSTDEG-ASC` and `-BFS`.
The ninth variant, `RQ1-BF-LST`, is the adjacency-list variant from `general`,
included for reference. The arc lists are built before the measurement.

`rq2` runs heap Dijkstra on the adjacency list from every vertex
(`RQ2-APSPDIJK-LST-HEAP`) and Floyd–Warshall on the matrix (`RQ2-FW-MAT`).

### Configurations

The plan is in `crates/experiment-shared/src/runner.rs`:

- 25, 50, 100, 250 and 500 vertices;
- 1%, 5%, 20%, 50%, 90% and 100% density, and in `rq2` also 30%, 40%, 60%, 70%
  and 80%;
- 200 graphs per configuration;
- seed 42 for graphs and for problems;
- maximum weight factor 1.1.

### Measurement

- Time is measured five times for each problem and variant, after three
  unmeasured warm-ups. Warm-ups appear in the log but not in the CSV files. All
  five results are kept. Three warm-ups were chosen after early repetitions
  showed different times. They do not guarantee stable timing.
- Logical counts and memory are measured once, without a warm-up. Timing and
  memory runs do not collect logical counts.
- Graph generation, problem preparation and representation building are not
  measured. Each representation is built once per problem and shared by all
  variants.
- Memory excludes the input graph, the stack and allocator overhead.

### Results

Each run creates `results/<suite>_<kind>_plan_YYYYMMDD_HHMMSS/`, where `<kind>`
is `performance`, `logic` or `memory`. Git ignores new result directories.

Each configuration has its own directory, for example
`scenario_25_n500_density_1pct/<run>/`, with `metadata.csv`, `problems.csv` and
`measurements.csv`. A `skipped.csv` file appears only if a variant was skipped.

In `measurements.csv`, time is in nanoseconds (`ns`) and memory in bytes
(`bytes`). Rows with `metric=logic` fill the counter columns and leave `value`
and `unit` empty. Time and memory rows leave the counters empty.

### Repeating the PB1 and PB2 timing campaigns

```sh
python3 scripts/run_pb_timing_campaigns.py
```

The script measures time for `rq1` and then `rq2` under the conditions of
Report 3. It pins the process to CPU 14, requires the `performance` governor,
logs to a file, keeps a copy of the binary and records the system state.

It saves this record in `results/pb_timing_campaign_20261221/` and stops if the
directory exists. The repository already contains it, so set another path in
the `PROVENANCE` constant before you run the script.

### Errors

The generator returns `GraphGeneratorError` for:

- fewer than two vertices;
- a density that is not finite or is outside `[0, 1]`;
- a maximum weight factor that is not finite or is below `1`.

All four algorithms return `DistanceOverflow` if a path cost overflows.

## Report analysis

The analysis scripts read the saved results and do not change them:

- [Report 3](../reports/report-3/analysis/README.md)
- [Report 4](../reports/report-4/analysis/README.md) (in Polish)

### Example graph of Report 4

`demo` exports the example graph to CSV files, with the A* path and the vertices
A* expands at heuristic scales of 0%, 25%, 50% and 100%. The graph is at index
182 of the sample with 200 problems, 25 vertices and 5% density.

```sh
cargo run --release -p demo -- ../reports/report-4/data/example-graph
uv run --no-project --offline --python /usr/bin/python3 \
  ../reports/report-4/analysis/plot_example_graph.py
```

The second command needs Matplotlib in the selected Python installation. It
draws two figures in `reports/report-4/figures/`: `example-graph.pdf` for H000
and H025, and `example-graph-h050-h100.pdf` for H050 and H100.

## Feasibility pilots

The pilots measure preparation and execution time for batches of dense graphs.
`cargo test` skips them. To run one:

```sh
cargo test --release -p experiment-shared vertices_500_one_graph -- --ignored --nocapture
```

The other cases are `vertices_500_five_graphs`, `vertices_1000_one_graph` and
`vertices_1000_five_graphs`. Run them one at a time and start with the one-graph
cases, because larger batches can use a lot of time and memory.
