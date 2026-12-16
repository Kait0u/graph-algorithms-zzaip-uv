use min_heap::MinHeap;

use crate::{
    algorithms::results::ResultSSSP,
    data_model::graphs::{Graph, GraphRepresentation, VertexId},
    utils::experiments::algorithm_observer::{
        AlgorithmObserver, MetricsAlgorithmObserver, NoOpAlgorithmObserver,
    },
};

#[derive(Debug)]
pub enum DijkstraError {
    NegativeWeight,
    DistanceOverflow,
}

/// Whether a run starts by scanning the graph for negative weights.
#[derive(Clone, Copy, PartialEq, Eq)]
enum WeightCheck {
    Perform,
    Skip,
}

// -------------------------------------------------------------------------------------------------
// LINEAR Dijkstra
// -------------------------------------------------------------------------------------------------

pub struct LinearDijkstra;

impl LinearDijkstra {
    pub fn run(
        graph: &Graph<impl GraphRepresentation>,
        source_id: VertexId,
    ) -> Result<ResultSSSP, DijkstraError> {
        Self::run_internal(
            graph,
            source_id,
            &mut NoOpAlgorithmObserver,
            WeightCheck::Perform,
        )
    }

    pub fn run_with_metrics(
        graph: &Graph<impl GraphRepresentation>,
        source_id: VertexId,
        observer: &mut MetricsAlgorithmObserver,
    ) -> Result<ResultSSSP, DijkstraError> {
        Self::run_internal(graph, source_id, observer, WeightCheck::Perform)
    }

    /// Like `run`, but trusts the caller that the graph has no negative weights.
    ///
    /// Crate-private, because a negative weight would give a wrong result without an error.
    pub(crate) fn run_unchecked(
        graph: &Graph<impl GraphRepresentation>,
        source_id: VertexId,
    ) -> Result<ResultSSSP, DijkstraError> {
        Self::run_internal(
            graph,
            source_id,
            &mut NoOpAlgorithmObserver,
            WeightCheck::Skip,
        )
    }

    /// Like `run_with_metrics`, but trusts the caller that there are no negative weights.
    pub(crate) fn run_unchecked_with_metrics(
        graph: &Graph<impl GraphRepresentation>,
        source_id: VertexId,
        observer: &mut MetricsAlgorithmObserver,
    ) -> Result<ResultSSSP, DijkstraError> {
        Self::run_internal(graph, source_id, observer, WeightCheck::Skip)
    }

    fn run_internal<O: AlgorithmObserver>(
        graph: &Graph<impl GraphRepresentation>,
        source_id: VertexId,
        observer: &mut O,
        weight_check: WeightCheck,
    ) -> Result<ResultSSSP, DijkstraError> {
        let vertex_count = graph.vertex_count();
        if weight_check == WeightCheck::Perform && has_negative_weights(graph, observer) {
            return Err(DijkstraError::NegativeWeight);
        }

        let mut predecessors: Vec<Option<VertexId>> = vec![None; vertex_count];
        let mut distances: Vec<Option<i64>> = vec![None; vertex_count];
        distances[source_id.0] = Some(0);
        observer.on_datastructure_op();

        // Keep track of vertices we've already picked.
        let mut settled: Vec<bool> = vec![false; vertex_count];

        for _ in 0..(vertex_count - 1) {
            let Some((current_vertex, current_distance)) =
                Self::find_closest_unsettled(&distances, &settled, observer)
            else {
                break;
            };

            settled[current_vertex.0] = true;
            observer.on_datastructure_op();

            for arc in graph.outgoing_arcs(current_vertex) {
                observer.on_datastructure_op();
                let neighbor_id = arc.destination;
                let edge_weight = arc.weight; // Cost of going from the current vertex to its neighbor.

                let candidate_distance = current_distance
                    .checked_add(edge_weight)
                    .ok_or(DijkstraError::DistanceOverflow)?;
                let known_distance = distances[neighbor_id.0];
                observer.on_datastructure_op();

                // Save this path if it's the first one found or shorter than the previous one.
                observer.on_comparison();
                if known_distance.is_none_or(|distance| {
                    observer.on_comparison();
                    candidate_distance < distance
                }) {
                    distances[neighbor_id.0] = Some(candidate_distance);
                    observer.on_datastructure_op();
                    predecessors[neighbor_id.0] = Some(current_vertex);
                    observer.on_datastructure_op();

                    observer.on_update();
                }
            }
        }

        Ok(ResultSSSP {
            distances,
            predecessors,
        })
    }

