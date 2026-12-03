use std::{
    error::Error,
    fs::{self, File, OpenOptions},
    path::{Path, PathBuf},
};

use chrono::Local;
use graph_core::{
    data_model::metrics::AlgorithmMetrics, utils::experiments::graph_problems::GraphProblem,
};
use polars::prelude::*;

use crate::runner::SampleSettings;

const TIMING_METRIC_NAME: &str = "performance";
const MEMORY_METRIC_NAME: &str = "memory";
const TIMING_UNIT: &str = "ns";
const MEMORY_UNIT: &str = "bytes";

/// Measurement context, retained even when an invocation fails.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum MeasurementKind {
    Timing,
    Memory,
}

impl MeasurementKind {
    /// CSV metric name, also used in result directory names.
    pub fn name(self) -> &'static str {
        match self {
            Self::Timing => TIMING_METRIC_NAME,
            Self::Memory => MEMORY_METRIC_NAME,
        }
    }
}

pub struct MeasurementRecord {
    pub problem_id: u64,
    pub algorithm_id: String,
    pub repetition: u32,
    pub kind: MeasurementKind,
    pub metrics: AlgorithmMetrics,
    pub success: bool,
    pub comments: String,
}

pub struct RunOutput {
    directory: PathBuf,
}

impl RunOutput {
    /// Create a run directory. An existing directory is never overwritten.
    pub fn new(root: &Path, run_type: &str) -> Result<Self, Box<dyn Error>> {
        fs::create_dir_all(root)?;
        let directory = root.join(format!(
            "{}_{}",
            run_type,
            Local::now().format("%Y%m%d_%H%M%S")
        ));
        fs::create_dir(&directory)?;
        Ok(Self { directory })
    }

    /// Directory containing this run's CSV files.
    pub fn directory(&self) -> &Path {
        &self.directory
    }

    /// Save the settings used to generate this sample.
    pub fn write_metadata(
        &self,
        settings: SampleSettings,
        repetitions: u32,
        run_type: &str,
    ) -> Result<(), Box<dyn Error>> {
        let mut frame = df!(
            "run_type" => [run_type],
            "sample_size" => [settings.sample_size],
            "vertex_count" => [u32::from(settings.vertex_count)],
            "density" => [settings.density],
            "max_weight_factor" => [settings.max_weight_factor],
            "graph_seed" => [settings.graph_seed],
            "problem_seed" => [settings.problem_seed],
            "repetition_count" => [repetitions],
            "success" => [true],
            "comments" => [""]
        )?;
        self.write("metadata.csv", &mut frame, false)
    }

    /// Save the problem data used by the algorithms.
    pub fn write_problems(&self, problems: &[GraphProblem]) -> Result<(), Box<dyn Error>> {
        let count = problems.len();
        let mut frame = df!(
            "problem_id" => (0..count as u64).collect::<Vec<_>>(),
            "source_vertex" => problems.iter().map(|problem| problem.source.0 as u64).collect::<Vec<_>>(),
            "destination_vertex" => problems.iter().map(|problem| problem.destination.0 as u64).collect::<Vec<_>>(),
            "destination_accessible" => problems.iter().map(|problem| problem.destination_accessible).collect::<Vec<_>>(),
            "success" => vec![true; count],
            "comments" => vec![""; count]
        )?;
        self.write("problems.csv", &mut frame, false)
    }

    /// Record a planned configuration that cannot yet be run.
    pub fn write_skipped(&self, algorithm_id: &str, reason: &str) -> Result<(), Box<dyn Error>> {
        let mut frame = df!(
            "algorithm_id" => [algorithm_id], "success" => [false], "comments" => [reason]
        )?;
        self.write("skipped.csv", &mut frame, true)
    }

    /// Append a measurement, converting durations to nanoseconds for CSV.
    pub fn write_measurement(&self, record: &MeasurementRecord) -> Result<(), Box<dyn Error>> {
        let execution = record.metrics.execution;
        // Keep missing times empty and reject nanosecond counts that exceed u64.
        let (value, unit) = match record.kind {
            MeasurementKind::Timing => (
                execution
                    .wall_clock_time
                    .map(|duration| u64::try_from(duration.as_nanos()))
                    .transpose()?,
                TIMING_UNIT,
            ),
            MeasurementKind::Memory => (execution.auxiliary_memory_bytes, MEMORY_UNIT),
        };
        let logic = record.metrics.logic;
        let mut frame = df!(
            "problem_id" => [record.problem_id],
            "algorithm_id" => [record.algorithm_id.as_str()],
            "repetition" => [record.repetition],
            "metric" => [record.kind.name()],
            "value" => [value],
            "unit" => [unit],
            "comparison_count" => [logic.map(|metrics| metrics.comparison_count)],
            "update_count" => [logic.map(|metrics| metrics.update_count)],
            "datastructure_op_count" => [logic.map(|metrics| metrics.datastructure_op_count)],
            "iteration_count" => [logic.and_then(|metrics| metrics.iteration_count)],
            "expanded_vertices_count" => [logic.and_then(|metrics| metrics.expanded_vertices_count)],
            "success" => [record.success],
            "comments" => [record.comments.as_str()]
        )?;
        self.write("measurements.csv", &mut frame, true)
    }

