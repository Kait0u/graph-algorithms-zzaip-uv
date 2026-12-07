use log::info;
use rand::{
    RngExt, SeedableRng,
    rngs::StdRng,
    seq::{SliceRandom, index},
};

use crate::data_model::{
    graphs::{GraphArc, GraphDefinition, GraphVertex, VertexId},
    math::IntCoords2D,
};

/// Invalid parameters supplied to the random graph generator.
#[derive(Debug)]
pub enum GraphGeneratorError {
    /// The generator requires at least two vertices.
    InvalidVertexCount,
    /// Density must be finite and between zero and one.
    InvalidDensity,
    /// The maximum weight multiplier must be finite and at least one.
    InvalidWeightFactor,
}

pub struct RandomGraphGenerator {
    rng: StdRng,
}

impl RandomGraphGenerator {
    const MIN_WEIGHT_SCALE: f64 = 1.0;

    pub fn new(seed: u64) -> Self {
        RandomGraphGenerator {
            rng: StdRng::seed_from_u64(seed),
        }
    }

    /// Validates parameters and generates one graph without changing invalid inputs.
    pub fn random_graph(
        &mut self,
        vertex_count: u16,
        density: f64,
        max_weight_factor: Option<f64>,
    ) -> Result<GraphDefinition, GraphGeneratorError> {
        let weight_scale = Self::validate_parameters(vertex_count, density, max_weight_factor)?;
        Ok(self.random_graph_internal(vertex_count, density, weight_scale))
    }

    /// Validates parameters once and generates the requested sample.
    pub fn random_graph_sample(
        &mut self,
        sample_size: u64,
        vertex_count: u16,
        density: f64,
        max_weight_factor: Option<f64>,
    ) -> Result<Vec<GraphDefinition>, GraphGeneratorError> {
        let weight_scale = Self::validate_parameters(vertex_count, density, max_weight_factor)?;
        let mut results = Vec::new();

        info!("Generating {sample_size} graphs...");
        for idx in 0..sample_size {
            results.push(self.random_graph_internal(vertex_count, density, weight_scale));
            info!("Generated graph {} of {}.", idx + 1, sample_size);
        }

        Ok(results)
    }

    /// Rejects invalid parameters before arithmetic, allocation or random sampling.
    fn validate_parameters(
        vertex_count: u16,
        density: f64,
        max_weight_factor: Option<f64>,
    ) -> Result<f64, GraphGeneratorError> {
        if vertex_count < 2 {
            return Err(GraphGeneratorError::InvalidVertexCount);
        }
        if !density.is_finite() || !(0.0..=1.0).contains(&density) {
            return Err(GraphGeneratorError::InvalidDensity);
        }
        let weight_scale = max_weight_factor.unwrap_or(Self::MIN_WEIGHT_SCALE);
        if !weight_scale.is_finite() || weight_scale < Self::MIN_WEIGHT_SCALE {
            return Err(GraphGeneratorError::InvalidWeightFactor);
        }
        Ok(weight_scale)
    }

    /// Generates vertices and samples the smaller of present and absent arc sets.
    fn random_graph_internal(
        &mut self,
        vertex_count: u16,
        density: f64,
        max_weight_factor: f64,
    ) -> GraphDefinition {
        let grid_side = (3f64 * (vertex_count as f64).sqrt()).ceil() as u16;
        let possible_arc_count = usize::from(vertex_count) * usize::from(vertex_count - 1);
        let arc_count = (density * possible_arc_count as f64).ceil() as usize;

        let mut coords: Vec<IntCoords2D> = coord_grid(grid_side as i32);
        coords.shuffle(&mut self.rng);

        let mut vertices: Vec<GraphVertex> = Vec::new();

        for idx in 0..vertex_count as usize {
            vertices.push(GraphVertex::new(coords[idx]));
        }

        let mut arcs: Vec<GraphArc> = Vec::with_capacity(arc_count);
        if arc_count == possible_arc_count {
            // A complete graph needs no random selection of arc codes.
            arcs.extend(
                (0..possible_arc_count)
                    .map(|code| self.arc_from_code(code, &vertices, max_weight_factor)),
            );
        } else if arc_count <= possible_arc_count / 2 {
            let present_codes = index::sample(&mut self.rng, possible_arc_count, arc_count);
            arcs.extend(
                present_codes
                    .into_iter()
                    .map(|code| self.arc_from_code(code, &vertices, max_weight_factor)),
            );
        } else {
            let sampled_absent_codes = index::sample(
                &mut self.rng,
                possible_arc_count,
                possible_arc_count - arc_count,
            );
            let mut absent_codes = vec![false; possible_arc_count];
            for code in sampled_absent_codes {
                absent_codes[code] = true;
            }
            arcs.extend(
                (0..possible_arc_count)
                    .filter(|&code| !absent_codes[code])
                    .map(|code| self.arc_from_code(code, &vertices, max_weight_factor)),
            );
        }

        GraphDefinition::new(vertices, arcs)
    }

