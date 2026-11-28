//! CSV files written by the experiment runners.

use std::{
    error::Error,
    fs::{self, File, OpenOptions},
    path::{Path, PathBuf},
};

use chrono::Local;
use graph_core::{
    data_model::metrics::AlgorithmLogicMetrics, utils::experiments::graph_problems::GraphProblem,
};
use polars::prelude::*;

use crate::runner::SampleSettings;

/// One measured repetition.
pub struct MeasurementRecord {
    pub problem_id: u64,
    pub algorithm_id: String,
    pub repetition: u32,
    pub metric: &'static str,
    pub value: Option<u64>,
    pub unit: &'static str,
    pub logic: Option<AlgorithmLogicMetrics>,
    pub success: bool,
    pub comments: String,
}

/// CSV files for a single run.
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

    /// Return the location of this run's files.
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

    /// Append one repetition immediately after it has been measured.
    pub fn write_measurement(&self, record: &MeasurementRecord) -> Result<(), Box<dyn Error>> {
        let mut frame = df!(
            "problem_id" => [record.problem_id],
            "algorithm_id" => [record.algorithm_id.as_str()],
            "repetition" => [record.repetition],
            "metric" => [record.metric],
            "value" => [record.value],
            "unit" => [record.unit],
            "comparison_count" => [record.logic.map(|metrics| metrics.comparison_count)],
            "update_count" => [record.logic.map(|metrics| metrics.update_count)],
            "datastructure_op_count" => [record.logic.map(|metrics| metrics.datastructure_op_count)],
            "iteration_count" => [record.logic.and_then(|metrics| metrics.iteration_count)],
            "expanded_vertices_count" => [record.logic.and_then(|metrics| metrics.expanded_vertices_count)],
            "success" => [record.success],
            "comments" => [record.comments.as_str()]
        )?;
        self.write("measurements.csv", &mut frame, true)
    }

    /// Write a frame, adding a header only when creating a CSV.
    fn write(&self, name: &str, frame: &mut DataFrame, append: bool) -> Result<(), Box<dyn Error>> {
        let path = self.directory.join(name);
        // Each repetition is appended separately; only the first one needs a header.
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
