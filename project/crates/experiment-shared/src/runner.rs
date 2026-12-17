//! Preparing graph problems and running the available algorithm variants.

use std::{
    error::Error,
    hint::black_box,
    path::{Path, PathBuf},
};

use graph_core::{
    algorithms::{
        a_star::a_star::{AstarError, HeapAstar, LinearAstar},
        bellman_ford::BellmanFord,
        dijkstra::{HeapDijkstra, LinearDijkstra},
        experimental::apsp_dijkstra::{HeapDijkstraAPSP, LinearDijkstraAPSP},
        floyd_warshall::FloydWarshall,
    },
    data_model::graphs::{
        AdjacencyListGraph, AdjacencyMatrixGraph, ArcListGraph, Graph, GraphRepresentation,
        VertexId,
    },
    data_model::metrics::AlgorithmMetrics,
    utils::experiments::{
        algorithm_configurations::{
            AlgorithmConfiguration, ExperimentGraphRepresentation, HeuristicScaleFactor,
            VertexSelection,
        },
        algorithm_observer::MetricsAlgorithmObserver,
        arc_orders::{ArcOrder, ordered_arcs},
        graph_generator::RandomGraphGenerator,
        graph_problems::{GraphProblem, GraphProblemGenerator},
    },
};

use crate::output::{MeasurementKind, MeasurementRecord, RunOutput};
use crate::suite::Suite;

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
/// Densities of the RQ2 suite: the common ones plus 30, 40, 60, 70 and 80 percent,
/// which surround the density at which repeated Dijkstra may stop beating Floyd-Warshall.
const RQ2_DENSITIES: [f64; 11] = [
    0.01, 0.05, 0.20, 0.30, 0.40, 0.50, 0.60, 0.70, 0.80, 0.90, 1.0,
];
const SAMPLE_SIZE: u64 = 200;
/// Upper bound of the geometric weight multiplier.
const MAX_WEIGHT_FACTOR: f64 = 1.1;
/// Seed used independently for graphs and problem endpoints.
const RANDOM_SEED: u64 = 42;
/// Single deterministic measurement of logical counters or tracked allocation.
pub const REPETITION_COUNT: u32 = 1;
/// Timed repetitions following an unmeasured warm-up sequence per problem-variant series.
pub const TIMING_REPETITION_COUNT: u32 = 5;