    fn find_closest_unsettled<O: AlgorithmObserver>(
        distances: &[Option<i64>],
        settled: &[bool],
        observer: &mut O,
    ) -> Option<(VertexId, i64)> {
        let mut closest: Option<(VertexId, i64)> = None;

        for (vertex_index, is_settled) in settled.iter().enumerate() {
            observer.on_datastructure_op();
            observer.on_comparison();
            if *is_settled {
                continue;
            }

            observer.on_datastructure_op();
            observer.on_comparison();
            let Some(distance) = distances[vertex_index] else {
                continue;
            };

            observer.on_comparison();
            if closest.is_none_or(|(_, closest_distance)| {
                observer.on_comparison();
                distance < closest_distance
            }) {
                closest = Some((VertexId(vertex_index), distance));
            }
        }

        closest
    }
}

// -------------------------------------------------------------------------------------------------
// HEAP Dijkstra
// -------------------------------------------------------------------------------------------------

pub struct HeapDijkstra;

impl HeapDijkstra {
    pub fn run(
        graph: &Graph<impl GraphRepresentation>,
        source_id: VertexId,
    ) -> Result<ResultSSSP, DijkstraError> {
        Self::run_internal(
            graph,
            source_id,
            &mut NoOpAlgorithmObserver,
            WeightCheck::Perform,
        )
    }

    pub fn run_with_metrics(
        graph: &Graph<impl GraphRepresentation>,
        source_id: VertexId,
        observer: &mut MetricsAlgorithmObserver,
    ) -> Result<ResultSSSP, DijkstraError> {
        Self::run_internal(graph, source_id, observer, WeightCheck::Perform)
    }

    /// Like `run`, but trusts the caller that the graph has no negative weights.
    ///
    /// Crate-private, because a negative weight would give a wrong result without an error.
    pub(crate) fn run_unchecked(
        graph: &Graph<impl GraphRepresentation>,
        source_id: VertexId,
    ) -> Result<ResultSSSP, DijkstraError> {
        Self::run_internal(
            graph,
            source_id,
            &mut NoOpAlgorithmObserver,
            WeightCheck::Skip,
        )
    }

    /// Like `run_with_metrics`, but trusts the caller that there are no negative weights.
    pub(crate) fn run_unchecked_with_metrics(
        graph: &Graph<impl GraphRepresentation>,
        source_id: VertexId,
        observer: &mut MetricsAlgorithmObserver,
    ) -> Result<ResultSSSP, DijkstraError> {
        Self::run_internal(graph, source_id, observer, WeightCheck::Skip)
    }

    fn run_internal<O: AlgorithmObserver>(
        graph: &Graph<impl GraphRepresentation>,
        source_id: VertexId,
        observer: &mut O,
        weight_check: WeightCheck,
    ) -> Result<ResultSSSP, DijkstraError> {
        let vertex_count = graph.vertex_count();
        if weight_check == WeightCheck::Perform && has_negative_weights(graph, observer) {
            return Err(DijkstraError::NegativeWeight);
        }

        let mut predecessors: Vec<Option<VertexId>> = vec![None; vertex_count];
        let mut distances: Vec<Option<i64>> = vec![None; vertex_count];
        distances[source_id.0] = Some(0);
        observer.on_datastructure_op();

        // Pick the closest queued vertex first.
        let mut heap = MinHeap::<HeapEntry>::new();
        heap.push(HeapEntry::new(source_id, 0));
        observer.on_datastructure_op();

        loop {
            observer.on_datastructure_op();
            let Some(HeapEntry {
                vertex_id: current_vertex,
                distance,
            }) = heap.pop()
            else {
                break;
            };
            let current_distance = distances[current_vertex.0].unwrap(); // Queued vertices always have a known distance.
            observer.on_datastructure_op();

            // Skip this entry if we found a shorter path since adding it to the heap.

            observer.on_comparison();
            if distance != current_distance {
                continue;
            }

            for arc in graph.outgoing_arcs(current_vertex) {
                observer.on_datastructure_op();
                let neighbor_id = arc.destination;
                let edge_weight = arc.weight; // Cost of going from the current vertex to its neighbor.

                let candidate_distance = current_distance
                    .checked_add(edge_weight)
                    .ok_or(DijkstraError::DistanceOverflow)?;

                let known_distance = distances[neighbor_id.0];
                observer.on_datastructure_op();

                // Save a better path and add the new distance to the heap.
                observer.on_comparison();
                if known_distance.is_none_or(|distance| {
                    observer.on_comparison();
                    candidate_distance < distance
                }) {
                    distances[neighbor_id.0] = Some(candidate_distance);
                    observer.on_datastructure_op();
                    predecessors[neighbor_id.0] = Some(current_vertex);
                    observer.on_datastructure_op();
                    heap.push(HeapEntry::new(neighbor_id, candidate_distance));
                    observer.on_datastructure_op();

                    observer.on_update();
                }
            }
        }

        Ok(ResultSSSP {
            distances,
            predecessors,
        })
    }
}

// -------------------------------------------------------------------------------------------------
// Dijkstra Utils
// -------------------------------------------------------------------------------------------------

