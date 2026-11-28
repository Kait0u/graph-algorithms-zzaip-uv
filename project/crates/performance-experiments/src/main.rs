use std::{error::Error, path::Path, time::Instant};

use experiment_shared::runner::{Measurement, SampleSettings, run_experiment};

const SAMPLE_SIZE: u64 = 200;
const VERTEX_COUNT: u16 = 200;
const DENSITY: f64 = 0.5;
const MAX_WEIGHT_FACTOR: f64 = 1.1;
const GRAPH_SEED: u64 = 42;
const PROBLEM_SEED: u64 = 42;
const REPETITION_COUNT: u32 = 3;
const RESULTS_DIRECTORY: &str = "results";

/// Measure time without the operation-count observer.
struct Timing;

impl Measurement for Timing {
    /// Name the run and its measurement.
    fn name(&self) -> &'static str {
        "performance"
    }

    /// Report time in nanoseconds.
    fn unit(&self) -> &'static str {
        "ns"
    }

    /// Collect operation counts in a separate invocation.
    fn collect_logic_metrics(&self) -> bool {
        true
    }

    /// Time one invocation.
    fn measure(&self, run: &mut dyn FnMut() -> Result<(), String>) -> Result<u64, String> {
        let start = Instant::now();
        run()?;
        u64::try_from(start.elapsed().as_nanos())
            .map_err(|_| "The elapsed time does not fit in nanoseconds.".to_owned())
    }
}

/// Run the timing experiment.
fn main() -> Result<(), Box<dyn Error>> {
    logging_config::configure_logging();
    let settings = SampleSettings {
        sample_size: SAMPLE_SIZE,
        vertex_count: VERTEX_COUNT,
        density: DENSITY,
        max_weight_factor: MAX_WEIGHT_FACTOR,
        graph_seed: GRAPH_SEED,
        problem_seed: PROBLEM_SEED,
    };
    let directory = run_experiment(
        settings,
        REPETITION_COUNT,
        Path::new(RESULTS_DIRECTORY),
        &Timing,
    )?;
    log::info!("Results saved in {}.", directory.display());
    Ok(())
}
