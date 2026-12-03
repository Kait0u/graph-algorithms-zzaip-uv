//! Preparing graph problems and running the available algorithm variants.

use std::{
    error::Error,
    hint::black_box,
    path::{Path, PathBuf},
};

use graph_core::{
    algorithms::{
        bellman_ford::BellmanFord,
        dijkstra::{HeapDijkstra, LinearDijkstra},
    },
    data_model::graphs::{
        AdjacencyListGraph, AdjacencyMatrixGraph, Graph, GraphRepresentation, VertexId,
    },
    data_model::metrics::{AlgorithmExecutionMetrics, AlgorithmMetrics},
    utils::experiments::{
        algorithm_configurations::{
            ALGORITHM_CONFIGURATIONS, AlgorithmConfiguration, ExperimentGraphRepresentation,
            VertexSelection,
        },
        algorithm_observer::{AlgorithmObserver, MetricsAlgorithmObserver},
        graph_generator::RandomGraphGenerator,
        graph_problems::{GraphProblem, GraphProblemGenerator},
    },
};

use crate::output::{MeasurementKind, MeasurementRecord, RunOutput};

/// Everything needed to generate one sample.
#[derive(Clone, Copy, Debug)]
pub struct SampleSettings {
    pub sample_size: u64,
    pub vertex_count: u16,
    pub density: f64,
    pub max_weight_factor: f64,
    pub graph_seed: u64,
    pub problem_seed: u64,
}

/// Graph sizes retained after the Report 2 feasibility pilot.
const VERTEX_COUNTS: [u16; 5] = [25, 50, 100, 250, 500];
/// Density levels retained from the Report 1 plan.
const DENSITIES: [f64; 6] = [0.01, 0.05, 0.20, 0.50, 0.90, 1.0];
const SAMPLE_SIZE: u64 = 200;
/// Upper bound of the geometric weight multiplier.
const MAX_WEIGHT_FACTOR: f64 = 1.1;
/// Seed used independently for graphs and problem endpoints.
const RANDOM_SEED: u64 = 42;
pub const REPETITION_COUNT: u32 = 3;

/// Return the common size-density matrix used by both measurement programs.
pub fn experiment_plan() -> Vec<SampleSettings> {
    let mut scenarios = Vec::new();
    for vertex_count in VERTEX_COUNTS {
        for density in DENSITIES {
            scenarios.push(SampleSettings {
                sample_size: SAMPLE_SIZE,
                vertex_count,
                density,
                max_weight_factor: MAX_WEIGHT_FACTOR,
                graph_seed: RANDOM_SEED,
                problem_seed: RANDOM_SEED,
            });
        }
    }
    scenarios
}

/// Execute scenarios sequentially, preserving independent output for each one.
pub fn run_experiment_plan<M: Measurement>(
    scenarios: &[SampleSettings],
    repetitions: u32,
    results_root: &Path,
    measurement: &M,
) -> Result<PathBuf, Box<dyn Error>> {
    if scenarios.is_empty() || repetitions == 0 {
        return Err("The plan and repetition count must be nonempty and positive.".into());
    }
    let campaign = RunOutput::new(results_root, &format!("{}_plan", measurement.kind().name()))?;
    for (index, settings) in scenarios.iter().enumerate() {
        log::info!(
            "Scenario {} of {}: vertices={}, density={}, graphs={}.",
            index + 1,
            scenarios.len(),
            settings.vertex_count,
            settings.density,
            settings.sample_size
        );
        let scenario_root = campaign
            .directory()
            .join(format!("scenario_{:02}", index + 1));
        run_experiment(*settings, repetitions, &scenario_root, measurement)?;
    }
    Ok(campaign.directory().to_path_buf())
}

/// The measurement supplied by each binary.
pub trait Measurement {
    /// Context used for naming the run and exporting its value and unit.
    fn kind(&self) -> MeasurementKind;
    /// Whether to run an additional operation-count measurement.
    fn collect_logic_metrics(&self) -> bool;
    /// Measure one algorithm invocation.
    fn measure(
        &self,
        run: &mut dyn FnMut() -> Result<(), String>,
    ) -> Result<AlgorithmExecutionMetrics, String>;
}

