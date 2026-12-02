//! Output helpers for the correctness scenarios.

use graph_core::{algorithms::results::ResultSSSP, data_model::graphs::VertexId};

/// Print the actual distances and predecessors for one configuration.
pub fn print_sssp_result(configuration: &str, vertices: &[(VertexId, &str)], result: &ResultSSSP) {
    println!("\n{configuration}");
    println!("{:<12} {:<12} Predecessor", "Vertex", "Distance");

    for (vertex, name) in vertices {
        let distance = result.distances[vertex.0]
            .map(|value| value.to_string())
            .unwrap_or_else(|| String::from("-"));
        let predecessor = result.predecessors[vertex.0]
            .and_then(|id| vertices.iter().find(|(vertex_id, _)| *vertex_id == id))
            .map(|(_, label)| *label)
            .unwrap_or("-");

        println!("{name:<12} {distance:<12} {predecessor}");
    }
}