/// Checks for negative weights and counts each examined arc and weight comparison.
pub(crate) fn has_negative_weights<R: GraphRepresentation, O: AlgorithmObserver>(
    graph: &Graph<R>,
    observer: &mut O,
) -> bool {
    graph.arcs().any(|arc| {
        observer.on_datastructure_op();
        observer.on_comparison();
        arc.weight.is_negative()
    })
}

#[derive(Debug, Clone, Copy)]
struct HeapEntry {
    vertex_id: VertexId,
    distance: i64,
}

impl HeapEntry {
    fn new(vertex_id: VertexId, distance: i64) -> HeapEntry {
        HeapEntry {
            vertex_id,
            distance,
        }
    }
}

impl PartialEq for HeapEntry {
    fn eq(&self, other: &Self) -> bool {
        self.distance == other.distance
    }
}

impl Eq for HeapEntry {}

impl PartialOrd for HeapEntry {
    fn partial_cmp(&self, other: &Self) -> Option<std::cmp::Ordering> {
        Some(self.cmp(other))
    }
}

impl Ord for HeapEntry {
    fn cmp(&self, other: &Self) -> std::cmp::Ordering {
        self.distance.cmp(&other.distance)
    }
}

// -------------------------------------------------------------------------------------------------
// Dijkstra Tests
// -------------------------------------------------------------------------------------------------

#[cfg(test)]
mod tests {
    use super::{HeapDijkstra, LinearDijkstra};

    use crate::data_model::graphs::{
        AdjacencyListGraph, AdjacencyMatrixGraph, GraphDefinition, GraphDefinitionBuilder, VertexId,
    };
    use crate::utils::experiments::algorithm_observer::{
        AlgorithmObserver, MetricsAlgorithmObserver,
    };

    /// Checks explicit event counts and results for both variants on a single arc.
    #[test]
    fn dijkstra_variants_record_metrics_for_a_single_arc() {
        let mut builder = GraphDefinitionBuilder::default();
        let source = builder.add_vertex(None);
        let destination = builder.add_vertex(None);
        builder.add_arc(source, destination, 1);
        let graph = AdjacencyListGraph::from_definition(&builder.build());

        let mut linear_observer = MetricsAlgorithmObserver::default();
        let linear =
            LinearDijkstra::run_with_metrics(&graph, source, &mut linear_observer).unwrap();
        let linear_metrics = linear_observer.finalize().unwrap();
        assert_eq!(
            linear.distances,
            LinearDijkstra::run(&graph, source).unwrap().distances
        );
        assert_eq!(linear_metrics.update_count, 1);
        assert_eq!(linear_metrics.comparison_count, 7);
        assert_eq!(linear_metrics.datastructure_op_count, 11);

        let mut heap_observer = MetricsAlgorithmObserver::default();
        let heap = HeapDijkstra::run_with_metrics(&graph, source, &mut heap_observer).unwrap();
        let heap_metrics = heap_observer.finalize().unwrap();
        assert_eq!(
            heap.distances,
            HeapDijkstra::run(&graph, source).unwrap().distances
        );
        assert_eq!(heap_metrics.update_count, 1);
        assert_eq!(heap_metrics.comparison_count, 4);
        assert_eq!(heap_metrics.datastructure_op_count, 13);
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
    fn dijkstra_computes_distances_on_small_graph() {
        let definition = build_small_graph();
        let graph_list = AdjacencyListGraph::from_definition(&definition);
        let graph_matrix = AdjacencyMatrixGraph::from_definition(&definition);

        let expected = vec![Some(0), Some(3), Some(2), Some(5), Some(8)];

        assert_eq!(
            HeapDijkstra::run(&graph_list, VertexId(0))
                .unwrap()
                .distances,
            expected
        );
        assert_eq!(
            HeapDijkstra::run(&graph_matrix, VertexId(0))
                .unwrap()
                .distances,
            expected
        );
        assert_eq!(
            LinearDijkstra::run(&graph_list, VertexId(0))
                .unwrap()
                .distances,
            expected
        );
        assert_eq!(
            LinearDijkstra::run(&graph_matrix, VertexId(0))
                .unwrap()
                .distances,
            expected
        );
    }

    #[test]
    fn dijkstra_computes_distances_on_larger_graph() {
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
            HeapDijkstra::run(&graph_list, VertexId(0))
                .unwrap()
                .distances,
            expected
        );
        assert_eq!(
            HeapDijkstra::run(&graph_matrix, VertexId(0))
                .unwrap()
                .distances,
            expected
        );
        assert_eq!(
            LinearDijkstra::run(&graph_list, VertexId(0))
                .unwrap()
                .distances,
            expected
        );
        assert_eq!(
            LinearDijkstra::run(&graph_matrix, VertexId(0))
                .unwrap()
                .distances,
            expected
        );
    }
}
