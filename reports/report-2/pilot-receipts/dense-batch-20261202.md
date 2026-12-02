# Dense batch pilot: 2 December 2026

## Provenance and method

This receipt transcribes the complete output supplied by the user for the
four-test invocation below. The per-algorithm measurements retained here are
the 500-vertex, five-graph case used in Report 2; the other three cases are
recorded as phase totals and extrapolations. The test binary was built by
this command; the measured phases exclude compilation.

```sh
cargo test --release --locked -p experiment-shared --test batch_feasibility -- --ignored --nocapture --test-threads=1
```

The pilot used the working-tree version of
`project/crates/experiment-shared/tests/batch_feasibility.rs` before its
neutral test-name changes. It used the implementations in the workspace at
that time; an exact source-revision identifier was not recorded in the output.
The tests ran in the order shown below, with no independent process repetitions
or explicit warm-up. The report's environment table describes the earlier pilot
environment; this output does not independently record machine or compiler
versions.

All graphs had 100% density, graph seed 42, problem seed 42 and maximum weight
factor 1.1. The pilot generated each whole sample, prepared its problems,
constructed both representations once per graph and configuration, and ran
each of four Dijkstra and two Bellman–Ford configurations three times per graph.
Algorithm timings excluded separate logical-metric collection, CSV output and
representation construction. The displayed total pilot time included the
measured phases and intervening printing; it was not an external end-to-end
process time. No peak process-memory measurement was taken.

## Phase totals

Times are milliseconds, copied from the supplied output.

| Vertices | Graphs | Generation | Problem preparation | Representations | Algorithm runs | Total pilot | Result |
|---:|---:|---:|---:|---:|---:|---:|:---|
| 1,000 | 5 | 174.087 | 3,707.216 | 609.512 | 279.546 | 4,801.838 | passed |
| 1,000 | 1 | 37.074 | 700.003 | 95.576 | 50.000 | 885.301 | passed |
| 500 | 5 | 29.061 | 286.506 | 58.470 | 55.928 | 431.715 | passed |
| 500 | 1 | 5.608 | 57.838 | 12.804 | 10.314 | 86.919 | passed |

The printed estimates scaled each measured phase by target graphs divided by
pilot graphs. From five-graph samples, generation plus preparation,
representations, algorithms and their sum were respectively 12.623 s,
2.339 s, 2.237 s and 17.199 s for 200 graphs at 500 vertices; and 776.261 s,
121.902 s, 55.909 s and 954.072 s for 1,000 graphs at 1,000 vertices.
These are rough linear estimates, not measured full batches or estimates of
peak memory. They omit CSV output, separate metric runs, A*, Floyd–Warshall and
the other scenarios.

## Algorithm timings: 500 vertices, five graphs

Each cell lists the three reported timings in milliseconds, in repetition
order. These figures are rounded to the precision printed by the pilot.

| Configuration | Graph 1 | Graph 2 | Graph 3 | Graph 4 | Graph 5 |
|:---|:---|:---|:---|:---|:---|
| DIJK-MAT-LIN | 0.333, 0.357, 0.349 | 0.371, 0.371, 0.460 | 0.399, 0.353, 0.356 | 0.395, 0.373, 0.359 | 0.321, 0.375, 0.447 |
| DIJK-MAT-HEAP | 0.248, 0.252, 0.238 | 0.294, 0.255, 0.241 | 0.256, 0.254, 0.256 | 0.255, 0.242, 0.268 | 0.301, 0.253, 0.240 |
| DIJK-LST-LIN | 0.570, 0.398, 0.412 | 0.824, 0.648, 0.450 | 0.774, 0.566, 0.485 | 0.624, 0.506, 0.434 | 0.688, 0.591, 0.666 |
| DIJK-LST-HEAP | 0.584, 0.397, 0.369 | 0.558, 0.366, 0.243 | 0.387, 0.243, 0.213 | 0.540, 0.335, 0.226 | 0.358, 0.229, 0.242 |
| BF-MAT | 0.793, 0.787, 0.786 | 0.791, 0.725, 0.750 | 1.007, 1.043, 0.989 | 1.025, 1.016, 0.996 | 1.032, 1.118, 1.025 |
| BF-LST | 1.418, 0.864, 0.698 | 1.050, 0.852, 0.843 | 1.187, 1.120, 2.323 | 1.541, 1.017, 1.104 | 1.464, 1.512, 1.652 |

For the report, calculate the median of each graph's three displayed timings,
then the median and range of those five per-graph medians. These statistics
summarize the rounded output, not the unrounded timer values. All supplied
algorithm runs reported `ok`.
