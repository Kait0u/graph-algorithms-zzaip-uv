use crate::{
    algorithms::{
        dijkstra::{DijkstraError, HeapDijkstra, LinearDijkstra},
        results::{ResultAPSP, ResultSSSP},
    },
    data_model::graphs::{Graph, GraphRepresentation, VertexId},
    utils::experiments::algorithm_observer::MetricsAlgorithmObserver,
};

use sealed::RegularDijkstraRunner;

pub struct LinearDijkstraAPSP;

impl LinearDijkstraAPSP {
    pub fn run(graph: &Graph<impl GraphRepresentation>) -> Result<ResultAPSP, DijkstraError> {
        Self::run_internal(graph, None)
    }

    pub fn run_with_metrics(
        graph: &Graph<impl GraphRepresentation>,
        observer: &mut MetricsAlgorithmObserver,
    ) -> Result<ResultAPSP, DijkstraError> {
        Self::run_internal(graph, Some(observer))
    }
}

impl RegularDijkstraRunner for LinearDijkstraAPSP {
    fn run_regular_dijkstra(
        graph: &Graph<impl GraphRepresentation>,
        source_id: VertexId,
        observer_opt: Option<&mut MetricsAlgorithmObserver>,
    ) -> Result<ResultSSSP, DijkstraError> {
        if let Some(metrics_observer) = observer_opt {
            LinearDijkstra::run_unchecked_with_metrics(graph, source_id, metrics_observer)
        } else {
            LinearDijkstra::run_unchecked(graph, source_id)
        }
    }
}

pub struct HeapDijkstraAPSP;

impl HeapDijkstraAPSP {
    pub fn run(graph: &Graph<impl GraphRepresentation>) -> Result<ResultAPSP, DijkstraError> {
        Self::run_internal(graph, None)
    }

    pub fn run_with_metrics(
        graph: &Graph<impl GraphRepresentation>,
        observer: &mut MetricsAlgorithmObserver,
    ) -> Result<ResultAPSP, DijkstraError> {
        Self::run_internal(graph, Some(observer))
    }
}

impl RegularDijkstraRunner for HeapDijkstraAPSP {
    fn run_regular_dijkstra(
        graph: &Graph<impl GraphRepresentation>,
        source_id: VertexId,
        observer_opt: Option<&mut MetricsAlgorithmObserver>,
    ) -> Result<ResultSSSP, DijkstraError> {
        if let Some(metrics_observer) = observer_opt {
            HeapDijkstra::run_unchecked_with_metrics(graph, source_id, metrics_observer)
        } else {
            HeapDijkstra::run_unchecked(graph, source_id)
        }
    }
}

mod sealed {
    use crate::{
        algorithms::{
            dijkstra::{DijkstraError, has_negative_weights},
            results::{ResultAPSP, ResultSSSP},
        },
        data_model::graphs::{Graph, GraphRepresentation, VertexId},
        utils::experiments::algorithm_observer::{MetricsAlgorithmObserver, NoOpAlgorithmObserver},
    };

    pub trait RegularDijkstraRunner {
        fn run_regular_dijkstra(
            graph: &Graph<impl GraphRepresentation>,
            source_id: VertexId,
            observer_opt: Option<&mut MetricsAlgorithmObserver>,
        ) -> Result<ResultSSSP, DijkstraError>;

        fn run_internal(
            graph: &Graph<impl GraphRepresentation>,
            mut metrics_observer_opt: Option<&mut MetricsAlgorithmObserver>,
        ) -> Result<ResultAPSP, DijkstraError> {
            // The weights are checked once here, as part of the run, instead of
            // before every single-source Dijkstra.
            let has_negative_weights: bool = match metrics_observer_opt.as_deref_mut() {
                Some(metrics_observer) => has_negative_weights(graph, metrics_observer),
                None => has_negative_weights(graph, &mut NoOpAlgorithmObserver),
            };
            if has_negative_weights {
                return Err(DijkstraError::NegativeWeight);
            }

            let vertex_count: usize = graph.vertex_count();
            let mut distances: Vec<Vec<Option<i64>>> = Vec::with_capacity(vertex_count);
            let mut predecessors: Vec<Vec<Option<VertexId>>> = Vec::with_capacity(vertex_count);

            for idx in 0..vertex_count {
                // Option<&mut T> cannot be copied, so passing it as is would hand it over
                // for good in the first iteration. as_deref_mut() lends the same observer
                // for one call only and gives it back, so every source adds to the same
                // counters. It needs `mut` on the parameter because it borrows the variable.
                let sssp_results = Self::run_regular_dijkstra(
                    graph,
                    VertexId(idx),
                    metrics_observer_opt.as_deref_mut(),
                )?;

                distances.push(sssp_results.distances);
                predecessors.push(sssp_results.predecessors);
            }

            Ok(ResultAPSP {
                distances,
                predecessors,
            })
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{HeapDijkstraAPSP, LinearDijkstraAPSP};
    use crate::algorithms::dijkstra::DijkstraError;
    use crate::algorithms::floyd_warshall::FloydWarshall;
    use crate::data_model::graphs::{
        AdjacencyListGraph, AdjacencyMatrixGraph, GraphDefinitionBuilder,
    };
    use crate::utils::experiments::graph_generator::RandomGraphGenerator;

    /// Both Dijkstra-based APSP variants must give the same distances as Floyd-Warshall.
    #[test]
    fn dijkstra_apsp_matches_floyd_warshall() {
        const VERTEX_COUNT: u16 = 25;
        const MAX_WEIGHT_FACTOR: f64 = 1.1;
        const SEED: u64 = 42;
        let mut generator = RandomGraphGenerator::new(SEED);

        for density in [0.05, 0.3, 1.0] {
            let definition = generator
                .random_graph(VERTEX_COUNT, density, Some(MAX_WEIGHT_FACTOR))
                .unwrap();
            let expected = FloydWarshall::run(&AdjacencyMatrixGraph::from_definition(&definition))
                .unwrap()
                .distances;
            let list = AdjacencyListGraph::from_definition(&definition);

            assert_eq!(
                LinearDijkstraAPSP::run(&list).unwrap().distances,
                expected,
                "linear, density={density}"
            );
            assert_eq!(
                HeapDijkstraAPSP::run(&list).unwrap().distances,
                expected,
                "heap, density={density}"
            );
        }
    }
    /// A negative weight must be reported once at the start, not silently ignored.
    #[test]
    fn dijkstra_apsp_rejects_negative_weights() {
        let mut builder = GraphDefinitionBuilder::default();
        let first = builder.add_vertex(None);
        let second = builder.add_vertex(None);
        builder.add_arc(first, second, -1);
        let list = AdjacencyListGraph::from_definition(&builder.build());

        assert!(matches!(
            LinearDijkstraAPSP::run(&list),
            Err(DijkstraError::NegativeWeight)
        ));
        assert!(matches!(
            HeapDijkstraAPSP::run(&list),
            Err(DijkstraError::NegativeWeight)
        ));
    }
}
