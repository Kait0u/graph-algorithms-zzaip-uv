//! Correctness scenarios for A* from Report 1.

use graph_core::{
    algorithms::a_star::{
        a_star::{AstarError, HeapAstar, LinearAstar},
        heuristics::EuclideanHeuristic,
    },
    data_model::{
        graphs::{AdjacencyListGraph, AdjacencyMatrixGraph, GraphDefinitionBuilder},
        math::IntCoords2D,
    },
    utils::experiments::algorithm_observer::{AlgorithmObserver, MetricsAlgorithmObserver},
};

const FULL_HEURISTIC_SCALE: f64 = 1.0;
const FULL_HEURISTIC_ID: &str = "H100";

/// Check the Report 3 graph with the full Euclidean heuristic.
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

    const EXPECTED_EXPANSIONS: u64 = 4;
    let heuristic = EuclideanHeuristic::new(FULL_HEURISTIC_SCALE);
    let mut list_observer = MetricsAlgorithmObserver::default();
    let mut matrix_observer = MetricsAlgorithmObserver::default();
    let list_result =
        HeapAstar::run_with_metrics(&list_graph, s, t, &heuristic, &mut list_observer)
            .unwrap_or_else(|_| panic!("A* must find the expected path in the list graph."));
    let matrix_result =
        HeapAstar::run_with_metrics(&matrix_graph, s, t, &heuristic, &mut matrix_observer)
            .unwrap_or_else(|_| panic!("A* must find the expected path in the matrix graph."));
    let mut linear_list_observer = MetricsAlgorithmObserver::default();
    let mut linear_matrix_observer = MetricsAlgorithmObserver::default();
    let linear_list_result =
        LinearAstar::run_with_metrics(&list_graph, s, t, &heuristic, &mut linear_list_observer)
            .unwrap_or_else(|_| panic!("Linear A* must find the expected path in the list graph."));
    let linear_matrix_result =
        LinearAstar::run_with_metrics(&matrix_graph, s, t, &heuristic, &mut linear_matrix_observer)
            .unwrap_or_else(|_| {
                panic!("Linear A* must find the expected path in the matrix graph.")
            });

    for (representation, selection, result, observer) in [
        ("LST", "HEAP", list_result, list_observer),
        ("MAT", "HEAP", matrix_result, matrix_observer),
        ("LST", "LIN", linear_list_result, linear_list_observer),
        ("MAT", "LIN", linear_matrix_result, linear_matrix_observer),
    ] {
        let configuration = format!("AST-{representation}-{selection}-{FULL_HEURISTIC_ID}");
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
            Some(EXPECTED_EXPANSIONS),
            "{configuration}"
        );
    }
}

/// Check the two-component graph from Report 3 with S and T in separate components.
#[test]
fn handles_an_unreachable_destination() {
    let mut graphdef_builder = GraphDefinitionBuilder::new();
    let s = graphdef_builder.add_vertex(Some(IntCoords2D::new(0, 0)));
    let b = graphdef_builder.add_vertex(Some(IntCoords2D::new(2, 0)));
    let a = graphdef_builder.add_vertex(Some(IntCoords2D::new(4, 3)));
    let d = graphdef_builder.add_vertex(Some(IntCoords2D::new(4, -4)));
    let c = graphdef_builder.add_vertex(Some(IntCoords2D::new(6, 0)));
    let t = graphdef_builder.add_vertex(Some(IntCoords2D::new(8, 0)));

    // Omit A -> C and D -> T, leaving C -> T in the separate right component.
    graphdef_builder.add_arc(s, a, 5);
    graphdef_builder.add_arc(s, b, 2);
    graphdef_builder.add_arc(b, a, 4);
    graphdef_builder.add_arc(b, d, 5);
    graphdef_builder.add_arc(c, t, 2);

    let graphdef = graphdef_builder.build();
    let list_graph = AdjacencyListGraph::from_definition(&graphdef);
    let matrix_graph = AdjacencyMatrixGraph::from_definition(&graphdef);

    let heuristic = EuclideanHeuristic::new(FULL_HEURISTIC_SCALE);
    for (representation, selection, result) in [
        ("LST", "HEAP", HeapAstar::run(&list_graph, s, t, &heuristic)),
        (
            "MAT",
            "HEAP",
            HeapAstar::run(&matrix_graph, s, t, &heuristic),
        ),
        (
            "LST",
            "LIN",
            LinearAstar::run(&list_graph, s, t, &heuristic),
        ),
        (
            "MAT",
            "LIN",
            LinearAstar::run(&matrix_graph, s, t, &heuristic),
        ),
    ] {
        let configuration = format!("AST-{representation}-{selection}-{FULL_HEURISTIC_ID}");
        assert!(
            matches!(result, Err(AstarError::PathNotFound)),
            "{configuration}: expected PathNotFound."
        );
        println!("\n{configuration}");
        println!("Result: PathNotFound");
    }
}

