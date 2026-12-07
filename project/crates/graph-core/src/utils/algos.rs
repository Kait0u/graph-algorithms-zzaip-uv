use std::collections::VecDeque;

use crate::data_model::graphs::{GraphDefinition, VertexId};

/// Returns reachable vertices in BFS order after building outgoing-neighbor lists.
pub fn bfs(graph_definition: &GraphDefinition, source: VertexId) -> Vec<VertexId> {
    let mut achievable = vec![source];

    let vertex_count = graph_definition.vertices.len();
    let mut neighbors: Vec<Vec<usize>> = vec![Vec::new(); vertex_count];
    for arc in &graph_definition.arcs {
        neighbors[arc.source.0].push(arc.destination.0);
    }

    let mut visited: Vec<bool> = vec![false; vertex_count];
    let mut queue: VecDeque<usize> = VecDeque::new();
    visited[source.0] = true;
    queue.push_back(source.0);

    while let Some(curr_idx) = queue.pop_front() {
        for &neighbor_idx in &neighbors[curr_idx] {
            if !visited[neighbor_idx] {
                visited[neighbor_idx] = true;
                achievable.push(VertexId(neighbor_idx));
                queue.push_back(neighbor_idx);
            }
        }
    }

    achievable
}

#[cfg(test)]
mod tests {
    use super::bfs;
    use crate::data_model::graphs::GraphDefinitionBuilder;

    /// Checks that BFS visits every reachable vertex once, even when the graph has a cycle.
    #[test]
    fn bfs_visits_reachable_vertices_once_in_a_graph_with_a_cycle() {
        let mut builder = GraphDefinitionBuilder::default();
        let source = builder.add_vertex(None);
        let first = builder.add_vertex(None);
        let second = builder.add_vertex(None);
        let unreachable = builder.add_vertex(None);

        builder.add_arc(first, source, 1);
        builder.add_arc(source, first, 1);
        builder.add_arc(source, second, 1);
        builder.add_arc(second, first, 1);

        let graph = builder.build();
        let reachable = bfs(&graph, source);

        assert_eq!(reachable, vec![source, first, second]);
        assert!(!reachable.contains(&unreachable));
    }
}
