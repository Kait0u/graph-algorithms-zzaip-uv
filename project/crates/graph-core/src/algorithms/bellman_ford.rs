use crate::{
    algorithms::results::ResultSSSP,
    data_model::graphs::{Graph, GraphArc, GraphRepresentation, VertexId},
    utils::experiments::algorithm_observer::{
        AlgorithmObserver, MetricsAlgorithmObserver, NoOpAlgorithmObserver,
    },
};

pub struct BellmanFord;

impl BellmanFord {
    pub fn run(
        graph: &Graph<impl GraphRepresentation>,
        source_id: VertexId,
    ) -> Result<ResultSSSP, BellmanFordError> {
        Self::run_internal(graph, source_id, &mut NoOpAlgorithmObserver)
    }

    pub fn run_with_metrics(
        graph: &Graph<impl GraphRepresentation>,
        source_id: VertexId,
        observer: &mut MetricsAlgorithmObserver,
    ) -> Result<ResultSSSP, BellmanFordError> {
        Self::run_internal(graph, source_id, observer)
    }

    fn run_internal<O: AlgorithmObserver>(
        graph: &Graph<impl GraphRepresentation>,
        source_id: VertexId,
        observer: &mut O,
    ) -> Result<ResultSSSP, BellmanFordError> {
        let vertex_count = graph.vertex_count();

        let mut predecessors: Vec<Option<VertexId>> = vec![None; vertex_count];
        let mut distances: Vec<Option<i64>> = vec![None; vertex_count];

        distances[source_id.0] = Some(0);
        observer.on_datastructure_op();
        observer.on_bellman_ford_start();

        for _ in 0..vertex_count - 1 {
            let mut state_changed: bool = false;

            for GraphArc {
                source,
                destination,
                weight,
            } in graph.arcs()
            {
                observer.on_datastructure_op(); // Arc yielded by the graph iterator.
                observer.on_datastructure_op(); // Read source distance.
                observer.on_comparison();
                if let Some(source_distance) = distances[source.0]
                    && let candidate_distance = source_distance
                        .checked_add(weight)
                        .ok_or(BellmanFordError::DistanceOverflow)?
                    && {
                        observer.on_datastructure_op(); // Read destination distance.
                        observer.on_comparison();
                        distances[destination.0].is_none_or(|destination_distance| {
                            observer.on_comparison();
                            candidate_distance < destination_distance
                        })
                    }
                {
                    distances[destination.0] = Some(candidate_distance);
                    observer.on_datastructure_op();
                    predecessors[destination.0] = Some(source);
                    observer.on_datastructure_op();
                    state_changed = true;

                    observer.on_update();
                }
            }

            observer.on_iteration_complete();

            // Check if it can finish early.
            // We can even skip the negative cycle check if nothing has changed.
            // That means there's none
            observer.on_comparison();
            if !state_changed {
                return Ok(ResultSSSP {
                    distances,
                    predecessors,
                });
            }
        }

        // If improvements can still be made, we've got a negative cycle.
        for GraphArc {
            source,
            destination,
            weight,
        } in graph.arcs()
        {
            observer.on_datastructure_op(); // Arc yielded by the graph iterator.
            observer.on_datastructure_op(); // Read source distance.
            observer.on_comparison();
            if let Some(source_distance) = distances[source.0]
                && let candidate_distance = source_distance
                    .checked_add(weight)
                    .ok_or(BellmanFordError::DistanceOverflow)?
                && {
                    observer.on_datastructure_op(); // Read destination distance.
                    observer.on_comparison();
                    distances[destination.0].is_none_or(|destination_distance| {
                        observer.on_comparison();
                        candidate_distance < destination_distance
                    })
                }
            {
                return Err(BellmanFordError::NegativeCycle);
            }
        }

        Ok(ResultSSSP {
            distances,
            predecessors,
        })
    }
}

#[derive(Debug)]
pub enum BellmanFordError {
    NegativeCycle,
    DistanceOverflow,
}

#[cfg(test)]
mod tests {
    use super::BellmanFord;

    use crate::data_model::graphs::{
        AdjacencyListGraph, AdjacencyMatrixGraph, GraphDefinition, GraphDefinitionBuilder, VertexId,
    };
    use crate::utils::experiments::algorithm_observer::{
        AlgorithmObserver, MetricsAlgorithmObserver,
    };

    /// Checks explicit event counts and results for a single reachable arc.
    #[test]
    fn bellman_ford_records_metrics_for_a_single_arc() {
        let mut builder = GraphDefinitionBuilder::default();
        let source = builder.add_vertex(None);
        let destination = builder.add_vertex(None);
        builder.add_arc(source, destination, 1);
        let graph = AdjacencyListGraph::from_definition(&builder.build());
        let mut observer = MetricsAlgorithmObserver::default();

        let result = BellmanFord::run_with_metrics(&graph, source, &mut observer).unwrap();
        let metrics = observer.finalize().unwrap();

        assert_eq!(
            result.distances,
            BellmanFord::run(&graph, source).unwrap().distances
        );
        assert_eq!(metrics.update_count, 1);
        assert_eq!(metrics.iteration_count, Some(1));
        assert_eq!(metrics.comparison_count, 6);
        assert_eq!(metrics.datastructure_op_count, 9);
    }

    /// Checks that a run with no relaxation passes reports zero iterations.
    #[test]
    fn bellman_ford_records_zero_iterations_for_one_vertex() {
        let mut builder = GraphDefinitionBuilder::default();
        let source = builder.add_vertex(None);
        let graph = AdjacencyListGraph::from_definition(&builder.build());
        let mut observer = MetricsAlgorithmObserver::default();

        BellmanFord::run_with_metrics(&graph, source, &mut observer).unwrap();

        assert_eq!(observer.finalize().unwrap().iteration_count, Some(0));
    }

