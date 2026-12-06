//! Correctness scenarios for A* from Report 1.

use graph_core::{
    algorithms::a_star::{a_star::HeapAstar, heuristics::EuclideanHeuristic},
    data_model::{
        graphs::{AdjacencyListGraph, AdjacencyMatrixGraph, GraphDefinitionBuilder},
        math::IntCoords2D,
    },
    utils::experiments::algorithm_observer::{AlgorithmObserver, MetricsAlgorithmObserver},
};

/// Check the Report 3 graph, including the effect of full and zero heuristics.
#[test]
fn finds_a_shortest_path_on_a_small_graph() {
    let mut graphdef_builder = GraphDefinitionBuilder::new();
    let s = graphdef_builder.add_vertex(Some(IntCoords2D::new(0, 0)));
    let b = graphdef_builder.add_vertex(Some(IntCoords2D::new(2, 0)));
    let a = graphdef_builder.add_vertex(Some(IntCoords2D::new(4, 3)));
    let d = graphdef_builder.add_vertex(Some(IntCoords2D::new(4, -4)));
    let c = graphdef_builder.add_vertex(Some(IntCoords2D::new(6, 0)));
    let t = graphdef_builder.add_vertex(Some(IntCoords2D::new(8, 0)));

    graphdef_builder.add_arc(s, a, 5);
    graphdef_builder.add_arc(s, b, 2);
    graphdef_builder.add_arc(b, a, 4);
    graphdef_builder.add_arc(b, d, 5);
    graphdef_builder.add_arc(a, c, 4);
    graphdef_builder.add_arc(c, t, 2);
    graphdef_builder.add_arc(d, t, 6);

    let graphdef = graphdef_builder.build();
    let list_graph = AdjacencyListGraph::from_definition(&graphdef);
    let matrix_graph = AdjacencyMatrixGraph::from_definition(&graphdef);
    let expected_path = vec![s, a, c, t];
    let vertices = [(s, "S"), (b, "B"), (a, "A"), (d, "D"), (c, "C"), (t, "T")];
    const EXPECTED_DISTANCE: i64 = 11;

    for (scale_factor, scale_id, expected_expansions) in [(1.0, "H100", 4), (0.0, "H000", 5)] {
        let heuristic = EuclideanHeuristic::new(scale_factor);
        let mut list_observer = MetricsAlgorithmObserver::default();
        let mut matrix_observer = MetricsAlgorithmObserver::default();
        let list_result =
            HeapAstar::run_with_metrics(&list_graph, s, t, &heuristic, &mut list_observer)
                .unwrap_or_else(|_| panic!("A* must find the expected path in the list graph."));
        let matrix_result =
            HeapAstar::run_with_metrics(&matrix_graph, s, t, &heuristic, &mut matrix_observer)
                .unwrap_or_else(|_| panic!("A* must find the expected path in the matrix graph."));

        for (representation, result, observer) in [
            ("LST", list_result, list_observer),
            ("MAT", matrix_result, matrix_observer),
        ] {
            let configuration = format!("AST-{representation}-HEAP-{scale_id}");
            let metrics = observer.finalize().unwrap();
            let path = result
                .path
                .iter()
                .map(|id| {
                    vertices
                        .iter()
                        .find(|(vertex_id, _)| vertex_id == id)
                        .unwrap()
                        .1
                })
                .collect::<Vec<_>>()
                .join(" -> ");
            println!("\n{configuration}");
            println!("Path: {path}");
            println!("Distance: {}", result.distance);
            println!(
                "Expanded vertices: {}",
                metrics.expanded_vertices_count.unwrap()
            );

            assert_eq!(result.path, expected_path, "{configuration}");
            assert_eq!(result.distance, EXPECTED_DISTANCE, "{configuration}");
            assert_eq!(
                metrics.expanded_vertices_count,
                Some(expected_expansions),
                "{configuration}"
            );
        }
    }
}

/// Check a disconnected destination.
#[test]
#[ignore = "Not implemented yet"]
fn handles_an_unreachable_destination() {
    // Describe and implement the case here.
}

/// Check when the source and destination are the same vertex.
#[test]
#[ignore = "Not implemented yet"]
fn handles_source_equal_to_destination() {
    // Describe and implement the case here.
}

/// Check the zero heuristic.
#[test]
#[ignore = "Not implemented yet"]
fn handles_the_zero_heuristic() {
    // Describe and implement the case here.
}

/// Check the full Euclidean heuristic.
#[test]
#[ignore = "Not implemented yet"]
fn handles_the_euclidean_heuristic() {
    // Describe and implement the case here.
}
