use min_heap::MinHeap;

use crate::{
    algorithms::{a_star::heuristics::Heuristic, results::ResultSPSP},
    data_model::graphs::{Graph, GraphRepresentation, GraphVertex, VertexId},
    utils::experiments::algorithm_observer::{
        AlgorithmObserver, MetricsAlgorithmObserver, NoOpAlgorithmObserver,
    },
};

pub enum AstarError {
    PathNotFound,
    MissingCoordinates,
    DistanceOverflow,
}

// -------------------------------------------------------------------------------------------------
// LINEAR A*
// -------------------------------------------------------------------------------------------------

pub struct LinearAstar;

impl LinearAstar {
    pub fn run(
        graph: &Graph<impl GraphRepresentation>,
        source_id: VertexId,
        target_id: VertexId,
        heuristic: &impl Heuristic,
    ) -> Result<ResultSPSP, AstarError> {
        Self::run_internal(
            graph,
            source_id,
            target_id,
            heuristic,
            &mut NoOpAlgorithmObserver,
        )
    }

    pub fn run_with_metrics(
        graph: &Graph<impl GraphRepresentation>,
        source_id: VertexId,
        target_id: VertexId,
        heuristic: &impl Heuristic,
        observer: &mut MetricsAlgorithmObserver,
    ) -> Result<ResultSPSP, AstarError> {
        Self::run_internal(graph, source_id, target_id, heuristic, observer)
    }

    fn run_internal<O: AlgorithmObserver, H: Heuristic>(
        graph: &Graph<impl GraphRepresentation>,
        source_id: VertexId,
        target_id: VertexId,
        heuristic: &H,
        observer: &mut O,
    ) -> Result<ResultSPSP, AstarError> {
        observer.on_a_star_start();

        let vertex_count = graph.vertex_count();
        let target_vtx = graph.vertices()[target_id.0];
        observer.on_datastructure_op();

        let mut predecessors: Vec<Option<VertexId>> = vec![None; vertex_count];
        let mut distances: Vec<Option<i64>> = vec![None; vertex_count];

        // Keep track of vertices we've already picked.
        let mut settled: Vec<bool> = vec![false; vertex_count];
        let premade_heuristic = |other: &GraphVertex| heuristic.estimate(other, &target_vtx);

        distances[source_id.0] = Some(0);
        observer.on_datastructure_op();

        while let Some((current_id, current_distance)) = Self::find_most_preferential_unsettled(
            graph,
            &distances,
            &settled,
            &premade_heuristic,
            observer,
        )? {
            settled[current_id.0] = true;
            observer.on_datastructure_op();

            observer.on_comparison();
            if current_id == target_id {
                let distance = current_distance;
                let path = reconstruct_path(&predecessors, target_id);
                let result = ResultSPSP { distance, path };
                return Ok(result);
            }

            observer.on_vertex_expanded(current_id);
            for arc in graph.outgoing_arcs(current_id) {
                observer.on_datastructure_op();
                let arc_destination_id = arc.destination;

                let candidate_distance = current_distance
                    .checked_add(arc.weight)
                    .ok_or(AstarError::DistanceOverflow)?;
                let known_distance = distances[arc_destination_id.0];
                observer.on_datastructure_op();

                observer.on_comparison();
                if known_distance.is_none_or(|val| {
                    observer.on_comparison();
                    candidate_distance < val
                }) {
                    predecessors[arc_destination_id.0] = Some(current_id);
                    observer.on_datastructure_op();
                    distances[arc_destination_id.0] = Some(candidate_distance);
                    observer.on_datastructure_op();
                    observer.on_update();
                }
            }
        }

        // Last resort - path not found.
        Err(AstarError::PathNotFound)
    }

    fn find_most_preferential_unsettled<R: GraphRepresentation, O: AlgorithmObserver>(
        graph: &Graph<R>,
        distances: &[Option<i64>],
        settled: &[bool],
        premade_heuristic: &impl Fn(&GraphVertex) -> Option<f64>,
        observer: &mut O,
    ) -> Result<Option<(VertexId, i64)>, AstarError> {
        let mut best: Option<(VertexId, i64, f64)> = None;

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

            let vtx = graph.vertices()[vertex_index];
            observer.on_datastructure_op();

            let priority =
                distance as f64 + premade_heuristic(&vtx).ok_or(AstarError::MissingCoordinates)?;

            observer.on_comparison();
            if best.is_none_or(|(_, _, best_priority)| {
                observer.on_comparison();
                priority < best_priority
            }) {
                best = Some((VertexId(vertex_index), distance, priority));
            }
        }

        Ok(best.map(|(vertex_id, distance, _)| (vertex_id, distance)))
    }
}

// -------------------------------------------------------------------------------------------------
// HEAP A*
// -------------------------------------------------------------------------------------------------

pub struct HeapAstar;