/// Return the size-density matrix of a suite, shared by the three measurement programs.
pub fn experiment_plan(suite: Suite) -> Vec<SampleSettings> {
    let densities: &[f64] = match suite {
        Suite::General | Suite::Rq1 => &DENSITIES,
        Suite::Rq2 => &RQ2_DENSITIES,
    };
    let mut scenarios = Vec::new();
    for vertex_count in VERTEX_COUNTS {
        for &density in densities {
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
///
/// The campaign directory starts with the suite name, then the measurement kind.
pub fn run_experiment_plan<M: Measurement>(
    suite: Suite,
    scenarios: &[SampleSettings],
    repetitions: u32,
    results_root: &Path,
    measurement: &M,
) -> Result<PathBuf, Box<dyn Error>> {
    if scenarios.is_empty() || repetitions == 0 {
        return Err("The plan and repetition count must be nonempty and positive.".into());
    }
    let campaign = RunOutput::new(
        results_root,
        &format!("{}_{}_plan", suite.name(), measurement.kind().name()),
    )?;
    for (index, settings) in scenarios.iter().enumerate() {
        log::info!(
            "Scenario {} of {}: vertices={}, density={}, graphs={}.",
            index + 1,
            scenarios.len(),
            settings.vertex_count,
            settings.density,
            settings.sample_size
        );
        let scenario_root = campaign.directory().join(format!(
            "scenario_{:02}_n{}_density_{}pct",
            index + 1,
            settings.vertex_count,
            settings.density * 100.0
        ));
        run_experiment(suite, *settings, repetitions, &scenario_root, measurement)?;
    }
    Ok(campaign.directory().to_path_buf())
}

/// The measurement supplied by each binary.
pub trait Measurement {
    /// Context used for naming the run and exporting its value and unit.
    fn kind(&self) -> MeasurementKind;
    /// Prepare a problem-variant series once; only timing needs unmeasured invocations.
    fn warm_up(
        &self,
        _run: &mut dyn FnMut(Option<&mut MetricsAlgorithmObserver>) -> Result<(), String>,
    ) -> Result<(), String> {
        Ok(())
    }
    /// Measure one invocation, supplying an observer only for logical counters.
    fn measure(
        &self,
        run: &mut dyn FnMut(Option<&mut MetricsAlgorithmObserver>) -> Result<(), String>,
    ) -> Result<AlgorithmMetrics, String>;
}

/// One scenario's measurement procedure and output, shared by its problem-variant series.
struct SeriesRunner<'a, M: Measurement> {
    measurement: &'a M,
    output: &'a RunOutput,
    kind: MeasurementKind,
    repetitions: u32,
    problem_count: usize,
}

impl<M: Measurement> SeriesRunner<'_, M> {
    /// Run one problem-variant series, including its warm-up and all repetitions.
    fn run(
        &self,
        configuration: AlgorithmConfiguration,
        graph: &PreparedGraphPair,
        problem: &GraphProblem,
        problem_id: usize,
        algorithm_id: &str,
    ) -> Result<(), Box<dyn Error>> {
        log::info!("Running {algorithm_id} for problem {}.", problem_id + 1);
        let mut run = |observer: Option<&mut MetricsAlgorithmObserver>| {
            run_algorithm(
                configuration,
                graph,
                problem.source,
                problem.destination,
                observer,
            )
        };
        let warmup = self.measurement.warm_up(&mut run);
        for repetition in 1..=self.repetitions {
            if self.kind == MeasurementKind::Timing {
                log::info!(
                    "{algorithm_id}: problem {} of {}, timing repetition {repetition}/{}.",
                    problem_id + 1,
                    self.problem_count,
                    self.repetitions
                );
            }
            let measured = match &warmup {
                Ok(()) => self.measurement.measure(&mut run),
                Err(error) => Err(error.clone()),
            };
            let (metrics, success, comments) = match measured {
                Ok(metrics) => (metrics, true, String::new()),
                Err(error) => (AlgorithmMetrics::default(), false, error),
            };
            self.output.write_measurement(&MeasurementRecord {
                problem_id: problem_id as u64,
                algorithm_id: algorithm_id.to_owned(),
                repetition,
                kind: self.kind,
                metrics,
                success,
                comments,
            })?;
        }
        Ok(())
    }
}

/// Run the configured sample and save each repetition.
pub fn run_experiment<M: Measurement>(
    suite: Suite,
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
    // The other binaries regenerate the same sample from these settings.
    let problems = generate_problems(settings)?;
    output.write_problems(&problems)?;

    let mut configurations = Vec::new();
    for &configuration in suite.configurations() {
        let algorithm_id = suite.algorithm_id(configuration);
        if !is_supported(configuration) {
            let reason = "Not implemented yet.";
            log::info!("Skipping {algorithm_id}: {reason}");
            output.write_skipped(&algorithm_id, reason)?;
            continue;
        }

        configurations.push(configuration);
    }

    // Arc lists are needed only by configurations that run on a given arc order.
    let arc_orders: Vec<ArcOrder> = configurations
        .iter()
        .filter_map(|configuration| match configuration {
            AlgorithmConfiguration::BellmanFordArcOrder { order } => Some(*order),
            _ => None,
        })
        .collect();

    let series = SeriesRunner {
        measurement,
        output: &output,
        kind,
        repetitions,
        problem_count: problems.len(),
    };
    for (problem_id, problem) in problems.iter().enumerate() {
        // Build once per problem, outside every measurement, and share across variants.
        // The random order is seeded per problem, so every program builds the same list.
        let arc_order_seed: u64 = settings.problem_seed.wrapping_add(problem_id as u64);
        let graph =
            PreparedGraphPair::new(problem).with_arc_orders(problem, &arc_orders, arc_order_seed);
        for &configuration in &configurations {
            let algorithm_id = suite.algorithm_id(configuration);
            series.run(configuration, &graph, problem, problem_id, &algorithm_id)?;
        }
        log::info!(
            "Completed problem {} of {}.",
            problem_id + 1,
            problems.len()
        );
    }
    Ok(output.directory().to_path_buf())
}

/// Generate the graphs and their associated problems.
pub fn generate_problems(settings: SampleSettings) -> Result<Vec<GraphProblem>, String> {
    if settings.sample_size == 0 {
        return Err("The sample must contain at least one graph.".to_owned());
    }

    let mut graph_generator = RandomGraphGenerator::new(settings.graph_seed);
    let mut problem_generator = GraphProblemGenerator::new(settings.problem_seed);
    let graphs = graph_generator
        .random_graph_sample(
            settings.sample_size,
            settings.vertex_count,
            settings.density,
            Some(settings.max_weight_factor),
        )
        .map_err(|error| format!("{error:?}"))?;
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
        AlgorithmConfiguration::Dijkstra { .. }
            | AlgorithmConfiguration::BellmanFord { .. }
            | AlgorithmConfiguration::AStar { .. }
            | AlgorithmConfiguration::FloydWarshall
            | AlgorithmConfiguration::DijkstraApsp { .. }
            | AlgorithmConfiguration::BellmanFordArcOrder { .. }
    )
}

