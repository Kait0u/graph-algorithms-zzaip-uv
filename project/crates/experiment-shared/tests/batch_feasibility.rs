//! Opt-in dense-batch timing pilots for the Report 2 experiment plan.

use std::time::{Duration, Instant};

use experiment_shared::runner::{PreparedGraphPair, run_algorithm};
use graph_core::utils::experiments::{
    algorithm_configurations::{
        AlgorithmConfiguration, BF_LST, BF_MAT, DIJK_LST_HEAP, DIJK_LST_LIN, DIJK_MAT_HEAP,
        DIJK_MAT_LIN,
    },
    graph_generator::RandomGraphGenerator,
    graph_problems::GraphProblemGenerator,
};

const DENSITY: f64 = 1.0;
const MAX_WEIGHT_FACTOR: f64 = 1.1;
const GRAPH_SEED: u64 = 42;
const PROBLEM_SEED: u64 = 42;
const REPETITIONS: u32 = 3;
const VERTEX_COUNT_500: u16 = 500;
const VERTEX_COUNT_1000: u16 = 1_000;
const ESTIMATE_BATCH_SIZE_200: u64 = 200;
const ESTIMATE_BATCH_SIZE_1000: u64 = 1_000;
const BATCH_SIZE_1: u64 = 1;
const BATCH_SIZE_5: u64 = 5;
const MILLISECONDS_PER_SECOND: f64 = 1_000.0;

const CONFIGURATIONS: [AlgorithmConfiguration; 6] = [
    DIJK_MAT_LIN,
    DIJK_MAT_HEAP,
    DIJK_LST_LIN,
    DIJK_LST_HEAP,
    BF_MAT,
    BF_LST,
];

/// Time graph generation, task preparation and available algorithm runs.
fn run_batch_pilot(vertex_count: u16, sample_size: u64, target_size: u64) {
    let mut graph_generator = RandomGraphGenerator::new(GRAPH_SEED);
    let mut problem_generator = GraphProblemGenerator::new(PROBLEM_SEED);
    let pilot_start = Instant::now();

    println!(
        "\nDense batch pilot: vertices={vertex_count}, graphs={sample_size}, density={DENSITY:.0}, \
         repetitions={REPETITIONS}, graph_seed={GRAPH_SEED}, problem_seed={PROBLEM_SEED}, \
         max_weight_factor={MAX_WEIGHT_FACTOR}"
    );
    println!("Status on representation rows identifies the algorithm configuration.");
    println!(
        "{:<22} {:>7} {:>8} {:>12} {:>14}",
        "Phase / configuration", "Graph", "Repeat", "Time (ms)", "Status"
    );

    let generation_start = Instant::now();
    let graphs = graph_generator.random_graph_sample(
        sample_size,
        vertex_count,
        DENSITY,
        Some(MAX_WEIGHT_FACTOR),
    );
    let generation = generation_start.elapsed();
    print_timing("Generate batch", None, None, generation, "ok");

    let preparation_start = Instant::now();
    let problems = graphs
        .into_iter()
        .map(|graph| problem_generator.random_problem(graph))
        .collect::<Vec<_>>();
    let preparation = preparation_start.elapsed();
    print_timing("Prepare problems", None, None, preparation, "ok");

    let mut algorithm_duration = Duration::ZERO;
    let mut representation_duration = Duration::ZERO;
    let mut failures = Vec::new();

    for configuration in CONFIGURATIONS {
        let configuration_name = configuration.id();

        for (index, problem) in problems.iter().enumerate() {
            let representation_start = Instant::now();
            let graph = PreparedGraphPair::new(problem);
            let representation_time = representation_start.elapsed();
            representation_duration += representation_time;
            print_timing(
                "Build representations",
                Some(index + 1),
                None,
                representation_time,
                &configuration_name,
            );

            for repetition in 1..=REPETITIONS {
                let algorithm_start = Instant::now();
                let result = run_algorithm(
                    configuration,
                    &graph,
                    problem.source,
                    problem.destination,
                    None,
                );
                let elapsed = algorithm_start.elapsed();
                algorithm_duration += elapsed;

                match result {
                    Ok(()) => print_timing(
                        &configuration_name,
                        Some(index + 1),
                        Some(repetition),
                        elapsed,
                        "ok",
                    ),
                    Err(error) => {
                        print_timing(
                            &configuration_name,
                            Some(index + 1),
                            Some(repetition),
                            elapsed,
                            "FAILED",
                        );
                        failures.push(format!(
                            "{configuration_name}, graph {}, repetition {repetition}: {error}",
                            index + 1
                        ));
                    }
                }
            }
        }
    }

    let total = pilot_start.elapsed();
    let preparation_total = generation + preparation;
    let factor = target_size as f64 / sample_size as f64;

    println!("\nPhase totals:");
    print_timing("Generation", None, None, generation, "ok");
    print_timing("Problem preparation", None, None, preparation, "ok");
    print_timing("Representations", None, None, representation_duration, "ok");
    print_timing("Algorithm runs", None, None, algorithm_duration, "ok");
    print_timing(
        "Total pilot",
        None,
        None,
        total,
        if failures.is_empty() { "ok" } else { "FAILED" },
    );

    if failures.is_empty() {
        println!(
            "\nRough linear estimates for {target_size} graphs at {vertex_count} vertices \
             (scale factor {factor:.1}):"
        );
        println!(
            "  Generation and problem preparation: {:.3} s",
            preparation_total.as_secs_f64() * factor
        );
        println!(
            "  Representation building:            {:.3} s",
            representation_duration.as_secs_f64() * factor
        );
        println!(
            "  Six algorithms, {REPETITIONS} repetitions: {:.3} s",
            algorithm_duration.as_secs_f64() * factor
        );
        println!(
            "  Sum of measured phases:              {:.3} s",
            (preparation_total + representation_duration + algorithm_duration).as_secs_f64()
                * factor
        );
        println!(
            "  Estimates assume constant per-graph cost; they exclude printing, CSV output and \
             separate metrics runs, and do not estimate peak memory."
        );
        println!(
            "  The pilot does not establish statistical sufficiency or measure A* or Floyd–Warshall."
        );
    } else {
        println!("\nNo extrapolation: one or more algorithm runs failed.");
    }

    for failure in &failures {
        eprintln!("Pilot failure: {failure}");
    }
    assert!(
        failures.is_empty(),
        "{} algorithm runs failed",
        failures.len()
    );
}