    /// Decodes an arc code and assigns its weight using the geometric weight rule.
    fn arc_from_code(
        &mut self,
        code: usize,
        vertices: &[GraphVertex],
        max_weight_factor: f64,
    ) -> GraphArc {
        let (source, destination) = decode_arc_code(code, vertices.len());
        let source_coords = vertices[source].coords.unwrap();
        let destination_coords = vertices[destination].coords.unwrap();
        let distance = source_coords.euclidean_distance(&destination_coords);
        let factor = self
            .rng
            .random_range(Self::MIN_WEIGHT_SCALE..=max_weight_factor);
        let weight = (factor * distance).ceil() as i64;
        GraphArc::new(VertexId(source), VertexId(destination), weight)
    }
}

/// Builds the coordinate grid from which distinct vertex positions are sampled.
fn coord_grid(grid_side: i32) -> Vec<IntCoords2D> {
    let mut result: Vec<IntCoords2D> = Vec::new();

    for x in 0..grid_side {
        for y in 0..grid_side {
            result.push(IntCoords2D::new(x, y));
        }
    }

    result
}

/// Decodes a valid non-looping arc code for a graph with at least two vertices.
fn decode_arc_code(code: usize, vertex_count: usize) -> (usize, usize) {
    let targets_per_source = vertex_count - 1;
    let source = code / targets_per_source;
    let mut destination = code % targets_per_source;
    if destination >= source {
        destination += 1;
    }
    (source, destination)
}

#[cfg(test)]
mod tests {
    use std::collections::HashSet;

    use super::{RandomGraphGenerator, decode_arc_code};

    /// Checks the agreed three-vertex encoding and its inverse for every valid code.
    #[test]
    fn arc_codes_cover_every_nonlooping_pair_once() {
        const VERTEX_COUNT: usize = 3;
        let expected_pairs = [(0, 1), (0, 2), (1, 0), (1, 2), (2, 0), (2, 1)];
        for (code, expected_pair) in expected_pairs.into_iter().enumerate() {
            let (source, destination) = decode_arc_code(code, VERTEX_COUNT);
            assert_eq!((source, destination), expected_pair);
            let destination_offset = if destination < source {
                destination
            } else {
                destination - 1
            };
            assert_eq!(source * (VERTEX_COUNT - 1) + destination_offset, code);
        }
    }

    /// Checks both sampling strategies, the threshold, empty/full graphs and seeded repeatability.
    #[test]
    fn sampling_preserves_graph_rules_and_repeatability() {
        const VERTEX_COUNT: u16 = 3;
        const POSSIBLE_ARC_COUNT: usize = 6;
        const MAX_WEIGHT_FACTOR: f64 = 1.1;
        const RANDOM_SEED: u64 = 42;
        const DENSITIES: [f64; 5] = [0.0, 0.01, 0.5, 0.75, 1.0];
        let mut first_generator = RandomGraphGenerator::new(RANDOM_SEED);
        let mut second_generator = RandomGraphGenerator::new(RANDOM_SEED);

        for density in DENSITIES {
            let graph = first_generator
                .random_graph(VERTEX_COUNT, density, Some(MAX_WEIGHT_FACTOR))
                .unwrap();
            let repeated_graph = second_generator
                .random_graph(VERTEX_COUNT, density, Some(MAX_WEIGHT_FACTOR))
                .unwrap();
            assert_eq!(graph, repeated_graph, "density={density}");
            assert_eq!(graph.vertices.len(), usize::from(VERTEX_COUNT));
            assert_eq!(
                graph.arcs.len(),
                (density * POSSIBLE_ARC_COUNT as f64).ceil() as usize,
                "density={density}"
            );

            for (vertex_index, vertex) in graph.vertices.iter().enumerate() {
                assert!(vertex.coords.is_some());
                assert!(
                    graph.vertices[..vertex_index]
                        .iter()
                        .all(|previous| previous.coords != vertex.coords)
                );
            }
            let mut pairs: HashSet<(usize, usize)> = HashSet::new();
            for arc in &graph.arcs {
                assert!(arc.source.0 < usize::from(VERTEX_COUNT));
                assert!(arc.destination.0 < usize::from(VERTEX_COUNT));
                assert_ne!(arc.source, arc.destination);
                assert!(pairs.insert((arc.source.0, arc.destination.0)));
                let source_coords = graph.vertices[arc.source.0].coords.unwrap();
                let destination_coords = graph.vertices[arc.destination.0].coords.unwrap();
                let distance = source_coords.euclidean_distance(&destination_coords);
                assert!(arc.weight >= distance.ceil() as i64);
                assert!(arc.weight <= (MAX_WEIGHT_FACTOR * distance).ceil() as i64);
            }
        }
    }
}