/// Both representations of a problem, built before measurements begin.
///
/// Arc lists, one per requested arc order, are added by `with_arc_orders`.
pub struct PreparedGraphPair {
    pub list: AdjacencyListGraph,
    pub matrix: AdjacencyMatrixGraph,
    arc_lists: Vec<(ArcOrder, ArcListGraph)>,
}

impl PreparedGraphPair {
    /// Build the representations used by the currently available algorithms.
    pub fn new(problem: &GraphProblem) -> Self {
        Self {
            list: AdjacencyListGraph::from_definition(&problem.graph_definition),
            matrix: AdjacencyMatrixGraph::from_definition(&problem.graph_definition),
            arc_lists: Vec::new(),
        }
    }

    /// Build an arc list for each order. `seed` is used only by the random order.
    pub fn with_arc_orders(
        mut self,
        problem: &GraphProblem,
        orders: &[ArcOrder],
        seed: u64,
    ) -> Self {
        for &order in orders {
            let arcs = ordered_arcs(&problem.graph_definition, order, problem.source, seed);
            self.arc_lists.push((
                order,
                ArcListGraph::from_definition_with_arcs(&problem.graph_definition, arcs),
            ));
        }
        self
    }

    /// The arc list built for `order`, if one was requested.
    fn arc_list(&self, order: ArcOrder) -> Option<&ArcListGraph> {
        self.arc_lists
            .iter()
            .find(|(candidate, _)| *candidate == order)
            .map(|(_, graph)| graph)
    }
}

/// Run an available configuration, optionally counting its operations.
pub fn run_algorithm(
    configuration: AlgorithmConfiguration,
    graph: &PreparedGraphPair,
    source: VertexId,
    destination: VertexId,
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
        AlgorithmConfiguration::AStar {
            representation: List,
            selection,
            heuristic_scale_factor,
        } => run_astar(
            &graph.list,
            source,
            destination,
            selection,
            heuristic_scale_factor,
            observer,
        ),
        AlgorithmConfiguration::AStar {
            representation: Matrix,
            selection,
            heuristic_scale_factor,
        } => run_astar(
            &graph.matrix,
            source,
            destination,
            selection,
            heuristic_scale_factor,
            observer,
        ),
        AlgorithmConfiguration::FloydWarshall => run_floyd_warshall(&graph.matrix, observer),
        AlgorithmConfiguration::BellmanFordArcOrder { order } => {
            let arc_list = graph
                .arc_list(order)
                .ok_or_else(|| format!("No arc list was prepared for {order:?}."))?;
            run_bellman_ford(arc_list, source, observer)
        }
        AlgorithmConfiguration::DijkstraApsp {
            representation: List,
            selection,
        } => run_dijkstra_apsp(&graph.list, selection, observer),
        AlgorithmConfiguration::DijkstraApsp {
            representation: Matrix,
            selection,
        } => run_dijkstra_apsp(&graph.matrix, selection, observer),
    }
}

