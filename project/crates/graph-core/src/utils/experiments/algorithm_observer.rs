use crate::data_model::{graphs::VertexId, metrics::AlgorithmLogicMetrics};

pub trait AlgorithmObserver {
    fn finalize(&self) -> Option<AlgorithmLogicMetrics> {
        None
    }

    fn on_comparison(&mut self) {}
    fn on_update(&mut self) {}
    fn on_datastructure_op(&mut self) {}
    fn on_bellman_ford_start(&mut self) {}
    /// Mark expansion counting as active before A* processes any vertices.
    fn on_a_star_start(&mut self) {}
    fn on_iteration_complete(&mut self) {}
    fn on_vertex_expanded(&mut self, _vertex_id: VertexId) {}
}

pub struct NoOpAlgorithmObserver;
impl AlgorithmObserver for NoOpAlgorithmObserver {}

#[derive(Default)]
pub struct MetricsAlgorithmObserver {
    metrics: AlgorithmLogicMetrics,
    /// Expanded vertices in expansion order, kept only when recording was requested.
    expanded_vertices: Option<Vec<VertexId>>,
}

impl MetricsAlgorithmObserver {
    /// An observer that also remembers which vertices were expanded, and in what order.
    pub fn recording_expanded_vertices() -> Self {
        Self {
            metrics: AlgorithmLogicMetrics::default(),
            expanded_vertices: Some(Vec::new()),
        }
    }

    /// The expanded vertices in expansion order, or `None` if recording was not requested.
    pub fn expanded_vertices(&self) -> Option<&[VertexId]> {
        self.expanded_vertices.as_deref()
    }
}

impl AlgorithmObserver for MetricsAlgorithmObserver {
    fn finalize(&self) -> Option<AlgorithmLogicMetrics> {
        Some(self.metrics)
    }

    fn on_comparison(&mut self) {
        self.metrics.increment_comparison_count();
    }

    fn on_update(&mut self) {
        self.metrics.increment_update_count();
    }

    fn on_datastructure_op(&mut self) {
        self.metrics.increment_datastructure_op_count();
    }

    fn on_bellman_ford_start(&mut self) {
        // Preserve a measured zero when BF finishes without a single iteration.
        self.metrics.iteration_count = Some(0);
    }

    fn on_a_star_start(&mut self) {
        // Preserve a measured zero when A* finishes without expanding any vertex.
        self.metrics.expanded_vertices_count = Some(0);
    }

    fn on_iteration_complete(&mut self) {
        self.metrics.increment_iteration_count();
    }

    fn on_vertex_expanded(&mut self, vertex_id: VertexId) {
        self.metrics.increment_expanded_vertices_count();
        if let Some(expanded_vertices) = self.expanded_vertices.as_mut() {
            expanded_vertices.push(vertex_id);
        }
    }
}
