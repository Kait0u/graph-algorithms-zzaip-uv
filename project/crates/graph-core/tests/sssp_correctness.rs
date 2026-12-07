//! Shared single-source correctness scenarios for Report 2.

mod common;

use graph_core::{
    algorithms::{
        bellman_ford::BellmanFord,
        dijkstra::{HeapDijkstra, LinearDijkstra},
    },
    data_model::graphs::{AdjacencyListGraph, AdjacencyMatrixGraph, GraphDefinitionBuilder},
};

/// Compare Dijkstra and Bellman–Ford on a shared, hand-verifiable graph.
#[test]
fn algorithms_agree_on_a_small_graph() {
    // A --4--> B --1--> D; A --1--> C --2--> B and C --5--> D.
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

    // From A, the distances to A, B, C and D are 0, 3, 1 and 4.
    let expected_distances = vec![Some(0), Some(3), Some(1), Some(4)];
    let expected_predecessors = vec![None, Some(c), Some(a), Some(b)];
    let vertices = [(a, "A"), (b, "B"), (c, "C"), (d, "D")];
    let results = [
        ("DIJK-LST-LIN", LinearDijkstra::run(&list_graph, a).unwrap()),
        ("DIJK-MAT-LIN", LinearDijkstra::run(&matrix_graph, a).unwrap()),
        ("DIJK-LST-HEAP", HeapDijkstra::run(&list_graph, a).unwrap()),
        ("DIJK-MAT-HEAP", HeapDijkstra::run(&matrix_graph, a).unwrap()),
        ("BF-LST", BellmanFord::run(&list_graph, a).unwrap()),
        ("BF-MAT", BellmanFord::run(&matrix_graph, a).unwrap()),
    ];

    for (configuration, result) in results {
        common::print_sssp_result(configuration, &vertices, &result);
        assert_eq!(result.distances, expected_distances);
        assert_eq!(result.predecessors, expected_predecessors);
    }
}
