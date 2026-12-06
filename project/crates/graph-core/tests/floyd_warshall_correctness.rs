//! Correctness scenarios for Floyd–Warshall from Report 1.

use graph_core::{
    algorithms::{
        floyd_warshall::{FloydWarshall, FloydWarshallError},
        results::ResultAPSP,
    },
    data_model::graphs::{AdjacencyMatrixGraph, GraphDefinitionBuilder, VertexId},
    utils::experiments::algorithm_observer::{AlgorithmObserver, MetricsAlgorithmObserver},
};

/// Build the complete four-vertex correctness graph from Report 2.
fn build_small_graph() -> AdjacencyMatrixGraph {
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
    AdjacencyMatrixGraph::from_definition(&graphdef_builder.build())
}

/// Print actual distance and predecessor matrices in the supplied vertex order.
fn print_apsp_result(vertices: &[&str], result: &ResultAPSP) {
    println!("\nFW-MAT\nDistances");
    print!("{:<8}", "From/To");
    for name in vertices {
        print!("{name:<8}");
    }
    println!();
    for (name, row) in vertices.iter().zip(&result.distances) {
        print!("{name:<8}");
        for distance in row {
            let value = distance
                .map(|value| value.to_string())
                .unwrap_or_else(|| "-".to_owned());
            print!("{value:<8}");
        }
        println!();
    }
    println!("Predecessors");
    print!("{:<8}", "From/To");
    for name in vertices {
        print!("{name:<8}");
    }
    println!();
    for (name, row) in vertices.iter().zip(&result.predecessors) {
        print!("{name:<8}");
        for predecessor in row {
            let value = predecessor.map(|id| vertices[id.0]).unwrap_or("-");
            print!("{value:<8}");
        }
        println!();
    }
}

/// Check a small graph with hand-verifiable distances.
#[test]
fn finds_all_pairs_distances_on_a_small_graph() {
    let graph = build_small_graph();
    let a = VertexId(0);
    let b = VertexId(1);
    let c = VertexId(2);
    let d = VertexId(3);
    let expected_distances = vec![
        vec![Some(0), Some(3), Some(1), Some(4)],
        vec![None, Some(0), None, Some(1)],
        vec![None, Some(2), Some(0), Some(3)],
        vec![None, None, None, Some(0)],
    ];
    let expected_predecessors = vec![
        vec![Some(a), Some(c), Some(a), Some(b)],
        vec![None, Some(b), None, Some(b)],
        vec![None, Some(c), Some(c), Some(b)],
        vec![None, None, None, Some(d)],
    ];

    let result = FloydWarshall::run(&graph).unwrap();
    print_apsp_result(&["A", "B", "C", "D"], &result);
    assert_eq!(result.distances, expected_distances);
    assert_eq!(result.predecessors, expected_predecessors);

    let mut observer = MetricsAlgorithmObserver::default();
    let measured = FloydWarshall::run_with_metrics(&graph, &mut observer).unwrap();
    assert_eq!(measured.distances, expected_distances);
    assert_eq!(measured.predecessors, expected_predecessors);
    const EXPECTED_UPDATES: u64 = 4;
    assert_eq!(observer.finalize().unwrap().update_count, EXPECTED_UPDATES);
}

/// Check distances between disconnected vertices.
#[test]
fn handles_disconnected_vertex_pairs() {
    let mut graphdef_builder = GraphDefinitionBuilder::new();
    let a = graphdef_builder.add_vertex(None);
    let b = graphdef_builder.add_vertex(None);
    let c = graphdef_builder.add_vertex(None);
    let d = graphdef_builder.add_vertex(None);
    graphdef_builder.add_arc(a, b, 2);
    graphdef_builder.add_arc(c, d, 1);
    let graph = AdjacencyMatrixGraph::from_definition(&graphdef_builder.build());

    let result = FloydWarshall::run(&graph).unwrap();
    print_apsp_result(&["A", "B", "C", "D"], &result);
    assert_eq!(
        result.distances,
        vec![
            vec![Some(0), Some(2), None, None],
            vec![None, Some(0), None, None],
            vec![None, None, Some(0), Some(1)],
            vec![None, None, None, Some(0)],
        ]
    );
    assert_eq!(
        result.predecessors,
        vec![
            vec![Some(a), Some(a), None, None],
            vec![None, Some(b), None, None],
            vec![None, None, Some(c), Some(c)],
            vec![None, None, None, Some(d)],
        ]
    );
}

