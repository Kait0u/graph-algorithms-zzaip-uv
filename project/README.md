# Graph algorithms

The project is a Cargo workspace. Run the following commands from this directory.

## Build and test

```sh
cargo build --workspace
cargo test --workspace
```

To display the Report 2 correctness results, run:

```sh
cargo test -p graph-core --test dijkstra_correctness --test bellman_ford_correctness --test sssp_correctness -- --nocapture --test-threads=1
```

The dense-batch feasibility pilots are ignored by ordinary test runs because
they can use substantial time and memory. Run one explicitly from this
directory, for example:

```sh
CARGO_TARGET_DIR=/tmp/opencode/graph-batch-pilot-target cargo test --release --locked -p experiment-shared --test batch_feasibility vertices_500_one_graph -- --ignored --nocapture --test-threads=1
```

The other test names are `vertices_500_five_graphs`, `vertices_1000_one_graph`,
and `vertices_1000_five_graphs`. Run the one-graph cases before their
five-graph counterparts, separately and after checking available resources.
Stop a run if its resource use is unacceptable;
an interrupted run does not provide a complete estimate. The separate target
directory avoids overwriting the workspace's existing build artifacts.

Each pilot prints generation, problem preparation, graph representation
construction, and every timing for the six available algorithms. It also
prints approximate linear estimates for the corresponding 200- or 1,000-graph
batch. These estimates assume constant per-graph costs, exclude CSV writing
and logical metrics, and do not predict peak memory. A* and Floyd–Warshall are
not included; timing alone does not establish statistical sufficiency.

## Run

```sh
cargo run -p demo
cargo run -p cli
cargo run -p performance-experiments
cargo run -p memory-experiments
cargo run -p experiments-rq1
cargo run -p experiments-rq2
```

`performance-experiments` records execution time and operation counts;
`memory-experiments` records tracked heap usage. Run them separately in release
mode so that allocation tracking is not included in the timing binary:

```sh
cargo run --release -p performance-experiments
cargo run --release -p memory-experiments
```

Both execute the same 30-scenario plan: 25, 50, 100, 250 and 500 vertices at
1%, 5%, 20%, 50%, 90% and 100% density, with 200 graphs per scenario.
They use graph and problem seeds 42, maximum weight factor 1.1, and three
repetitions per available algorithm configuration. The shared plan is defined
in `crates/experiment-shared/src/runner.rs`. Scenarios run sequentially.
Unavailable configurations are logged and recorded as skipped.

Each full run writes to `results/<run-type>_plan_YYYYMMDD_HHMMSS/`, with each
scenario's CSV files under `scenario_NN/<run-type>_YYYYMMDD_HHMMSS/`. Existing
run directories are not overwritten. The files include settings, problem
identifiers, individual measurements and skipped configurations. Generation
and graph-representation construction are outside the measurement boundary.
Memory is peak tracked heap allocation on the current thread; it excludes the
input graph, stack and allocator overhead. The other experiment binaries are
placeholders.

Measurements use the existing `AlgorithmMetrics` model: `execution` holds an
optional `Duration` and optional byte count, while `logic` holds observer
counters only when collected. `None` means not measured, not zero.
`MeasurementRecord` adds the problem, algorithm, repetition and measurement kind.
Only CSV export converts durations to integer nanoseconds (`ns`); tracked memory
is exported as `bytes`. Column names, metric names (`performance`, `memory`) and
result-directory naming remain unchanged.