/// Run the configured sample and save each repetition.
pub fn run_experiment<M: Measurement>(
    settings: SampleSettings,
    repetitions: u32,
    results_root: &Path,
    measurement: &M,
) -> Result<PathBuf, Box<dyn Error>> {
    if repetitions == 0 {
        return Err("The repetition count must be positive.".into());
    }

    let kind = measurement.kind();
    let output = RunOutput::new(results_root, kind.name())?;
    output.write_metadata(settings, repetitions, kind.name())?;

    // Keep the same problems alive while every available algorithm is tested.
    // The other binary regenerates the same sample from these settings.
    let problems = generate_problems(settings)?;
    output.write_problems(&problems)?;

    for &configuration in &ALGORITHM_CONFIGURATIONS {
        let algorithm_id = configuration.id();
        if !is_supported(configuration) {
            let reason = "Not implemented yet.";
            log::info!("Skipping {algorithm_id}: {reason}");
            output.write_skipped(&algorithm_id, reason)?;
            continue;
        }

        log::info!("Running {algorithm_id}.");
        for (problem_id, problem) in problems.iter().enumerate() {
            // Building the representations is deliberately outside the measurements.
            let graph = PreparedGraphPair::new(problem);
            for repetition in 1..=repetitions {
                let mut run = || run_algorithm(configuration, &graph, problem.source, None);
                let measured = measurement.measure(&mut run);
                let mut metrics = AlgorithmMetrics::default();
                let mut comments = String::new();
                let mut success = false;
                if let Ok(execution) = &measured {
                    metrics.execution = *execution;
                    if measurement.collect_logic_metrics() {
                        // Counting changes the algorithm's work, so don't include it in the timing.
                        let mut observer = MetricsAlgorithmObserver::default();
                        match run_algorithm(
                            configuration,
                            &graph,
                            problem.source,
                            Some(&mut observer),
                        ) {
                            Ok(()) => {
                                metrics.logic = observer.finalize();
                                success = true;
                            }
                            Err(error) => comments = error,
                        }
                    } else {
                        success = true;
                    }
                } else if let Err(error) = measured {
                    comments = error;
                }
                if !success {
                    // A failed counter run also invalidates the timing row.
                    metrics.execution = AlgorithmExecutionMetrics::default();
                }
                output.write_measurement(&MeasurementRecord {
                    problem_id: problem_id as u64,
                    algorithm_id: algorithm_id.clone(),
                    repetition,
                    kind,
                    metrics,
                    success,
                    comments,
                })?;
            }
            log::info!(
                "{algorithm_id}: problem {} of {}.",
                problem_id + 1,
                problems.len()
            );
        }
    }
    Ok(output.directory().to_path_buf())
}

/// Generate the graphs and their associated problems.
pub fn generate_problems(settings: SampleSettings) -> Result<Vec<GraphProblem>, String> {
    if settings.sample_size == 0 || settings.vertex_count < 2 {
        return Err("The sample must contain graphs with at least two vertices.".to_owned());
    }
    if !settings.density.is_finite() || !(0.0..=1.0).contains(&settings.density) {
        return Err("Density must be between zero and one.".to_owned());
    }
    if !settings.max_weight_factor.is_finite() || settings.max_weight_factor < 1.0 {
        return Err("The maximum weight factor must be at least one.".to_owned());
    }

    let mut graph_generator = RandomGraphGenerator::new(settings.graph_seed);
    let mut problem_generator = GraphProblemGenerator::new(settings.problem_seed);
    let graphs = graph_generator.random_graph_sample(
        settings.sample_size,
        settings.vertex_count,
        settings.density,
        Some(settings.max_weight_factor),
    );
    let mut problems = Vec::with_capacity(graphs.len());
    log::info!("Generating {} problems...", settings.sample_size);
    for (index, graph) in graphs.into_iter().enumerate() {
        problems.push(problem_generator.random_problem(graph));
        log::info!(
            "Generated problem {} of {}.",
            index + 1,
            settings.sample_size
        );
    }
    Ok(problems)
}