    /// Checks that the unchanged pass counts before early termination.
    #[test]
    fn bellman_ford_counts_the_unchanged_pass() {
        let mut builder = GraphDefinitionBuilder::default();
        let source = builder.add_vertex(None);
        builder.add_vertex(None);
        builder.add_vertex(None);
        let graph = AdjacencyListGraph::from_definition(&builder.build());
        let mut observer = MetricsAlgorithmObserver::default();

        BellmanFord::run_with_metrics(&graph, source, &mut observer).unwrap();
        let metrics = observer.finalize().unwrap();

        assert_eq!(metrics.iteration_count, Some(1));
        assert_eq!(metrics.update_count, 0);
    }

    /// Checks that cycle detection preserves metrics from completed relaxation passes.
    #[test]
    fn bellman_ford_keeps_metrics_when_a_negative_cycle_is_detected() {
        let mut builder = GraphDefinitionBuilder::default();
        let source = builder.add_vertex(None);
        let destination = builder.add_vertex(None);
        builder.add_arc(source, destination, -1);
        builder.add_arc(destination, source, 0);
        let graph = AdjacencyListGraph::from_definition(&builder.build());
        let mut observer = MetricsAlgorithmObserver::default();

        assert!(BellmanFord::run_with_metrics(&graph, source, &mut observer).is_err());
        let metrics = observer.finalize().unwrap();

        assert_eq!(metrics.iteration_count, Some(1));
        assert_eq!(metrics.update_count, 2);
    }

    fn build_small_graph() -> GraphDefinition {
        let mut builder = GraphDefinitionBuilder::default();
        let a = builder.add_vertex(None);
        let b = builder.add_vertex(None);
        let c = builder.add_vertex(None);
        let d = builder.add_vertex(None);
        let e = builder.add_vertex(None);

        builder.add_arc(a, b, 6);
        builder.add_arc(a, c, 2);
        builder.add_arc(b, d, 2);
        builder.add_arc(b, e, 9);
        builder.add_arc(c, b, 1);
        builder.add_arc(c, d, 7);
        builder.add_arc(d, e, 3);

        builder.build()
    }

    fn build_larger_graph() -> GraphDefinition {
        let mut builder = GraphDefinitionBuilder::default();

        let a = builder.add_vertex(None);
        let b = builder.add_vertex(None);
        let c = builder.add_vertex(None);
        let d = builder.add_vertex(None);
        let e = builder.add_vertex(None);
        let f = builder.add_vertex(None);
        let g = builder.add_vertex(None);
        let h = builder.add_vertex(None);
        let i = builder.add_vertex(None);
        let j = builder.add_vertex(None);
        let k = builder.add_vertex(None);

        builder.add_arc(a, b, 9);
        builder.add_arc(a, c, 4);
        builder.add_arc(a, d, 15);

        builder.add_arc(b, e, 7);
        builder.add_arc(b, f, 12);
        builder.add_arc(b, c, 2);

        builder.add_arc(c, b, 3);
        builder.add_arc(c, d, 5);
        builder.add_arc(c, f, 11);
        builder.add_arc(c, e, 16);

        builder.add_arc(d, f, 3);
        builder.add_arc(d, g, 12);
        builder.add_arc(d, c, 2);

        builder.add_arc(e, h, 9);
        builder.add_arc(e, f, 2);
        builder.add_arc(e, i, 17);

        builder.add_arc(f, e, 4);
        builder.add_arc(f, g, 6);
        builder.add_arc(f, h, 9);

        builder.add_arc(g, i, 4);
        builder.add_arc(g, j, 13);
        builder.add_arc(g, d, 1);

        builder.add_arc(h, i, 3);
        builder.add_arc(h, j, 7);

        builder.add_arc(i, j, 2);
        builder.add_arc(i, k, 9);

        builder.add_arc(j, k, 3);
        builder.add_arc(j, h, 1);

        builder.add_arc(k, g, 5);

        builder.build()
    }

    #[test]
    fn bellman_ford_computes_distances_on_small_graph() {
        let definition = build_small_graph();
        let graph_list = AdjacencyListGraph::from_definition(&definition);
        let graph_matrix = AdjacencyMatrixGraph::from_definition(&definition);

        let expected = vec![Some(0), Some(3), Some(2), Some(5), Some(8)];

        assert_eq!(
            BellmanFord::run(&graph_list, VertexId(0))
                .unwrap()
                .distances,
            expected
        );
        assert_eq!(
            BellmanFord::run(&graph_matrix, VertexId(0))
                .unwrap()
                .distances,
            expected
        );
    }

    #[test]
    fn bellman_ford_computes_distances_on_larger_graph() {
        let definition = build_larger_graph();
        let graph_list = AdjacencyListGraph::from_definition(&definition);
        let graph_matrix = AdjacencyMatrixGraph::from_definition(&definition);

        let expected = vec![
            Some(0),
            Some(7),
            Some(4),
            Some(9),
            Some(14),
            Some(12),
            Some(18),
            Some(21),
            Some(22),
            Some(24),
            Some(27),
        ];

        assert_eq!(
            BellmanFord::run(&graph_list, VertexId(0))
                .unwrap()
                .distances,
            expected
        );
        assert_eq!(
            BellmanFord::run(&graph_matrix, VertexId(0))
                .unwrap()
                .distances,
            expected
        );
    }
}
