//! Correctness scenarios for Dijkstra from Report 1.

mod common;

use graph_core::{
    algorithms::dijkstra::{HeapDijkstra, LinearDijkstra},
    data_model::graphs::{AdjacencyListGraph, AdjacencyMatrixGraph, GraphDefinitionBuilder},
};

/// Check a small graph with a hand-verifiable result.
#[test]
fn finds_shortest_paths_on_a_small_graph() {
    //       4
    //   A ------> B
    //   |         |
    // 1 |         | 1
    //   v         v
    //   C ------> D
    //      5
    //
    //   C --2--> B
    let mut graphdef_builder = GraphDefinitionBuilder::new();
    let a = graphdef_builder.add_vertex(None);
    let b = graphdef_builder.add_vertex(None);
    let c = graphdef_builder.add_vertex(None);
    let d = graphdef_builder.add_vertex(None);

    graphdef_builder.add_arc(a, b, 4);
    graphdef_builder.add_arc(a, c, 1);
    graphdef_builder.add_arc(b, d, 1);
    graphdef_builder.add_arc(c, b, 2);
    graphdef_builder.add_arc(c, d, 5);

    let graphdef = graphdef_builder.build();
    let list_graph = AdjacencyListGraph::from_definition(&graphdef);
    let matrix_graph = AdjacencyMatrixGraph::from_definition(&graphdef);

    let result_linear_list = LinearDijkstra::run(&list_graph, a);
    let result_linear_matrix = LinearDijkstra::run(&matrix_graph, a);
    let result_heap_list = HeapDijkstra::run(&list_graph, a);
    let result_heap_matrix = HeapDijkstra::run(&matrix_graph, a);

    // The shortest paths from A are A, A → C → B, A → C, and A → C → B → D.
    let expected_distances = vec![Some(0), Some(3), Some(1), Some(4)];
    let expected_predecessors = vec![None, Some(c), Some(a), Some(b)];

    let vertices = [(a, "A"), (b, "B"), (c, "C"), (d, "D")];
    for (configuration, result) in [
        ("DIJK-LST-LIN", result_linear_list),
        ("DIJK-MAT-LIN", result_linear_matrix),
        ("DIJK-LST-HEAP", result_heap_list),
        ("DIJK-MAT-HEAP", result_heap_matrix),
    ] {
        common::print_sssp_result(configuration, &vertices, &result);
        assert_eq!(result.distances, expected_distances);
        assert_eq!(result.predecessors, expected_predecessors);
    }
}

/// Check unreachable vertices in a disconnected graph.
#[test]
fn handles_unreachable_vertices() {
    // A --2--> B    C --1--> D
    let mut graphdef_builder = GraphDefinitionBuilder::new();
    let a = graphdef_builder.add_vertex(None);
    let b = graphdef_builder.add_vertex(None);
    let c = graphdef_builder.add_vertex(None);
    let d = graphdef_builder.add_vertex(None);
    graphdef_builder.add_arc(a, b, 2);
    graphdef_builder.add_arc(c, d, 1);

    let graphdef = graphdef_builder.build();
    let list_graph = AdjacencyListGraph::from_definition(&graphdef);
    let matrix_graph = AdjacencyMatrixGraph::from_definition(&graphdef);
    let expected_distances = vec![Some(0), Some(2), None, None];
    let expected_predecessors = vec![None, Some(a), None, None];

    let vertices = [(a, "A"), (b, "B"), (c, "C"), (d, "D")];
    for (configuration, result) in [
        ("DIJK-LST-LIN", LinearDijkstra::run(&list_graph, a)),
        ("DIJK-MAT-LIN", LinearDijkstra::run(&matrix_graph, a)),
        ("DIJK-LST-HEAP", HeapDijkstra::run(&list_graph, a)),
        ("DIJK-MAT-HEAP", HeapDijkstra::run(&matrix_graph, a)),
    ] {
        common::print_sssp_result(configuration, &vertices, &result);
        assert_eq!(result.distances, expected_distances);
        assert_eq!(result.predecessors, expected_predecessors);
    }
}

/// Check paths containing zero-weight edges.
#[test]
fn handles_zero_weight_edges() {
    // A --0--> B --2--> C; the direct arc A --5--> C is longer.
    let mut graphdef_builder = GraphDefinitionBuilder::new();
    let a = graphdef_builder.add_vertex(None);
    let b = graphdef_builder.add_vertex(None);
    let c = graphdef_builder.add_vertex(None);
    graphdef_builder.add_arc(a, b, 0);
    graphdef_builder.add_arc(b, c, 2);
    graphdef_builder.add_arc(a, c, 5);

    let graphdef = graphdef_builder.build();
    let list_graph = AdjacencyListGraph::from_definition(&graphdef);
    let matrix_graph = AdjacencyMatrixGraph::from_definition(&graphdef);
    let expected_distances = vec![Some(0), Some(0), Some(2)];
    let expected_predecessors = vec![None, Some(a), Some(b)];

    let vertices = [(a, "A"), (b, "B"), (c, "C")];
    for (configuration, result) in [
        ("DIJK-LST-LIN", LinearDijkstra::run(&list_graph, a)),
        ("DIJK-MAT-LIN", LinearDijkstra::run(&matrix_graph, a)),
        ("DIJK-LST-HEAP", HeapDijkstra::run(&list_graph, a)),
        ("DIJK-MAT-HEAP", HeapDijkstra::run(&matrix_graph, a)),
    ] {
        common::print_sssp_result(configuration, &vertices, &result);
        assert_eq!(result.distances, expected_distances);
        assert_eq!(result.predecessors, expected_predecessors);
    }
}