/// Run one of the two Dijkstra implementations, preserving negative-weight errors.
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
    black_box(result)
        .map(|_| ())
        .map_err(|error| format!("{error:?}"))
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

/// Run A* with the configured selection method and scaled Euclidean heuristic.
fn run_astar<R: GraphRepresentation>(
    graph: &Graph<R>,
    source: VertexId,
    destination: VertexId,
    selection: VertexSelection,
    heuristic_scale_factor: HeuristicScaleFactor,
    observer: Option<&mut MetricsAlgorithmObserver>,
) -> Result<(), String> {
    let heuristic = heuristic_scale_factor.create_heuristic();
    let result = match (selection, observer) {
        (VertexSelection::Linear, None) => {
            LinearAstar::run(black_box(graph), source, destination, &heuristic)
        }
        (VertexSelection::Heap, None) => {
            HeapAstar::run(black_box(graph), source, destination, &heuristic)
        }
        (VertexSelection::Linear, Some(observer)) => LinearAstar::run_with_metrics(
            black_box(graph),
            source,
            destination,
            &heuristic,
            observer,
        ),
        (VertexSelection::Heap, Some(observer)) => {
            HeapAstar::run_with_metrics(black_box(graph), source, destination, &heuristic, observer)
        }
    };
    match black_box(result) {
        // An unreachable target is a valid search result, so retain its measurements.
        Ok(_) | Err(AstarError::PathNotFound) => Ok(()),
        Err(AstarError::MissingCoordinates) => Err("A* requires vertex coordinates.".to_owned()),
        Err(AstarError::DistanceOverflow) => Err("A* distance overflow.".to_owned()),
    }
}

/// Run all-pairs Dijkstra with the chosen selection method, preserving negative-weight errors.
fn run_dijkstra_apsp<R: GraphRepresentation>(
    graph: &Graph<R>,
    selection: VertexSelection,
    observer: Option<&mut MetricsAlgorithmObserver>,
) -> Result<(), String> {
    let result = match (selection, observer) {
        (VertexSelection::Linear, None) => LinearDijkstraAPSP::run(black_box(graph)),
        (VertexSelection::Heap, None) => HeapDijkstraAPSP::run(black_box(graph)),
        (VertexSelection::Linear, Some(observer)) => {
            LinearDijkstraAPSP::run_with_metrics(black_box(graph), observer)
        }
        (VertexSelection::Heap, Some(observer)) => {
            HeapDijkstraAPSP::run_with_metrics(black_box(graph), observer)
        }
    };
    black_box(result)
        .map(|_| ())
        .map_err(|error| format!("{error:?}"))
}

/// Run Floyd–Warshall, preserving negative-cycle and distance-overflow errors.
fn run_floyd_warshall(
    graph: &AdjacencyMatrixGraph,
    observer: Option<&mut MetricsAlgorithmObserver>,
) -> Result<(), String> {
    let result = match observer {
        None => FloydWarshall::run(black_box(graph)),
        Some(observer) => FloydWarshall::run_with_metrics(black_box(graph), observer),
    };
    black_box(result)
        .map(|_| ())
        .map_err(|error| format!("{error:?}"))
}

#[cfg(test)]
mod tests {
    use graph_core::utils::experiments::{
        algorithm_configurations::{ALGORITHM_CONFIGURATIONS, AlgorithmConfiguration},
        algorithm_observer::{AlgorithmObserver, MetricsAlgorithmObserver},
    };

    use super::{
        Measurement, PreparedGraphPair, SampleSettings, experiment_plan, generate_problems,
        is_supported, run_algorithm, run_experiment_plan,
    };
    use crate::output::MeasurementKind;
    use crate::suite::Suite;
    use graph_core::data_model::metrics::AlgorithmMetrics;