    /// Write a frame, adding a header only when creating a CSV.
    fn write(&self, name: &str, frame: &mut DataFrame, append: bool) -> Result<(), Box<dyn Error>> {
        let path = self.directory.join(name);
        let include_header = !append || !path.exists();
        let file = if append {
            OpenOptions::new().create(true).append(true).open(path)?
        } else {
            File::create(path)?
        };
        CsvWriter::new(file)
            .include_header(include_header)
            .finish(frame)?;
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use std::{
        error::Error,
        fs,
        path::PathBuf,
        time::{Duration, SystemTime, UNIX_EPOCH},
    };

    use graph_core::data_model::metrics::{
        AlgorithmExecutionMetrics, AlgorithmLogicMetrics, AlgorithmMetrics,
    };

    use super::{MeasurementKind, MeasurementRecord, RunOutput};

    const CSV_HEADER: &str = "problem_id,algorithm_id,repetition,metric,value,unit,\
comparison_count,update_count,datastructure_op_count,iteration_count,\
expanded_vertices_count,success,comments\n";

    /// A successful test record with no logical counters.
    fn record(kind: MeasurementKind, execution: AlgorithmExecutionMetrics) -> MeasurementRecord {
        MeasurementRecord {
            problem_id: 0,
            algorithm_id: "DIJK-MAT-LIN".to_owned(),
            repetition: 1,
            kind,
            metrics: AlgorithmMetrics {
                logic: None,
                execution,
            },
            success: true,
            comments: String::new(),
        }
    }

    /// Write test records to CSV and clean up the temporary files.
    fn export_records(records: &[MeasurementRecord]) -> Result<String, Box<dyn Error>> {
        let timestamp = SystemTime::now().duration_since(UNIX_EPOCH)?.as_nanos();
        let root = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../target")
            .join(format!("output-test-{}-{timestamp}", std::process::id()));
        let output = RunOutput::new(&root, "test")?;
        // Save the result so cleanup also runs after a write error.
        let result = (|| {
            for record in records {
                output.write_measurement(record)?;
            }
            Ok(fs::read_to_string(
                output.directory().join("measurements.csv"),
            )?)
        })();
        fs::remove_dir_all(root)?;
        result
    }

    /// Export a duration in nanoseconds together with the collected counters.
    #[test]
    fn timing_export_preserves_schema_units_and_logic() {
        let mut record = record(
            MeasurementKind::Timing,
            AlgorithmExecutionMetrics {
                wall_clock_time: Some(Duration::from_nanos(1234)),
                auxiliary_memory_bytes: None,
            },
        );
        record.metrics.logic = Some(AlgorithmLogicMetrics {
            comparison_count: 3,
            update_count: 2,
            datastructure_op_count: 7,
            iteration_count: Some(4),
            expanded_vertices_count: None,
        });

        assert_eq!(
            export_records(&[record]).unwrap(),
            format!("{CSV_HEADER}0,DIJK-MAT-LIN,1,performance,1234,ns,3,2,7,4,,true,\"\"\n")
        );
    }

    /// Uncollected counters stay empty in a memory row.
    #[test]
    fn memory_export_preserves_bytes_and_missing_logic() {
        let record = record(
            MeasurementKind::Memory,
            AlgorithmExecutionMetrics {
                wall_clock_time: None,
                auxiliary_memory_bytes: Some(4096),
            },
        );

        assert_eq!(
            export_records(&[record]).unwrap(),
            format!("{CSV_HEADER}0,DIJK-MAT-LIN,1,memory,4096,bytes,,,,,,true,\"\"\n")
        );
    }

    /// Failed rows keep their units; appending does not repeat the header.
    #[test]
    fn failed_exports_keep_units_and_append_without_duplicate_headers() {
        let mut timing = record(
            MeasurementKind::Timing,
            AlgorithmExecutionMetrics::default(),
        );
        timing.success = false;
        timing.comments = "Expected test failure".to_owned();
        let mut memory = record(
            MeasurementKind::Memory,
            AlgorithmExecutionMetrics::default(),
        );
        memory.success = false;
        memory.comments = timing.comments.clone();

        assert_eq!(
            export_records(&[timing, memory]).unwrap(),
            format!(
                "{CSV_HEADER}\
0,DIJK-MAT-LIN,1,performance,,ns,,,,,,false,Expected test failure\n\
0,DIJK-MAT-LIN,1,memory,,bytes,,,,,,false,Expected test failure\n"
            )
        );
    }

    /// A measured zero is written as zero, not an empty cell.
    #[test]
    fn zero_exports_are_not_missing_measurements() {
        let timing = record(
            MeasurementKind::Timing,
            AlgorithmExecutionMetrics {
                wall_clock_time: Some(Duration::ZERO),
                auxiliary_memory_bytes: None,
            },
        );
        let memory = record(
            MeasurementKind::Memory,
            AlgorithmExecutionMetrics {
                wall_clock_time: None,
                auxiliary_memory_bytes: Some(0),
            },
        );

        assert_eq!(
            export_records(&[timing, memory]).unwrap(),
            format!(
                "{CSV_HEADER}\
0,DIJK-MAT-LIN,1,performance,0,ns,,,,,,true,\"\"\n\
0,DIJK-MAT-LIN,1,memory,0,bytes,,,,,,true,\"\"\n"
            )
        );
    }

    /// A duration too large for the CSV value must cause an error.
    #[test]
    fn timing_export_rejects_nanosecond_overflow() {
        let record = record(
            MeasurementKind::Timing,
            AlgorithmExecutionMetrics {
                wall_clock_time: Some(Duration::from_secs(u64::MAX)),
                auxiliary_memory_bytes: None,
            },
        );

        assert!(export_records(&[record]).is_err());
    }
}