/// Print a consistently formatted timing for a pilot phase or algorithm run.
fn print_timing(
    phase: &str,
    graph: Option<usize>,
    repetition: Option<u32>,
    elapsed: Duration,
    status: &str,
) {
    let graph_label = graph.map_or_else(|| "-".to_owned(), |value| value.to_string());
    let repetition_label = repetition.map_or_else(|| "-".to_owned(), |value| value.to_string());
    println!(
        "{phase:<22} {graph_label:>7} {repetition_label:>8} {:>12.3} {status:>14}",
        elapsed.as_secs_f64() * MILLISECONDS_PER_SECOND
    );
}

/// Measure a dense graph with 500 vertices.
#[test]
#[ignore = "resource-intensive pilot; run explicitly in release mode"]
fn vertices_500_one_graph() {
    run_batch_pilot(VERTEX_COUNT_500, BATCH_SIZE_1, ESTIMATE_BATCH_SIZE_200);
}

/// Measure a batch of five dense graphs with 500 vertices.
#[test]
#[ignore = "resource-intensive pilot; run explicitly in release mode"]
fn vertices_500_five_graphs() {
    run_batch_pilot(VERTEX_COUNT_500, BATCH_SIZE_5, ESTIMATE_BATCH_SIZE_200);
}

/// Measure a dense graph with 1,000 vertices.
#[test]
#[ignore = "resource-intensive pilot; run explicitly in release mode"]
fn vertices_1000_one_graph() {
    run_batch_pilot(VERTEX_COUNT_1000, BATCH_SIZE_1, ESTIMATE_BATCH_SIZE_1000);
}

/// Measure a batch of five dense graphs with 1,000 vertices.
#[test]
#[ignore = "resource-intensive pilot; run explicitly in release mode"]
fn vertices_1000_five_graphs() {
    run_batch_pilot(VERTEX_COUNT_1000, BATCH_SIZE_5, ESTIMATE_BATCH_SIZE_1000);
}
