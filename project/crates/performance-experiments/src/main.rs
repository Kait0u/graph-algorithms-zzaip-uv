use std::{error::Error, path::Path, time::Instant};

use experiment_shared::output::MeasurementKind;
use experiment_shared::runner::{
    Measurement, REPETITION_COUNT, experiment_plan, run_experiment_plan,
};
use graph_core::data_model::metrics::AlgorithmExecutionMetrics;

const RESULTS_DIRECTORY: &str = "results";

struct Timing;

impl Measurement for Timing {
    /// Timing context for CSV export.
    fn kind(&self) -> MeasurementKind {
        MeasurementKind::Timing
    }

    /// Collect operation counts in a separate invocation.
    fn collect_logic_metrics(&self) -> bool {
        true
    }

    /// Measure elapsed time without collecting logical counters.
    fn measure(
        &self,
        run: &mut dyn FnMut() -> Result<(), String>,
    ) -> Result<AlgorithmExecutionMetrics, String> {
        let start = Instant::now();
        run()?;
        Ok(AlgorithmExecutionMetrics {
            wall_clock_time: Some(start.elapsed()),
            auxiliary_memory_bytes: None,
        })
    }
}

/// Run timing and counter measurements for all graph configurations.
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
        let mut run = || {
            called = true;
            Ok(())
        };
        let metrics = Timing.measure(&mut run).unwrap();

        assert!(called);
        assert!(metrics.wall_clock_time.is_some());
        assert!(metrics.auxiliary_memory_bytes.is_none());
    }

    /// Return the error reported by the measured invocation.
    #[test]
    fn timing_preserves_invocation_errors() {
        let mut run = || Err("Expected test failure".to_owned());

        assert_eq!(
            Timing.measure(&mut run).unwrap_err(),
            "Expected test failure"
        );
    }
}
