//! Collect logical operation counts independently of timing and memory measurements.

use std::{error::Error, path::Path};

use experiment_shared::output::MeasurementKind;
use experiment_shared::runner::{
    Measurement, REPETITION_COUNT, experiment_plan, run_experiment_plan,
};
use experiment_shared::suite::Suite;
use graph_core::{
    data_model::metrics::AlgorithmMetrics,
    utils::experiments::algorithm_observer::{AlgorithmObserver, MetricsAlgorithmObserver},
};

const RESULTS_DIRECTORY: &str = "results";

/// Collects only the explicit logical operations reported by an algorithm.
struct Logic;

impl Measurement for Logic {
    /// Logical-counter context for CSV export.
    fn kind(&self) -> MeasurementKind {
        MeasurementKind::Logic
    }

    /// Runs the algorithm once with a fresh observer, without timing or memory instrumentation.
    fn measure(
        &self,
        run: &mut dyn FnMut(Option<&mut MetricsAlgorithmObserver>) -> Result<(), String>,
    ) -> Result<AlgorithmMetrics, String> {
        let mut observer = MetricsAlgorithmObserver::default();
        run(Some(&mut observer))?;
        Ok(AlgorithmMetrics {
            logic: observer.finalize(),
            ..AlgorithmMetrics::default()
        })
    }
}

/// Run logical-counter measurements for all graph configurations.
fn main() -> Result<(), Box<dyn Error>> {
    logging_config::configure_logging();
    let suite: Suite = Suite::from_args(std::env::args().skip(1))?;
    let directory = run_experiment_plan(
        suite,
        &experiment_plan(suite),
        REPETITION_COUNT,
        Path::new(RESULTS_DIRECTORY),
        &Logic,
    )?;
    log::info!("Results saved in {}.", directory.display());
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::{AlgorithmObserver, Logic, Measurement, MetricsAlgorithmObserver};

    /// Logical measurements invoke once, reset counters and leave time and memory unset.
    #[test]
    fn logic_collects_only_independent_counters() {
        let mut calls = 0;
        let mut run = |observer: Option<&mut MetricsAlgorithmObserver>| {
            calls += 1;
            let observer = observer.expect("Logical measurement requires an observer.");
            observer.on_comparison();
            observer.on_datastructure_op();
            observer.on_update();
            Ok(())
        };
        let first = Logic.measure(&mut run).unwrap();
        let second = Logic.measure(&mut run).unwrap();
        assert_eq!(calls, 2);
        for metrics in [first, second] {
            let logic = metrics.logic.unwrap();
            assert_eq!(logic.comparison_count, 1);
            assert_eq!(logic.datastructure_op_count, 1);
            assert_eq!(logic.update_count, 1);
            assert!(metrics.execution.wall_clock_time.is_none());
            assert!(metrics.execution.auxiliary_memory_bytes.is_none());
        }
    }

    /// Logical measurements preserve errors from the algorithm invocation.
    #[test]
    fn logic_preserves_invocation_errors() {
        let mut run =
            |_: Option<&mut MetricsAlgorithmObserver>| Err("Expected test failure".to_owned());
        assert_eq!(
            Logic.measure(&mut run).unwrap_err(),
            "Expected test failure"
        );
    }
}
