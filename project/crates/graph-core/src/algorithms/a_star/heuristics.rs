use crate::data_model::graphs::GraphVertex;

/// Estimates the remaining path cost between two vertices.
pub trait Heuristic {
    /// Returns an estimate, or None when required coordinates are missing.
    fn estimate(&self, from: &GraphVertex, target: &GraphVertex) -> Option<f64>;
}

/// Euclidean distance multiplied by a fixed scale factor.
pub struct EuclideanHeuristic {
    scale_factor: f64,
}

impl EuclideanHeuristic {
    pub fn new(scale_factor: f64) -> Self {
        assert!(
            scale_factor.is_finite() && (0.0..=1.0).contains(&scale_factor),
            "Heuristic scale factor must be finite and between zero and one."
        );
        EuclideanHeuristic { scale_factor }
    }
}

impl Heuristic for EuclideanHeuristic {
    /// Computes the scaled Euclidean distance when both coordinates exist.
    fn estimate(&self, from: &GraphVertex, target: &GraphVertex) -> Option<f64> {
        let from_coords = from.coords.as_ref()?;
        let target_coords = target.coords.as_ref()?;

        Some(self.scale_factor * from_coords.euclidean_distance(target_coords))
    }
}
