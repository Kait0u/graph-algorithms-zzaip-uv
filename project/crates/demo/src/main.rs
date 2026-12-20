//! Exports the example graph for the Report 4 figure.
//!
//! The program takes one graph from the 25-vertex, 5% density sample used in the
//! experiments, runs A* on it with four heuristic scales and writes the graph, the
//! problem, the found paths and the expanded vertices to CSV files in the directory
//! given as the first argument.

use std::{error::Error, fmt::Write as _, fs, path::Path};

use experiment_shared::runner::{SampleSettings, generate_problems};
use graph_core::{
    algorithms::a_star::a_star::HeapAstar,
    data_model::graphs::AdjacencyListGraph,
    utils::experiments::{
        algorithm_configurations::HeuristicScaleFactor,
        algorithm_observer::MetricsAlgorithmObserver,
    },
};

const VERTEX_COUNT: u16 = 25;
const DENSITY: f64 = 0.05;
const SAMPLE_SIZE: u64 = 200;
const MAX_WEIGHT_FACTOR: f64 = 1.1;
const RANDOM_SEED: u64 = 42;

/// Position of the example graph in the sample.
///
/// Chosen for readability: its shortest path has seven arcs, and A* expands 13 vertices
/// with the zero heuristic but only 7 with the full one.
const EXAMPLE_PROBLEM_INDEX: usize = 182;

/// Heuristic scales shown in the figure, with the labels used in the CSV files.
const HEURISTICS: [(&str, HeuristicScaleFactor); 4] = [
    ("H000", HeuristicScaleFactor::H000),
    ("H025", HeuristicScaleFactor::H025),
    ("H050", HeuristicScaleFactor::H050),
    ("H100", HeuristicScaleFactor::H100),
];

fn main() -> Result<(), Box<dyn Error>> {
    logging_config::configure_logging();
    let output_directory: String = std::env::args()
        .nth(1)
        .ok_or("Usage: demo <output directory>")?;
    export_example(Path::new(&output_directory))
}

/// Runs A* on the example problem and writes the CSV files.
fn export_example(output_directory: &Path) -> Result<(), Box<dyn Error>> {
    let settings = SampleSettings {
        sample_size: SAMPLE_SIZE,
        vertex_count: VERTEX_COUNT,
        density: DENSITY,
        max_weight_factor: MAX_WEIGHT_FACTOR,
        graph_seed: RANDOM_SEED,
        problem_seed: RANDOM_SEED,
    };
    let problems = generate_problems(settings)?;
    let problem = problems
        .get(EXAMPLE_PROBLEM_INDEX)
        .ok_or("The example problem is not in the sample.")?;
    let graph = AdjacencyListGraph::from_definition(&problem.graph_definition);

    let mut vertices_csv = String::from("vertex_id,x,y\n");
    for (vertex_id, vertex) in problem.graph_definition.vertices.iter().enumerate() {
        let coords = vertex
            .coords
            .ok_or("The example graph has no coordinates.")?;
        writeln!(vertices_csv, "{vertex_id},{},{}", coords.x(), coords.y())?;
    }

    let mut arcs_csv = String::from("source,destination,weight\n");
    for arc in &problem.graph_definition.arcs {
        writeln!(
            arcs_csv,
            "{},{},{}",
            arc.source.0, arc.destination.0, arc.weight
        )?;
    }

    let mut problem_csv = String::from("problem_index,source,destination,distance,heuristic\n");
    let mut path_csv = String::from("heuristic,position,vertex_id\n");
    let mut search_csv = String::from("heuristic,expansion_order,vertex_id\n");
    for (label, scale) in HEURISTICS {
        let mut observer = MetricsAlgorithmObserver::recording_expanded_vertices();
        let result = HeapAstar::run_with_metrics(
            &graph,
            problem.source,
            problem.destination,
            &scale.create_heuristic(),
            &mut observer,
        )
        .map_err(|_| "A* did not find a path for the example problem.")?;

        writeln!(
            problem_csv,
            "{EXAMPLE_PROBLEM_INDEX},{},{},{},{label}",
            problem.source.0, problem.destination.0, result.distance
        )?;
        for (position, vertex) in result.path.iter().enumerate() {
            writeln!(path_csv, "{label},{position},{}", vertex.0)?;
        }
        let expanded = observer
            .expanded_vertices()
            .ok_or("The observer did not record expanded vertices.")?;
        for (order, vertex) in expanded.iter().enumerate() {
            writeln!(search_csv, "{label},{},{}", order + 1, vertex.0)?;
        }
        log::info!(
            "{label}: path with {} arcs, {} expanded vertices.",
            result.path.len() - 1,
            expanded.len()
        );
    }

    fs::create_dir_all(output_directory)?;
    for (name, content) in [
        ("vertices.csv", vertices_csv),
        ("arcs.csv", arcs_csv),
        ("problem.csv", problem_csv),
        ("path.csv", path_csv),
        ("search.csv", search_csv),
    ] {
        fs::write(output_directory.join(name), content)?;
    }
    log::info!("Example graph saved in {}.", output_directory.display());
    Ok(())
}
