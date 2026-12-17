use std::{error::Error, path::Path, time::Instant};

use experiment_shared::output::MeasurementKind;
use experiment_shared::runner::{
    Measurement, TIMING_REPETITION_COUNT, experiment_plan, run_experiment_plan,
};
use experiment_shared::suite::Suite;
use graph_core::{
    data_model::metrics::{AlgorithmExecutionMetrics, AlgorithmMetrics},
    utils::experiments::algorithm_observer::MetricsAlgorithmObserver,
};

const RESULTS_DIRECTORY: &str = "results";
/// Unmeasured invocations before the whole problem-variant series.
const WARMUP_COUNT: usize = 3;

struct Timing;

impl Measurement for Timing {
    /// Timing context for CSV export.
    fn kind(&self) -> MeasurementKind {
        MeasurementKind::Timing
    }

    /// Run the fixed warm-up sequence before the complete series of timed repetitions.
    fn warm_up(
        &self,
        run: &mut dyn FnMut(Option<&mut MetricsAlgorithmObserver>) -> Result<(), String>,
    ) -> Result<(), String> {
        for warmup in 1..=WARMUP_COUNT {
            log::info!("Running series warm-up {warmup}/{WARMUP_COUNT} (not measured).");
            run(None)?;
        }
        Ok(())
    }

    /// Measure one repetition after the series warm-up, without logical counters.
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
    let suite: Suite = Suite::from_args(std::env::args().skip(1))?;
    let directory = run_experiment_plan(
        suite,
        &experiment_plan(suite),
        TIMING_REPETITION_COUNT,
        Path::new(RESULTS_DIRECTORY),
        &Timing,
    )?;
    log::info!("Results saved in {}.", directory.display());
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::{Measurement, TIMING_REPETITION_COUNT, Timing, WARMUP_COUNT};

    /// The fixed warm-up sequence precedes the whole series and leaves other metrics unset.
    #[test]
    fn timing_provides_only_elapsed_duration() {
        let mut calls = 0;
        let mut run = |observer: Option<&mut super::MetricsAlgorithmObserver>| {
            assert!(observer.is_none());
            calls += 1;
            Ok(())
        };
        Timing.warm_up(&mut run).unwrap();
        for _ in 0..TIMING_REPETITION_COUNT {
            let metrics = Timing.measure(&mut run).unwrap();
            assert!(metrics.execution.wall_clock_time.is_some());
            assert!(metrics.execution.auxiliary_memory_bytes.is_none());
            assert!(metrics.logic.is_none());
        }
        assert_eq!(calls, WARMUP_COUNT + TIMING_REPETITION_COUNT as usize);
    }

    /// Preserve errors from both the warm-up and the timed invocation.
    #[test]
    fn timing_preserves_invocation_errors() {
        for failing_call in 1..=WARMUP_COUNT + 1 {
            let mut calls = 0;
            let mut run = |_: Option<&mut super::MetricsAlgorithmObserver>| {
                calls += 1;
                if calls == failing_call {
                    Err("Expected test failure".to_owned())
                } else {
                    Ok(())
                }
            };
            assert_eq!(
                Timing
                    .warm_up(&mut run)
                    .and_then(|()| Timing.measure(&mut run))
                    .unwrap_err(),
                "Expected test failure"
            );
            assert_eq!(calls, failing_call);
        }
    }
}