/// Check the original Report 3 graph with S as both endpoints and zero expansions.
#[test]
fn handles_source_equal_to_destination() {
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
    const EXPECTED_DISTANCE: i64 = 0;
    const EXPECTED_EXPANSIONS: u64 = 0;

    let heuristic = EuclideanHeuristic::new(FULL_HEURISTIC_SCALE);
    let mut list_observer = MetricsAlgorithmObserver::default();
    let mut matrix_observer = MetricsAlgorithmObserver::default();
    let mut linear_list_observer = MetricsAlgorithmObserver::default();
    let mut linear_matrix_observer = MetricsAlgorithmObserver::default();
    let list_result =
        HeapAstar::run_with_metrics(&list_graph, s, s, &heuristic, &mut list_observer);
    let matrix_result =
        HeapAstar::run_with_metrics(&matrix_graph, s, s, &heuristic, &mut matrix_observer);
    let linear_list_result =
        LinearAstar::run_with_metrics(&list_graph, s, s, &heuristic, &mut linear_list_observer);
    let linear_matrix_result =
        LinearAstar::run_with_metrics(&matrix_graph, s, s, &heuristic, &mut linear_matrix_observer);

    for (representation, selection, result, observer) in [
        ("LST", "HEAP", list_result, list_observer),
        ("MAT", "HEAP", matrix_result, matrix_observer),
        ("LST", "LIN", linear_list_result, linear_list_observer),
        ("MAT", "LIN", linear_matrix_result, linear_matrix_observer),
    ] {
        let configuration = format!("AST-{representation}-{selection}-{FULL_HEURISTIC_ID}");
        let result =
            result.unwrap_or_else(|_| panic!("{configuration}: expected a zero-cost path to S."));
        let metrics = observer.finalize().unwrap();
        assert_eq!(result.path, vec![s], "{configuration}");
        assert_eq!(result.distance, EXPECTED_DISTANCE, "{configuration}");
        assert_eq!(
            metrics.expanded_vertices_count,
            Some(EXPECTED_EXPANSIONS),
            "{configuration}"
        );
        println!("\n{configuration}");
        println!("Path: S");
        println!("Distance: {}", result.distance);
        println!(
            "Expanded vertices: {}",
            metrics.expanded_vertices_count.unwrap()
        );
    }
}

/// Check missing source coordinates without changing the original graph's arcs or weights.
#[test]
fn handles_missing_coordinates() {
    let mut graphdef_builder = GraphDefinitionBuilder::new();
    let s = graphdef_builder.add_vertex(None);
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

    let heuristic = EuclideanHeuristic::new(FULL_HEURISTIC_SCALE);
    for (representation, selection, result) in [
        ("LST", "HEAP", HeapAstar::run(&list_graph, s, t, &heuristic)),
        (
            "MAT",
            "HEAP",
            HeapAstar::run(&matrix_graph, s, t, &heuristic),
        ),
        (
            "LST",
            "LIN",
            LinearAstar::run(&list_graph, s, t, &heuristic),
        ),
        (
            "MAT",
            "LIN",
            LinearAstar::run(&matrix_graph, s, t, &heuristic),
        ),
    ] {
        let configuration = format!("AST-{representation}-{selection}-{FULL_HEURISTIC_ID}");
        assert!(
            matches!(result, Err(AstarError::MissingCoordinates)),
            "{configuration}: expected MissingCoordinates."
        );
        println!("\n{configuration}");
        println!("Result: MissingCoordinates");
    }
}

/// Check that zero scaling preserves the shortest path but expands D as well.
#[test]
fn handles_the_zero_heuristic() {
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
    const EXPECTED_EXPANSIONS: u64 = 5;
    const ZERO_HEURISTIC_SCALE: f64 = 0.0;
    const ZERO_HEURISTIC_ID: &str = "H000";

    let heuristic = EuclideanHeuristic::new(ZERO_HEURISTIC_SCALE);
    let mut list_observer = MetricsAlgorithmObserver::default();
    let mut matrix_observer = MetricsAlgorithmObserver::default();
    let mut linear_list_observer = MetricsAlgorithmObserver::default();
    let mut linear_matrix_observer = MetricsAlgorithmObserver::default();
    let list_result =
        HeapAstar::run_with_metrics(&list_graph, s, t, &heuristic, &mut list_observer);
    let matrix_result =
        HeapAstar::run_with_metrics(&matrix_graph, s, t, &heuristic, &mut matrix_observer);
    let linear_list_result =
        LinearAstar::run_with_metrics(&list_graph, s, t, &heuristic, &mut linear_list_observer);
    let linear_matrix_result =
        LinearAstar::run_with_metrics(&matrix_graph, s, t, &heuristic, &mut linear_matrix_observer);

    for (representation, selection, result, observer) in [
        ("LST", "HEAP", list_result, list_observer),
        ("MAT", "HEAP", matrix_result, matrix_observer),
        ("LST", "LIN", linear_list_result, linear_list_observer),
        ("MAT", "LIN", linear_matrix_result, linear_matrix_observer),
    ] {
        let configuration = format!("AST-{representation}-{selection}-{ZERO_HEURISTIC_ID}");
        let result =
            result.unwrap_or_else(|_| panic!("{configuration}: expected the shortest path to T."));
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

        assert_eq!(result.path, expected_path, "{configuration}");
        assert_eq!(result.distance, EXPECTED_DISTANCE, "{configuration}");
        assert_eq!(
            metrics.expanded_vertices_count,
            Some(EXPECTED_EXPANSIONS),
            "{configuration}"
        );
        println!("\n{configuration}");
        println!("Path: {path}");
        println!("Distance: {}", result.distance);
        println!(
            "Expanded vertices: {}",
            metrics.expanded_vertices_count.unwrap()
        );
    }
}

/// Check the full Euclidean heuristic.
#[test]
#[ignore = "Not implemented yet"]
fn handles_the_euclidean_heuristic() {
    // Describe and implement the case here.
}
