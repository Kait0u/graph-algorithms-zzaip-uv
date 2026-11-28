use std::{error::Error, path::Path};

use experiment_shared::runner::{Measurement, SampleSettings, run_experiment};

const SAMPLE_SIZE: u64 = 200;
const VERTEX_COUNT: u16 = 200;
const DENSITY: f64 = 0.5;
const MAX_WEIGHT_FACTOR: f64 = 1.1;
const GRAPH_SEED: u64 = 42;
const PROBLEM_SEED: u64 = 42;
const REPETITION_COUNT: u32 = 3;
const RESULTS_DIRECTORY: &str = "results";

/// Measure tracked allocations on the current thread.
struct Memory;

impl Measurement for Memory {
    /// Name the run and its measurement.
    fn name(&self) -> &'static str {
        "memory"
    }

    /// Report tracked allocations in bytes.
    fn unit(&self) -> &'static str {
        "bytes"
    }

    /// The timing runner collects operation counts separately.
    fn collect_logic_metrics(&self) -> bool {
        false
    }

    /// Measure one invocation.
    fn measure(&self, run: &mut dyn FnMut() -> Result<(), String>) -> Result<u64, String> {
        let mut result = Ok(());
        // Only the algorithm runs inside this closure, not graph preparation or CSV output.
        let allocations = allocation_counter::measure(|| {
            result = run();
        });
        result.map(|()| allocations.bytes_max)
    }
}

/// Run the memory experiment.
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

    /// Repeated measurements should not accumulate allocations.
    #[test]
    fn memory_measurements_are_independent() {
        let mut run = || {
            black_box(vec![0_u8; 1024]);
            Ok(())
        };
        let first = Memory.measure(&mut run).unwrap();
        let second = Memory.measure(&mut run).unwrap();
        assert!(first > 0);
        assert_eq!(first, second);
    }

    /// Separate Dijkstra measurements should not accumulate allocations.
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