/// Whether the implementation behind a planned configuration is available.
pub fn is_supported(configuration: AlgorithmConfiguration) -> bool {
    matches!(
        configuration,
        AlgorithmConfiguration::Dijkstra { .. } | AlgorithmConfiguration::BellmanFord { .. }
    )
}

/// Both representations of a problem, built before measurements begin.
pub struct PreparedGraphPair {
    pub list: AdjacencyListGraph,
    pub matrix: AdjacencyMatrixGraph,
}

impl PreparedGraphPair {
    /// Build the representations used by the currently available algorithms.
    pub fn new(problem: &GraphProblem) -> Self {
        Self {
            list: AdjacencyListGraph::from_definition(&problem.graph_definition),
            matrix: AdjacencyMatrixGraph::from_definition(&problem.graph_definition),
        }
    }
}

/// Run an available configuration, optionally counting its operations.
pub fn run_algorithm(
    configuration: AlgorithmConfiguration,
    graph: &PreparedGraphPair,
    source: VertexId,
    observer: Option<&mut MetricsAlgorithmObserver>,
) -> Result<(), String> {
    use ExperimentGraphRepresentation::{List, Matrix};

    match configuration {
        AlgorithmConfiguration::Dijkstra {
            representation: List,
            selection,
        } => run_dijkstra(&graph.list, source, selection, observer),
        AlgorithmConfiguration::Dijkstra {
            representation: Matrix,
            selection,
        } => run_dijkstra(&graph.matrix, source, selection, observer),
        AlgorithmConfiguration::BellmanFord {
            representation: List,
        } => run_bellman_ford(&graph.list, source, observer),
        AlgorithmConfiguration::BellmanFord {
            representation: Matrix,
        } => run_bellman_ford(&graph.matrix, source, observer),
        _ => Err(format!("{} is not implemented yet.", configuration.id())),
    }
}

/// Run one of the two Dijkstra implementations.
fn run_dijkstra<R: GraphRepresentation>(
    graph: &Graph<R>,
    source: VertexId,
    selection: VertexSelection,
    observer: Option<&mut MetricsAlgorithmObserver>,
) -> Result<(), String> {
    let result = match (selection, observer) {
        (VertexSelection::Linear, None) => LinearDijkstra::run(black_box(graph), source),
        (VertexSelection::Heap, None) => HeapDijkstra::run(black_box(graph), source),
        (VertexSelection::Linear, Some(observer)) => {
            LinearDijkstra::run_with_metrics(black_box(graph), source, observer)
        }
        (VertexSelection::Heap, Some(observer)) => {
            HeapDijkstra::run_with_metrics(black_box(graph), source, observer)
        }
    };
    black_box(result);
    Ok(())
}

/// Run Bellman–Ford, preserving negative-cycle errors.
fn run_bellman_ford<R: GraphRepresentation>(
    graph: &Graph<R>,
    source: VertexId,
    observer: Option<&mut MetricsAlgorithmObserver>,
) -> Result<(), String> {
    let result = match observer {
        None => BellmanFord::run(black_box(graph), source),
        Some(observer) => BellmanFord::run_with_metrics(black_box(graph), source, observer),
    };
    black_box(result)
        .map(|_| ())
        .map_err(|error| format!("{error:?}"))
}

#[cfg(test)]
mod tests {
    use std::{
        cell::Cell,
        fs,
        path::PathBuf,
        time::{Duration, SystemTime, UNIX_EPOCH},
    };

    use super::{
        AlgorithmExecutionMetrics, Measurement, MeasurementKind, SampleSettings, experiment_plan,
        generate_problems, run_experiment, run_experiment_plan,
    };

    /// The common plan must contain every retained size-density pair exactly once.
    #[test]
    fn experiment_plan_matches_report_two_scope() {
        let scenarios = experiment_plan();
        assert_eq!(scenarios.len(), 30);
        for vertex_count in [25, 50, 100, 250, 500] {
            for density in [0.01, 0.05, 0.20, 0.50, 0.90, 1.0] {
                assert_eq!(
                    scenarios
                        .iter()
                        .filter(|settings| {
                            settings.vertex_count == vertex_count && settings.density == density
                        })
                        .count(),
                    1
                );
            }
        }
        assert!(scenarios.iter().all(|settings| {
            settings.sample_size == 200
                && settings.graph_seed == 42
                && settings.problem_seed == 42
                && settings.max_weight_factor == 1.1
        }));
    }

