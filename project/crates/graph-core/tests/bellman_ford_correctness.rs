//! Correctness scenarios for Bellman–Ford from Report 1.

use graph_core::{
    algorithms::bellman_ford::{BellmanFord, BellmanFordError},
    data_model::graphs::{AdjacencyListGraph, AdjacencyMatrixGraph, GraphDefinitionBuilder},
};

/// Check a small graph with a hand-verifiable result.
#[test]
fn finds_shortest_paths_on_a_small_graph() {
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
    let expected_distances = vec![Some(0), Some(3), Some(1), Some(4)];
    let expected_predecessors = vec![None, Some(c), Some(a), Some(b)];

    for result in [
        BellmanFord::run(&list_graph, a).unwrap(),
        BellmanFord::run(&matrix_graph, a).unwrap(),
    ] {
        assert_eq!(result.distances, expected_distances);
        assert_eq!(result.predecessors, expected_predecessors);
    }
}

/// Check negative edges without a negative cycle.
#[test]
fn handles_negative_edges() {
    // A --4--> B --(-3)--> C; the direct arc A --5--> C is longer.
    let mut graphdef_builder = GraphDefinitionBuilder::new();
    let a = graphdef_builder.add_vertex(None);
    let b = graphdef_builder.add_vertex(None);
    let c = graphdef_builder.add_vertex(None);
    graphdef_builder.add_arc(a, b, 4);
    graphdef_builder.add_arc(b, c, -3);
    graphdef_builder.add_arc(a, c, 5);

    let graphdef = graphdef_builder.build();
    let list_graph = AdjacencyListGraph::from_definition(&graphdef);
    let matrix_graph = AdjacencyMatrixGraph::from_definition(&graphdef);
    let expected_distances = vec![Some(0), Some(4), Some(1)];
    let expected_predecessors = vec![None, Some(a), Some(b)];

    for result in [
        BellmanFord::run(&list_graph, a).unwrap(),
        BellmanFord::run(&matrix_graph, a).unwrap(),
    ] {
        assert_eq!(result.distances, expected_distances);
        assert_eq!(result.predecessors, expected_predecessors);
    }
}

/// Check detection of a negative cycle.
#[test]
fn detects_a_negative_cycle() {
    // A --1--> B --(-2)--> C --1--> B forms a reachable cycle of cost -1.
    let mut graphdef_builder = GraphDefinitionBuilder::new();
    let a = graphdef_builder.add_vertex(None);
    let b = graphdef_builder.add_vertex(None);
    let c = graphdef_builder.add_vertex(None);
    graphdef_builder.add_arc(a, b, 1);
    graphdef_builder.add_arc(b, c, -2);
    graphdef_builder.add_arc(c, b, 1);

    let graphdef = graphdef_builder.build();
    let list_graph = AdjacencyListGraph::from_definition(&graphdef);
    let matrix_graph = AdjacencyMatrixGraph::from_definition(&graphdef);

    assert!(matches!(
        BellmanFord::run(&list_graph, a),
        Err(BellmanFordError::NegativeCycle)
    ));
    assert!(matches!(
        BellmanFord::run(&matrix_graph, a),
        Err(BellmanFordError::NegativeCycle)
    ));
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

    for result in [
        BellmanFord::run(&list_graph, a).unwrap(),
        BellmanFord::run(&matrix_graph, a).unwrap(),
    ] {
        assert_eq!(result.distances, expected_distances);
        assert_eq!(result.predecessors, expected_predecessors);
    }
}
