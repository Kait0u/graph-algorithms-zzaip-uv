use std::{error::Error, path::Path, time::Instant};

use experiment_shared::output::MeasurementKind;
use experiment_shared::runner::{
    Measurement, REPETITION_COUNT, experiment_plan, run_experiment_plan,
};
use graph_core::{
    data_model::metrics::{AlgorithmExecutionMetrics, AlgorithmMetrics},
    utils::experiments::algorithm_observer::MetricsAlgorithmObserver,
};

const RESULTS_DIRECTORY: &str = "results";

struct Timing;

impl Measurement for Timing {
    /// Timing context for CSV export.
    fn kind(&self) -> MeasurementKind {
        MeasurementKind::Timing
    }

    /// Measure elapsed time without collecting logical counters.
    fn measure(
        &self,
        run: &mut dyn FnMut(Option<&mut MetricsAlgorithmObserver>) -> Result<(), String>,
    ) -> Result<AlgorithmMetrics, String> {
        let start = Instant::now();
        run(None)?;
        Ok(AlgorithmMetrics {
            execution: AlgorithmExecutionMetrics {
                wall_clock_time: Some(start.elapsed()),
                auxiliary_memory_bytes: None,
            },
            logic: None,
        })
    }
}

/// Run timing measurements for all graph configurations.
fn main() -> Result<(), Box<dyn Error>> {
    logging_config::configure_logging();
    let directory = run_experiment_plan(
        &experiment_plan(),
        REPETITION_COUNT,
        Path::new(RESULTS_DIRECTORY),
        &Timing,
    )?;
    log::info!("Results saved in {}.", directory.display());
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::{Measurement, Timing};

    /// Timing sets the duration and leaves memory unset.
    #[test]
    fn timing_provides_only_elapsed_duration() {
        let mut called = false;
        let mut run = |observer: Option<&mut super::MetricsAlgorithmObserver>| {
            assert!(observer.is_none());
            assert!(!called);
            called = true;
            Ok(())
        };
        let metrics = Timing.measure(&mut run).unwrap();

        assert!(called);
        assert!(metrics.execution.wall_clock_time.is_some());
        assert!(metrics.execution.auxiliary_memory_bytes.is_none());
        assert!(metrics.logic.is_none());
    }

    /// Return the error reported by the measured invocation.
    #[test]
    fn timing_preserves_invocation_errors() {
        let mut run = |_: Option<&mut super::MetricsAlgorithmObserver>| {
            Err("Expected test failure".to_owned())
        };

        assert_eq!(
            Timing.measure(&mut run).unwrap_err(),
            "Expected test failure"
        );
    }
}