impl HeapAstar {
    pub fn run(
        graph: &Graph<impl GraphRepresentation>,
        source_id: VertexId,
        target_id: VertexId,
        heuristic: &impl Heuristic,
    ) -> Result<ResultSPSP, AstarError> {
        Self::run_internal(
            graph,
            source_id,
            target_id,
            heuristic,
            &mut NoOpAlgorithmObserver,
        )
    }

    pub fn run_with_metrics(
        graph: &Graph<impl GraphRepresentation>,
        source_id: VertexId,
        target_id: VertexId,
        heuristic: &impl Heuristic,
        observer: &mut MetricsAlgorithmObserver,
    ) -> Result<ResultSPSP, AstarError> {
        Self::run_internal(graph, source_id, target_id, heuristic, observer)
    }

    fn run_internal<O: AlgorithmObserver, H: Heuristic>(
        graph: &Graph<impl GraphRepresentation>,
        source_id: VertexId,
        target_id: VertexId,
        heuristic: &H,
        observer: &mut O,
    ) -> Result<ResultSPSP, AstarError> {
        observer.on_a_star_start();

        let vertex_count = graph.vertex_count();
        let source_vtx = graph.vertices()[source_id.0];
        observer.on_datastructure_op();

        let target_vtx = graph.vertices()[target_id.0];
        observer.on_datastructure_op();

        let mut predecessors: Vec<Option<VertexId>> = vec![None; vertex_count];
        let mut distances: Vec<Option<i64>> = vec![None; vertex_count];
        let mut heap = MinHeap::<HeapEntry>::new();

        distances[source_id.0] = Some(0);
        observer.on_datastructure_op();

        let priority = heuristic
            .estimate(&source_vtx, &target_vtx)
            .ok_or(AstarError::MissingCoordinates)?;
        heap.push(HeapEntry::new(source_id, 0, priority));
        observer.on_datastructure_op();

        loop {
            // Count every pop attempt, including the final one on an empty heap.
            observer.on_datastructure_op();
            let Some(entry) = heap.pop() else {
                break;
            };
            // Distances only decrease, so a different stored distance means this queue entry is outdated.
            observer.on_datastructure_op();
            observer.on_comparison();
            if distances[entry.vertex_id.0] != Some(entry.distance) {
                continue;
            }

            observer.on_comparison();
            if entry.vertex_id == target_id {
                let distance = entry.distance;
                let path = reconstruct_path(&predecessors, target_id);
                let result = ResultSPSP { distance, path };
                return Ok(result);
            }

            // Count only vertices whose outgoing arcs are examined (even if there are none)
            observer.on_vertex_expanded(entry.vertex_id);

            for arc in graph.outgoing_arcs(entry.vertex_id) {
                observer.on_datastructure_op();
                let arc_destination_id = arc.destination;
                let arc_target_vtx = graph.vertices()[arc_destination_id.0];
                observer.on_datastructure_op();

                let candidate_distance = entry
                    .distance
                    .checked_add(arc.weight)
                    .ok_or(AstarError::DistanceOverflow)?;
                let known_distance = distances[arc_destination_id.0];
                observer.on_datastructure_op();

                observer.on_comparison();
                if known_distance.is_none_or(|val| {
                    observer.on_comparison();
                    candidate_distance < val
                }) {
                    predecessors[arc_destination_id.0] = Some(entry.vertex_id);
                    observer.on_datastructure_op();
                    distances[arc_destination_id.0] = Some(candidate_distance);
                    observer.on_datastructure_op();

                    let priority = candidate_distance as f64
                        + heuristic
                            .estimate(&arc_target_vtx, &target_vtx)
                            .ok_or(AstarError::MissingCoordinates)?;
                    heap.push(HeapEntry::new(
                        arc_destination_id,
                        candidate_distance,
                        priority,
                    ));
                    observer.on_datastructure_op();

                    observer.on_update();
                }
            }
        }

        // Last resort - path not found.
        Err(AstarError::PathNotFound)
    }
}

// -------------------------------------------------------------------------------------------------
// PATH RECONSTRUCTION
// -------------------------------------------------------------------------------------------------

fn reconstruct_path(predecessors: &[Option<VertexId>], target_id: VertexId) -> Vec<VertexId> {
    let mut path = vec![target_id];

    let mut current_id = target_id;
    while let Some(previous_id) = predecessors[current_id.0] {
        path.push(previous_id);
        current_id = previous_id;
    }

    path.reverse();
    path
}

// -------------------------------------------------------------------------------------------------
// HEAP ENTRY
// -------------------------------------------------------------------------------------------------

#[derive(Debug, Clone, Copy)]
struct HeapEntry {
    vertex_id: VertexId,
    distance: i64,
    priority: f64,
}

impl HeapEntry {
    fn new(vertex_id: VertexId, distance: i64, priority: f64) -> HeapEntry {
        HeapEntry {
            vertex_id,
            distance,
            priority,
        }
    }
}

impl PartialEq for HeapEntry {
    fn eq(&self, other: &Self) -> bool {
        self.cmp(other) == std::cmp::Ordering::Equal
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
        self.priority.total_cmp(&other.priority)
    }
}

// -------------------------------------------------------------------------------------------------