    /// The common plan must contain every retained size-density pair exactly once.
    #[test]
    fn experiment_plan_matches_report_two_scope() {
        let scenarios = experiment_plan(Suite::General);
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

    /// Every configured variant must execute both with and without logical counters.
    #[test]
    fn all_configurations_run_with_and_without_metrics() {
        let problems = generate_problems(settings()).unwrap();
        for problem in problems {
            let graph = PreparedGraphPair::new(&problem);
            for configuration in ALGORITHM_CONFIGURATIONS {
                assert!(is_supported(configuration), "{}", configuration.id());
                run_algorithm(
                    configuration,
                    &graph,
                    problem.source,
                    problem.destination,
                    None,
                )
                .unwrap_or_else(|error| panic!("{}: {error}", configuration.id()));

                let mut observer = MetricsAlgorithmObserver::default();
                run_algorithm(
                    configuration,
                    &graph,
                    problem.source,
                    problem.destination,
                    Some(&mut observer),
                )
                .unwrap_or_else(|error| panic!("{}: {error}", configuration.id()));
            }
        }
    }

    /// Exhausting a disconnected search must retain successful measurement status and counters.
    #[test]
    fn astar_accepts_unreachable_destinations() {
        let mut sample_settings = settings();
        sample_settings.density = 0.0;
        let problems = generate_problems(sample_settings).unwrap();
        for problem in problems {
            assert!(!problem.destination_accessible);
            let graph = PreparedGraphPair::new(&problem);
            for configuration in ALGORITHM_CONFIGURATIONS {
                if !matches!(configuration, AlgorithmConfiguration::AStar { .. }) {
                    continue;
                }
                run_algorithm(
                    configuration,
                    &graph,
                    problem.source,
                    problem.destination,
                    None,
                )
                .unwrap_or_else(|error| panic!("{}: {error}", configuration.id()));

                let mut observer = MetricsAlgorithmObserver::default();
                run_algorithm(
                    configuration,
                    &graph,
                    problem.source,
                    problem.destination,
                    Some(&mut observer),
                )
                .unwrap_or_else(|error| panic!("{}: {error}", configuration.id()));
                assert_eq!(
                    observer.finalize().unwrap().expanded_vertices_count,
                    Some(1),
                    "{}",
                    configuration.id()
                );
            }
        }
    }

    /// Missing coordinates remain an error rather than a successful unsuccessful search.
    #[test]
    fn astar_preserves_missing_coordinate_errors() {
        let problems = generate_problems(settings()).unwrap();
        for mut problem in problems {
            for vertex in &mut problem.graph_definition.vertices {
                vertex.coords = None;
            }
            let graph = PreparedGraphPair::new(&problem);
            for configuration in ALGORITHM_CONFIGURATIONS {
                if !matches!(configuration, AlgorithmConfiguration::AStar { .. }) {
                    continue;
                }
                let mut observer = MetricsAlgorithmObserver::default();
                for observer in [None, Some(&mut observer)] {
                    let error = run_algorithm(
                        configuration,
                        &graph,
                        problem.source,
                        problem.destination,
                        observer,
                    )
                    .expect_err("Missing coordinates must invalidate the measurement.");
                    assert_eq!(error, "A* requires vertex coordinates.");
                }
            }
        }
    }

    /// Measurement that only runs the algorithm once, for directory-naming tests.
    struct Probe;

    impl Measurement for Probe {
        fn kind(&self) -> MeasurementKind {
            MeasurementKind::Logic
        }

        fn measure(
            &self,
            run: &mut dyn FnMut(Option<&mut MetricsAlgorithmObserver>) -> Result<(), String>,
        ) -> Result<AlgorithmMetrics, String> {
            run(None)?;
            Ok(AlgorithmMetrics::default())
        }
    }

    /// The campaign directory starts with the suite name, then the measurement kind.
    #[test]
    fn campaign_directory_starts_with_the_suite_name() {
        let root = std::env::temp_dir().join(format!("suite-naming-{}", std::process::id()));
        let directory =
            run_experiment_plan(Suite::General, &[settings()], 1, &root, &Probe).unwrap();

        let name = directory.file_name().unwrap().to_str().unwrap().to_owned();
        std::fs::remove_dir_all(&root).unwrap();
        assert!(name.starts_with("general_logic_plan_"), "{name}");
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
}
