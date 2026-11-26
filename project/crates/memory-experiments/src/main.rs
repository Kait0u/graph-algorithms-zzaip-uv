use std::hint::black_box;

use graph_core::{
    algorithms::dijkstra::HeapDijkstra,
    data_model::graphs::AdjacencyListGraph,
    utils::experiments::{
        graph_generator::RandomGraphGenerator,
        graph_problems::{GraphProblem, GraphProblemGenerator},
    },
};
use log::info;

const SAMPLE_SIZE: u64 = 200;
const VERTEX_COUNT: u16 = 200;
const DENSITY: f64 = 0.5;
const MAX_WEIGHT_FACTOR: f64 = 1.1;
const GRAPH_SEED: u64 = 42;
const PROBLEM_SEED: u64 = 42;

/// Runs the memory experiment for the same sample as the timing pilot.
fn main() {
    logging_config::configure_logging();

    info!("memory-experiments");

    let mut ggen = RandomGraphGenerator::new(GRAPH_SEED);
    let mut pgen = GraphProblemGenerator::new(PROBLEM_SEED);

    let sample =
        ggen.random_graph_sample(SAMPLE_SIZE, VERTEX_COUNT, DENSITY, Some(MAX_WEIGHT_FACTOR));
    let problems: Vec<GraphProblem> = {
        info!("Generating problems...");
        let mut result: Vec<GraphProblem> = Vec::new();
        for (idx, graph_definition) in sample.into_iter().enumerate() {
            result.push(pgen.random_problem(graph_definition));
            info!("Generated problem {} of {}.", idx + 1, SAMPLE_SIZE);
        }
        result
    };

    problems.iter().enumerate().for_each(|(idx, problem)| {
        info!("Run #{:0>3}", idx);

        let g = AdjacencyListGraph::from_definition(&problem.graph_definition);

        info!("Memory test...");
        let mut result = None;
        let memory = allocation_counter::measure(|| {
            result = Some(HeapDijkstra::run(black_box(&g), problem.source));
        });
        black_box(&result);
        info!("Peak tracked heap: {} bytes.", memory.bytes_max);
        drop(result);
    });
}

#[cfg(test)]
mod tests {
    use std::hint::black_box;

    use graph_core::{
        algorithms::dijkstra::HeapDijkstra,
        data_model::graphs::{AdjacencyListGraph, GraphDefinitionBuilder},
    };

    /// Checks that separate measurements of the same graph do not accumulate.
    #[test]
    fn memory_measurements_are_independent() {
        let mut builder = GraphDefinitionBuilder::default();
        let source = builder.add_vertex(None);
        let destination = builder.add_vertex(None);
        builder.add_arc(source, destination, 1);
        let graph = AdjacencyListGraph::from_definition(&builder.build());

        let mut first_result = None;
        let first = allocation_counter::measure(|| {
            first_result = Some(HeapDijkstra::run(black_box(&graph), source));
        });
        black_box(&first_result);
        drop(first_result);

        let mut second_result = None;
        let second = allocation_counter::measure(|| {
            second_result = Some(HeapDijkstra::run(black_box(&graph), source));
        });
        black_box(&second_result);

        assert!(first.bytes_max > 0);
        assert_eq!(first.bytes_max, second.bytes_max);
        assert_eq!(first.count_total, second.count_total);
    }
}
