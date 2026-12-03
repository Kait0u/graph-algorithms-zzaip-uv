# Graph algorithms

Dijkstra and Bellman–Ford with adjacency lists and matrices.
A* and Floyd–Warshall are not implemented yet.

Requires Rust and Cargo. Run the commands below from `project/`.

## Build and test

```sh
cargo build
cargo test
```

To print the correctness results shown in Report 2:

```sh
cargo test -p graph-core -- --nocapture
```

## Experiments

```sh
cargo run --release -p performance-experiments
cargo run --release -p memory-experiments
```

Run these separately. The first records time and logical operation counts;
the second records peak tracked heap allocation.

Both use the plan in `crates/experiment-shared/src/runner.rs`:

- 25, 50, 100, 250 and 500 vertices;
- 1%, 5%, 20%, 50%, 90% and 100% density;
- 200 graphs per configuration, three repetitions per algorithm variant;
- graph and problem seeds: 42; maximum weight factor: 1.1.

Results are saved under `results/performance_plan_YYYYMMDD_HHMMSS/` or
`results/memory_plan_YYYYMMDD_HHMMSS/`. Each configuration has a separate
`scenario_NN/<run>/` directory containing `metadata.csv`, `problems.csv`,
`measurements.csv` and `skipped.csv`. The results directory is ignored by Git.

Time is exported in nanoseconds (`ns`), memory in bytes (`bytes`).
Graph generation, task preparation and representation building are outside the
measurements. Memory excludes the input graph, stack and allocator overhead.

`cli`, `demo`, `experiments-rq1` and `experiments-rq2` are placeholders.

## Feasibility pilots

These measure preparation and algorithm execution time for batches of dense
graphs. They are ignored by the normal test command. To run one:

```sh
cargo test --release -p experiment-shared vertices_500_one_graph -- --ignored --nocapture
```

Other cases: `vertices_500_five_graphs`, `vertices_1000_one_graph`,
`vertices_1000_five_graphs`. Run them separately, starting with the one-graph
cases. Larger batches can use substantial time and memory.
