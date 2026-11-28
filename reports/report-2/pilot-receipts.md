# Pilot: sample and graph sizes

## Purpose and provisional interpretation

This pilot evaluates the practical cost of the proposed **200 graphs with 200
vertices each**, against smaller and larger configurations. The choice was
proposed before the measurements; the results below are recorded regardless of
whether they support it.

For the current heap-Dijkstra pilot, 200 × 200 is a feasible intermediate
workload: its performance run took 0.476 s, versus 0.115 s for 50 × 200 and
2.342 s for 1,000 × 200. At 200 graphs, the 200-vertex performance run took
0.476 s, between 0.103 s for 100 vertices and 3.106 s for 400 vertices. These
are observed end-to-end costs, not estimates of statistical accuracy.

**This does not establish that 200 graphs is statistically sufficient**, or
that 200 vertices is optimal for all algorithms or research questions. In
particular, the originally proposed sample size of 1,000 also completed
quickly on this machine for this algorithm and density. Further precision,
stability and broader algorithm/graph-size studies are needed before making a
general decision.

## Method

- Source: commit `85980d3f3135c4b05ad9f0a746c2ec24dff62850`; the only
  experimental source changes were the sample and vertex counts, plus the
  performance pilot's progress-log denominator, in a temporary project copy.
- Date: 2026-11-27 local time. Runs were sequential, one process per pilot and
  configuration, with `RUST_LOG=info`; compilation was excluded from elapsed
  time. No warm-up or repeated independent process runs were performed.
- Both pilots use density `0.5`, maximum weight factor `1.1`, and graph and
  problem RNG seeds `42`. A graph with `n` vertices has
  `ceil(0.5 × n × (n - 1))` directed arcs.
- Each pilot first creates the full sample and problems. It then runs heap
  Dijkstra on an adjacency-list graph. The performance pilot times one
  uninstrumented run per graph and separately collects operation counts. The
  memory pilot measures peak tracked heap allocation on the current thread per
  run, excluding the pre-existing input graph, stack and allocator overhead.
- Elapsed time includes process startup, graph and problem generation,
  logging, and all measurements. It is not the sum of Dijkstra timings.
- Platform: AMD Ryzen 7 260, 16 logical CPUs, Linux x86-64
  `7.3.4-1-cachyos`; Rust `1.96.0 (ac68faa20 2026-05-25)`, Cargo
  `1.96.0 (30a34c682 2026-05-25)`. Other machine activity was not controlled.

## Results

Each configuration produced the requested number of timing, metric and memory
records; all processes exited successfully. Timing and memory ranges describe
individual graphs, not repeated measurements of one graph.

| Graphs | Vertices | Arcs / graph | Performance process (s) | Dijkstra min / median / max (µs) | Memory process (s) | Tracked heap min / median / max (bytes) |
|---:|---:|---:|---:|---:|---:|---:|
| 50 | 200 | 19,900 | 0.115 | 26.850 / 30.457 / 38.072 | 0.108 | 12,544 / 18,688 / 18,688 |
| 200 | 200 | 19,900 | 0.476 | 26.599 / 31.910 / 482.366 | 0.439 | 12,544 / 18,688 / 18,688 |
| 1,000 | 200 | 19,900 | 2.342 | 26.249 / 31.920 / 822.695 | 2.207 | 12,544 / 18,688 / 18,688 |
| 200 | 100 | 4,950 | 0.103 | 8.045 / 9.287 / 16.722 | 0.094 | 6,272 / 6,272 / 9,344 |
| 200 | 400 | 79,800 | 3.106 | 98.645 / 127.585 / 1,292.788 | 3.045 | 37,376 / 37,376 / 37,376 |

Times are rounded; median values for even sample sizes are the average of the
two middle observations. Timing outliers and the uncontrolled environment make
these figures unsuitable as final benchmark results. Running once per graph
does not follow the report's proposed repeated-timing methodology.

## Receipts and reproduction

The [`pilot-receipts/`](pilot-receipts/) directory contains the full output of
each process and `runs.json`, with wall-clock elapsed seconds, exit status and
SHA-256 of each output file. File names identify the pilot and
`sample-size × vertex-count`. The logs include each generated graph and
problem, each run's timing or heap measurement, and performance operation
counts.

To reproduce, start with a clean checkout of the source commit and copy
`project/` outside the checkout, excluding `target/`. In the copy, for each
row above:

1. In `crates/performance-experiments/src/main.rs`, change the first two
   arguments to `random_graph_sample` to the graph and vertex counts, and
   change the hard-coded problem-progress denominator to the graph count.
2. In `crates/memory-experiments/src/main.rs`, set `SAMPLE_SIZE` and
   `VERTEX_COUNT` to the same values.
3. Build with `cargo build --release --locked -p performance-experiments -p
   memory-experiments`. Run the resulting release binaries sequentially with
   `RUST_LOG=info`, capturing both output streams. Measure elapsed time around
   each binary invocation, excluding the build.

The seeds make the generated inputs reproducible with the same locked
dependencies; timings depend on the environment. The performance pilot retains
and clones the graph sample, and both pilots prepare problems using a BFS that
scans the arc list for each reachable vertex. These costs affect elapsed time
and scalability, but are outside the reported Dijkstra timings and tracked
algorithm heap figures.
