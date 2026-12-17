use std::{error::Error, path::Path};

use experiment_shared::output::MeasurementKind;
use experiment_shared::runner::{
    Measurement, REPETITION_COUNT, experiment_plan, run_experiment_plan,
};
use experiment_shared::suite::Suite;
use graph_core::{
    data_model::metrics::{AlgorithmExecutionMetrics, AlgorithmMetrics},
    utils::experiments::algorithm_observer::MetricsAlgorithmObserver,
};

const RESULTS_DIRECTORY: &str = "results";

struct Memory;

impl Measurement for Memory {
    /// Memory context for CSV export.
    fn kind(&self) -> MeasurementKind {
        MeasurementKind::Memory
    }

    /// Measure peak tracked heap allocation on the current thread.
    fn measure(
        &self,
        run: &mut dyn FnMut(Option<&mut MetricsAlgorithmObserver>) -> Result<(), String>,
    ) -> Result<AlgorithmMetrics, String> {
        let mut result = Ok(());
        // Only the algorithm runs inside this closure, not graph preparation or CSV output.
        let allocations = allocation_counter::measure(|| {
            result = run(None);
        });
        result.map(|()| AlgorithmMetrics {
            execution: AlgorithmExecutionMetrics {
                wall_clock_time: None,
                auxiliary_memory_bytes: Some(allocations.bytes_max),
            },
            logic: None,
        })
    }
}

/// Run memory measurements for all graph configurations.
fn main() -> Result<(), Box<dyn Error>> {
    logging_config::configure_logging();
    let suite: Suite = Suite::from_args(std::env::args().skip(1))?;
    let directory = run_experiment_plan(
        suite,
        &experiment_plan(suite),
        REPETITION_COUNT,
        Path::new(RESULTS_DIRECTORY),
        &Memory,
    )?;
    log::info!("Results saved in {}.", directory.display());
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::{Measurement, Memory};
    use graph_core::{
        algorithms::dijkstra::HeapDijkstra,
        data_model::graphs::{AdjacencyListGraph, GraphDefinitionBuilder},
    };
    use std::hint::black_box;

    /// Allocation totals reset between measurements.
    #[test]
    fn memory_measurements_are_independent() {
        let mut run = |observer: Option<&mut super::MetricsAlgorithmObserver>| {
            assert!(observer.is_none());
            black_box(vec![0_u8; 1024]);
            Ok(())
        };
        let first = Memory.measure(&mut run).unwrap();
        let second = Memory.measure(&mut run).unwrap();
        assert!(first.execution.auxiliary_memory_bytes.unwrap() > 0);
        assert_eq!(
            first.execution.auxiliary_memory_bytes,
            second.execution.auxiliary_memory_bytes
        );
        assert!(first.execution.wall_clock_time.is_none());
        assert!(second.execution.wall_clock_time.is_none());
        assert!(first.logic.is_none());
        assert!(second.logic.is_none());
    }

    /// Return the error reported by the measured invocation.
    #[test]
    fn memory_preserves_invocation_errors() {
        let mut run = |_: Option<&mut super::MetricsAlgorithmObserver>| {
            Err("Expected test failure".to_owned())
        };

        assert_eq!(
            Memory.measure(&mut run).unwrap_err(),
            "Expected test failure"
        );
    }

    /// Repeating Dijkstra should give the same allocation counts.
    #[test]
    fn dijkstra_memory_measurements_are_independent() {
        let mut builder = GraphDefinitionBuilder::default();
        let source = builder.add_vertex(None);
        let destination = builder.add_vertex(None);
        builder.add_arc(source, destination, 1);
        let graph = AdjacencyListGraph::from_definition(&builder.build());

        let mut first_result = None;
        let first = allocation_counter::measure(|| {
            first_result = Some(HeapDijkstra::run(black_box(&graph), source));
        });
        black_box(&first_result);
        drop(first_result);

        let mut second_result = None;
        let second = allocation_counter::measure(|| {
            second_result = Some(HeapDijkstra::run(black_box(&graph), source));
        });
        black_box(&second_result);
        assert!(first.bytes_max > 0);
        assert_eq!(first.bytes_max, second.bytes_max);
        assert_eq!(first.count_total, second.count_total);
    }
}
