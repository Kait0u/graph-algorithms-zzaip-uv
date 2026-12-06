use crate::{
    algorithms::results::ResultAPSP,
    data_model::graphs::{AdjacencyMatrixGraph, VertexId},
    utils::experiments::algorithm_observer::{AlgorithmObserver, NoOpAlgorithmObserver},
};

#[derive(Debug)]
pub enum FloydWarshallError {
    NegativeCycle,
    DistanceOverflow,
}

pub struct FloydWarshall;

impl FloydWarshall {
    pub fn run(graph: &AdjacencyMatrixGraph) -> Result<ResultAPSP, FloydWarshallError> {
        Self::run_internal(graph, &mut NoOpAlgorithmObserver)
    }

    pub fn run_with_metrics<O: AlgorithmObserver>(
        graph: &AdjacencyMatrixGraph,
        observer: &mut O,
    ) -> Result<ResultAPSP, FloydWarshallError> {
        Self::run_internal(graph, observer)
    }

    fn run_internal<O: AlgorithmObserver>(
        graph: &AdjacencyMatrixGraph,
        observer: &mut O,
    ) -> Result<ResultAPSP, FloydWarshallError> {
        let vertex_count = graph.vertex_count();

        let mut distance_matrix: Vec<Vec<Option<i64>>> =
            vec![vec![None; vertex_count]; vertex_count];
        let mut predecessor_matrix: Vec<Vec<Option<VertexId>>> =
            vec![vec![None; vertex_count]; vertex_count];

        for source_idx in 0..vertex_count {
            for target_idx in 0..vertex_count {
                let source_id = VertexId(source_idx);
                let target_id = VertexId(target_idx);

                observer.on_comparison();
                if source_idx == target_idx {
                    distance_matrix[source_idx][target_idx] = Some(0);
                    observer.on_datastructure_op();
                    predecessor_matrix[source_idx][target_idx] = Some(source_id);
                    observer.on_datastructure_op();
                } else {
                    observer.on_datastructure_op();
                    observer.on_comparison();
                    if let Some(arc) = graph.get_arc(source_id, target_id) {
                        distance_matrix[source_idx][target_idx] = Some(arc.weight);
                        observer.on_datastructure_op();
                        predecessor_matrix[source_idx][target_idx] = Some(source_id);
                        observer.on_datastructure_op();
                    }
                }
                // Otherwise, it's None and None - but we already have that by default
            }
        }

        for intermediate_idx in 0..vertex_count {
            for source_idx in 0..vertex_count {
                for target_idx in 0..vertex_count {
                    let distance_source_target = distance_matrix[source_idx][target_idx];
                    observer.on_datastructure_op();

                    // If any intermediate result is None, we will not improve, so skip
                    let distance_via_intermediate = {
                        observer.on_datastructure_op();
                        observer.on_comparison();
                        let Some(distance_source_intermediate) =
                            distance_matrix[source_idx][intermediate_idx]
                        else {
                            continue;
                        };
                        observer.on_datastructure_op();
                        observer.on_comparison();
                        let Some(distance_intermediate_target) =
                            distance_matrix[intermediate_idx][target_idx]
                        else {
                            continue;
                        };

                        distance_source_intermediate
                            .checked_add(distance_intermediate_target)
                            .ok_or(FloydWarshallError::DistanceOverflow)?
                    };

                    observer.on_comparison();
                    if distance_source_target.is_none_or(|value| {
                        observer.on_comparison();
                        value > distance_via_intermediate
                    }) {
                        distance_matrix[source_idx][target_idx] = Some(distance_via_intermediate);
                        observer.on_datastructure_op();
                        observer.on_datastructure_op(); // Read the predecessor of the target.
                        predecessor_matrix[source_idx][target_idx] =
                            predecessor_matrix[intermediate_idx][target_idx];
                        observer.on_datastructure_op();
                        observer.on_update();
                    }
                }
            }
        }

        // Negative Cycle check.
        for vertex_idx in 0..vertex_count {
            observer.on_datastructure_op();
            observer.on_comparison();
            if distance_matrix[vertex_idx][vertex_idx].is_some_and(|value| {
                observer.on_comparison();
                value < 0
            }) {
                return Err(FloydWarshallError::NegativeCycle);
            }
        }

        Ok(ResultAPSP {
            distances: distance_matrix,
            predecessors: predecessor_matrix,
        })
    }
}
