use crate::data_model::metrics::AlgorithmLogicMetrics;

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
    fn on_vertex_expanded(&mut self) {}
}

pub struct NoOpAlgorithmObserver;
impl AlgorithmObserver for NoOpAlgorithmObserver {}

#[derive(Default)]
pub struct MetricsAlgorithmObserver {
    metrics: AlgorithmLogicMetrics,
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

    fn on_vertex_expanded(&mut self) {
        self.metrics.increment_expanded_vertices_count();
    }
}
