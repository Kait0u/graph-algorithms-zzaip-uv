# Graph algorithms

The project is a Cargo workspace. Run the following commands from this directory.

## Build and test

```sh
cargo build --workspace
cargo test --workspace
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

`performance-experiments` runs a preliminary time and operation-count pilot.
`memory-experiments` runs the same generated sample with a separate memory
measurement for each graph in one process. Run measurements with `--release`,
for example `cargo run --release -p memory-experiments`. The memory experiment
reports the peak tracked heap allocation on the current thread; it does not
measure stack usage, allocator overhead, or the input graph. The other
experiment binaries are placeholders.