/// Check negative edges without a negative cycle.
#[test]
fn handles_negative_edges() {
    let mut graphdef_builder = GraphDefinitionBuilder::new();
    let a = graphdef_builder.add_vertex(None);
    let b = graphdef_builder.add_vertex(None);
    let c = graphdef_builder.add_vertex(None);
    graphdef_builder.add_arc(a, b, 4);
    graphdef_builder.add_arc(b, c, -3);
    graphdef_builder.add_arc(a, c, 5);
    let graph = AdjacencyMatrixGraph::from_definition(&graphdef_builder.build());

    let result = FloydWarshall::run(&graph).unwrap();
    print_apsp_result(&["A", "B", "C"], &result);
    assert_eq!(
        result.distances,
        vec![
            vec![Some(0), Some(4), Some(1)],
            vec![None, Some(0), Some(-3)],
            vec![None, None, Some(0)],
        ]
    );
    assert_eq!(
        result.predecessors,
        vec![
            vec![Some(a), Some(a), Some(b)],
            vec![None, Some(b), Some(b)],
            vec![None, None, Some(c)],
        ]
    );
}

/// Check detection of a negative cycle through the distance matrix diagonal.
#[test]
fn detects_a_negative_cycle() {
    let mut graphdef_builder = GraphDefinitionBuilder::new();
    let a = graphdef_builder.add_vertex(None);
    let b = graphdef_builder.add_vertex(None);
    let c = graphdef_builder.add_vertex(None);
    graphdef_builder.add_arc(a, b, 1);
    graphdef_builder.add_arc(b, c, -2);
    graphdef_builder.add_arc(c, b, 1);
    let graph = AdjacencyMatrixGraph::from_definition(&graphdef_builder.build());

    let result = FloydWarshall::run(&graph);
    println!("\nFW-MAT\nResult: {result:?}");
    assert!(matches!(result, Err(FloydWarshallError::NegativeCycle)));
}

/// Check that a zero-weight arc is distinct from an absent connection.
#[test]
fn handles_zero_weight_edges() {
    let mut graphdef_builder = GraphDefinitionBuilder::new();
    let a = graphdef_builder.add_vertex(None);
    let b = graphdef_builder.add_vertex(None);
    let c = graphdef_builder.add_vertex(None);
    graphdef_builder.add_arc(a, b, 0);
    graphdef_builder.add_arc(b, c, 2);
    graphdef_builder.add_arc(a, c, 5);
    let graph = AdjacencyMatrixGraph::from_definition(&graphdef_builder.build());

    let result = FloydWarshall::run(&graph).unwrap();
    print_apsp_result(&["A", "B", "C"], &result);
    assert_eq!(
        result.distances,
        vec![
            vec![Some(0), Some(0), Some(2)],
            vec![None, Some(0), Some(2)],
            vec![None, None, Some(0)],
        ]
    );
    assert_eq!(
        result.predecessors,
        vec![
            vec![Some(a), Some(a), Some(b)],
            vec![None, Some(b), Some(b)],
            vec![None, None, Some(c)],
        ]
    );
}

/// Check reconstruction of a shortest path.
#[test]
fn reconstructs_a_shortest_path() {
    let graph = build_small_graph();
    let result = FloydWarshall::run(&graph).unwrap();
    let a = VertexId(0);
    let b = VertexId(1);
    let c = VertexId(2);
    let d = VertexId(3);
    let mut path = vec![d];
    let mut current_id = d;

    while current_id != a {
        assert!(
            path.len() < graph.vertex_count(),
            "Predecessors must not form a cycle."
        );
        current_id = result.predecessors[a.0][current_id.0]
            .expect("The path from A to D must have a predecessor.");
        path.push(current_id);
    }
    path.reverse();

    assert_eq!(path, vec![a, c, b, d]);
    let distance: i64 = path
        .windows(2)
        .map(|pair| graph.get_arc(pair[0], pair[1]).unwrap().weight)
        .sum();
    assert_eq!(result.distances[a.0][d.0], Some(distance));
    const EXPECTED_DISTANCE: i64 = 4;
    assert_eq!(distance, EXPECTED_DISTANCE);
    println!("\nFW-MAT\nPath: A -> C -> B -> D\nDistance: {distance}");
}
