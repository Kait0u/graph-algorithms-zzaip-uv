use std::{
    error::Error,
    fs::{self, File, OpenOptions},
    path::{Path, PathBuf},
    sync::Mutex,
};

use chrono::Local;
use graph_core::{
    data_model::metrics::AlgorithmMetrics, utils::experiments::graph_problems::GraphProblem,
};
use polars::prelude::*;

use crate::runner::SampleSettings;

const TIMING_METRIC_NAME: &str = "performance";
const MEMORY_METRIC_NAME: &str = "memory";
const LOGIC_METRIC_NAME: &str = "logic";
const TIMING_UNIT: &str = "ns";
const MEMORY_UNIT: &str = "bytes";

/// Measurement context, retained even when an invocation fails.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum MeasurementKind {
    Timing,
    Memory,
    Logic,
}

impl MeasurementKind {
    /// CSV metric name, also used in result directory names.
    pub fn name(self) -> &'static str {
        match self {
            Self::Timing => TIMING_METRIC_NAME,
            Self::Memory => MEMORY_METRIC_NAME,
            Self::Logic => LOGIC_METRIC_NAME,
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
    measurements: Mutex<Option<File>>,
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
        Ok(Self {
            directory,
            measurements: Mutex::new(None),
        })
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
            // Logical metrics use the existing counter columns, not a scalar value.
            MeasurementKind::Logic => (None, ""),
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
        // Keep the file open across records, but write each row immediately as before.
        // Rebuilding the DataFrame retains Polars' existing CSV formatting.
        let mut measurements = self
            .measurements
            .lock()
            .map_err(|_| "The measurement writer lock is poisoned.")?;
        let write_header = if measurements.is_none() {
            let path = self.directory.join("measurements.csv");
            let write_header = !path.exists();
            let file = OpenOptions::new().create(true).append(true).open(path)?;
            *measurements = Some(file);
            write_header
        } else {
            false
        };
        let writer = measurements
            .as_mut()
            .expect("The measurement file was just opened.");
        CsvWriter::new(writer)
            .include_header(write_header)
            .finish(&mut frame)?;
        Ok(())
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
