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

Both currently generate 200 graphs with 200 vertices at 50% density, using the
same seeds, and take three repetitions per available algorithm configuration.
These settings are constants in each binary and must agree when comparing runs.
Unavailable configurations are logged and recorded as skipped.

Each run writes CSV files in `results/<run-type>_YYYYMMDD_HHMMSS/`. Existing
run directories are not overwritten. The files include settings, problem
identifiers, individual measurements and skipped configurations. Generation
and graph-representation construction are outside the measurement boundary.
Memory is peak tracked heap allocation on the current thread; it excludes the
input graph, stack and allocator overhead. The other experiment binaries are
placeholders.
