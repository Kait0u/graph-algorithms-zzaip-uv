# Graph algorithms

Dijkstra, Bellman–Ford and A* with adjacency lists and matrices;
Floyd–Warshall with an adjacency matrix.

Requires Rust and Cargo. Run the commands below from `project/`.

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

```sh
cargo run --release -p performance-experiments -- general
cargo run --release -p logic-experiments -- general
cargo run --release -p memory-experiments -- general
```

The PB1 and PB2 timing campaigns are repeated under the Report 3 conditions
(process pinned to CPU 14, `performance` governor, log written to a file,
frozen binary and recorded system state) with:

```sh
python3 project/scripts/run_pb_timing_campaigns.py
```

Run it from the repository root. It measures time only, for `rq1` and then
`rq2`, and writes its provenance to `results/pb_timing_campaign_20261221/`.

The suite name after `--` is required; the programs refuse to start without it.
`general` is the experiment set of Reports 2 and 3. `rq1` runs Bellman–Ford over
an arc list in eight orders (`RQ1-BF-SRC`, `-REV`, `-RND`, `-SRCDEG-DESC`,
`-SRCDEG-ASC`, `-DSTDEG-DESC`, `-DSTDEG-ASC`, `-BFS`) together with the list variant
from the main study (`RQ1-BF-LST`) as a reference. The arc lists are built for each
graph before the measurement. `rq2` compares all-pairs
shortest paths by running heap Dijkstra on the adjacency list from every vertex
(`RQ2-APSPDIJK-LST-HEAP`) with Floyd–Warshall on the matrix (`RQ2-FW-MAT`); it uses
the same sizes, seeds and measurements as `general` with five additional densities
(30%, 40%, 60%, 70% and 80%) around the expected density threshold, and its
identifiers carry the `RQ2-` prefix. Run the three programs separately. They record time, logical operation counts and peak
tracked heap allocation, respectively. Each measurement invokes the algorithm
once; each problem-variant timing series starts with three unmeasured warm-ups,
followed by all five timed invocations. Each warm-up is logged and produces no
CSV row. Timing and memory runs do not collect logical counters;
logical and memory measurements have no warm-up.

The fixed count of three warm-ups is a pragmatic, documented choice informed by
the observed early-repetition effects, not a guarantee of steady-state timing.
All five measured repetitions are retained; none is removed after inspection.

All three use the plan in `crates/experiment-shared/src/runner.rs`
(`general` and `rq1`; `rq2` adds the densities listed above):

- 25, 50, 100, 250 and 500 vertices;
- 1%, 5%, 20%, 50%, 90% and 100% density;
- 200 graphs per configuration; five timed repetitions per algorithm variant,
  one execution for logical counters and memory;
- graph and problem seeds: 42; maximum weight factor: 1.1.

Each configuration runs 27 variants: four Dijkstra, two Bellman–Ford,
20 A* (linear or heap selection, list or matrix, and heuristic scales
0%, 25%, 50%, 75%, 100%), and one Floyd–Warshall.
A* searches from the generated source to the destination; Dijkstra and
Bellman–Ford compute single-source distances, and Floyd–Warshall computes
all-pairs distances. An unreachable A* destination is a valid search result:
its time, memory and collected counters are retained.

Results are saved under `results/<suite>_performance_plan_YYYYMMDD_HHMMSS/`,
`results/<suite>_logic_plan_YYYYMMDD_HHMMSS/` or
`results/<suite>_memory_plan_YYYYMMDD_HHMMSS/`, where `<suite>` is the suite
given on the command line (for example `general`). Each configuration has a separate
`scenario_NN_nN_density_Dpct/<run>/` directory, for example
`scenario_25_n500_density_1pct/`, containing `metadata.csv`, `problems.csv` and
`measurements.csv`. `skipped.csv` is created only when a variant is skipped;
all 27 current variants are supported. New result directories are ignored by Git.

Time is exported in nanoseconds (`ns`), memory in bytes (`bytes`).
Logical measurements use `metric=logic` and the existing counter columns;
`value` and `unit` are empty. Time and memory rows leave logical counters empty.
Graph generation, task preparation and representation building are outside the
measurements. Both representations are built once per problem and reused by all
variants; execution order is problem, variant, repetition.
Memory excludes the input graph, stack and allocator overhead.

The generator returns `GraphGeneratorError` for fewer than two vertices,
non-finite density or density outside `[0, 1]`, and a non-finite maximum weight
factor or one below `1`. Invalid parameters are rejected, not silently corrected.
Path-cost overflow is reported as `DistanceOverflow` by all four algorithms.

## Report 3 analysis

The reproducible validation, aggregation and plotting script is documented in
[`reports/report-3/analysis/README.md`](../reports/report-3/analysis/README.md).
It reads the three completed campaigns without modifying their CSV files.

`cli` is a placeholder. `demo` exports the example graph of Report 4
(instance at index 182 of the 200-problem, 25-vertex, 5% density sample)
with the A* path and the vertices A* expands at 0%, 25%, 50% and 100%
heuristic strength to CSV files:

```sh
cargo run --release -p demo -- ../reports/report-4/data/example-graph
uv run --no-project --offline --python /usr/bin/python3 \
  ../reports/report-4/analysis/plot_example_graph.py
```

The second command draws two paired figures from those files:
`reports/report-4/figures/example-graph.pdf` for H000/H025 and
`reports/report-4/figures/example-graph-h050-h100.pdf` for H050/H100.
It needs Matplotlib in the selected Python installation.

## Feasibility pilots

These measure preparation and algorithm execution time for batches of dense
graphs. They are ignored by the normal test command. To run one:

```sh
cargo test --release -p experiment-shared vertices_500_one_graph -- --ignored --nocapture
```

Other cases: `vertices_500_five_graphs`, `vertices_1000_one_graph`,
`vertices_1000_five_graphs`. Run them separately, starting with the one-graph
cases. Larger batches can use substantial time and memory.
