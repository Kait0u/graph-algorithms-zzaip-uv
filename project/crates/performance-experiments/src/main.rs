use std::time::Instant;

use graph_core::{
    algorithms::dijkstra::HeapDijkstra,
    data_model::{graphs::AdjacencyListGraph, metrics},
    utils::experiments::{
        algorithm_observer::{self, AlgorithmObserver, MetricsAlgorithmObserver},
        graph_generator::RandomGraphGenerator,
        graph_problems::{GraphProblem, GraphProblemGenerator},
    },
};
use log::info;

fn main() {
    logging_config::configure_logging();

    info!("performance-experiments");

    let mut ggen = RandomGraphGenerator::new(42);
    let mut pgen = GraphProblemGenerator::new(42);

    let sample = ggen.random_graph_sample(200, 200, 0.5, Some(1.1));
    let problems: Vec<GraphProblem> = {
        info!("Generating problems...");
        let mut result: Vec<GraphProblem> = Vec::new();
        for (idx, graph_definition) in sample.iter().enumerate() {
            result.push(pgen.random_problem(graph_definition.clone()));
            info!("Generated problem {} of 200.", idx + 1);
        }
        result
    };

    problems.iter().enumerate().for_each(|(idx, problem)| {
        info!("Run #{:0>3}", idx);

        let g = AdjacencyListGraph::from_definition(&problem.graph_definition);

        info!("Time test...");
        let start = Instant::now();
        HeapDijkstra::run(&g, problem.source);
        let elapsed = start.elapsed();
        info!("Took {}ns.", elapsed.as_nanos());

        info!("Metered run...");
        let mut algorithm_observer = MetricsAlgorithmObserver::default();
        HeapDijkstra::run_with_metrics(&g, problem.source, &mut algorithm_observer);
        let metrics = algorithm_observer.finalize().unwrap();
        info!("Metrics: {:?}", metrics);
    });
}