    /// Separate scenario roots must retain measurements even with identical settings.
    #[test]
    fn experiment_plan_preserves_each_scenario() {
        let root = test_root();
        let measurement = TestMeasurement {
            calls: Cell::new(0),
        };
        let directory =
            run_experiment_plan(&[settings(), settings()], 1, &root, &measurement).unwrap();
        for scenario_name in ["scenario_01", "scenario_02"] {
            let runs = fs::read_dir(directory.join(scenario_name))
                .unwrap()
                .collect::<Vec<_>>();
            assert_eq!(runs.len(), 1);
            assert!(
                runs[0]
                    .as_ref()
                    .unwrap()
                    .path()
                    .join("measurements.csv")
                    .exists()
            );
        }
        assert_eq!(measurement.calls.get(), 24);
        fs::remove_dir_all(root).unwrap();
    }

    struct TestMeasurement {
        calls: Cell<u32>,
    }

    impl Measurement for TestMeasurement {
        /// Use the same CSV format as timing measurements.
        fn kind(&self) -> MeasurementKind {
            MeasurementKind::Timing
        }

        /// Include the separate counter run in these tests.
        fn collect_logic_metrics(&self) -> bool {
            true
        }

        /// Fail the first measurement, then run the rest normally.
        fn measure(
            &self,
            run: &mut dyn FnMut() -> Result<(), String>,
        ) -> Result<AlgorithmExecutionMetrics, String> {
            self.calls.set(self.calls.get() + 1);
            if self.calls.get() == 1 {
                return Err("Expected test failure".to_owned());
            }
            run()?;
            Ok(AlgorithmExecutionMetrics {
                wall_clock_time: Some(Duration::from_nanos(1)),
                auxiliary_memory_bytes: None,
            })
        }
    }

    /// Identical seeds must reproduce the graphs, endpoints and reachability flags.
    #[test]
    fn matching_seeds_generate_matching_problems() {
        let settings = settings();
        let first = generate_problems(settings).unwrap();
        let second = generate_problems(settings).unwrap();
        assert_eq!(first.len(), second.len());
        for (left, right) in first.iter().zip(&second) {
            assert_eq!(left.source, right.source);
            assert_eq!(left.destination, right.destination);
            assert_eq!(left.destination_accessible, right.destination_accessible);
            assert_eq!(left.graph_definition, right.graph_definition);
        }
    }

    /// Record a failed measurement and continue with the remaining repetitions.
    #[test]
    fn experiment_records_repetitions_skips_and_failures() {
        let root = test_root();
        let measurement = TestMeasurement {
            calls: Cell::new(0),
        };
        let directory = run_experiment(settings(), 3, &root, &measurement).unwrap();
        let measurements = fs::read_to_string(directory.join("measurements.csv")).unwrap();
        let skipped = fs::read_to_string(directory.join("skipped.csv")).unwrap();
        let problems = fs::read_to_string(directory.join("problems.csv")).unwrap();
        assert_eq!(measurement.calls.get(), 36);
        assert_eq!(measurements.lines().count(), 37);
        assert!(measurements.contains("Expected test failure"));
        assert_eq!(skipped.lines().count(), 22);
        assert_eq!(problems.lines().count(), 3);
        fs::remove_dir_all(root).unwrap();
    }

    /// Two four-vertex graphs for runner tests.
    fn settings() -> SampleSettings {
        SampleSettings {
            sample_size: 2,
            vertex_count: 4,
            density: 0.5,
            max_weight_factor: 1.1,
            graph_seed: 42,
            problem_seed: 42,
        }
    }

    /// Give each test run its own output directory.
    fn test_root() -> PathBuf {
        let timestamp = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../target")
            .join(format!(
                "experiment-shared-test-{}-{timestamp}",
                std::process::id()
            ))
    }
}
