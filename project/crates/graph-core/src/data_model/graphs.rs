use std::usize;

use crate::data_model::math::IntCoords2D;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct GraphDefinition {
    pub vertices: Vec<GraphVertex>,
    pub arcs: Vec<GraphArc>,
}

impl GraphDefinition {
    pub fn new(vertices: Vec<GraphVertex>, arcs: Vec<GraphArc>) -> Self {
        GraphDefinition { vertices, arcs }
    }
}

#[derive(Default)]
pub struct GraphDefinitionBuilder {
    vertices: Vec<GraphVertex>,
    arcs: Vec<GraphArc>,
}

impl GraphDefinitionBuilder {
    pub fn new() -> Self {
        Self::default()
    }

    pub fn add_vertex(&mut self, coords: Option<IntCoords2D>) -> VertexId {
        let id = VertexId(self.vertices.len());
        self.vertices.push(GraphVertex { coords });
        id
    }

    pub fn add_arc(&mut self, from: VertexId, to: VertexId, cost: i64) {
        let arc = GraphArc::new(from, to, cost);
        self.arcs.push(arc);
    }

    pub fn build(self) -> GraphDefinition {
        GraphDefinition::new(self.vertices, self.arcs)
    }
}

// -------------------------------------------------------------------------------------------------

pub struct Graph<R: GraphRepresentation> {
    vertices: Vec<GraphVertex>,
    representation: R,
}

impl<R: GraphRepresentation> Graph<R> {
    pub fn vertices(&self) -> &[GraphVertex] {
        &self.vertices
    }

    pub fn vertex_count(&self) -> usize {
        self.vertices.len()
    }

    pub fn representation(&self) -> &R {
        &self.representation
    }

    pub fn outgoing_arcs(&self, from: VertexId) -> impl Iterator<Item = GraphArc> + '_ {
        self.representation.outgoing_arcs(from)
    }

    pub fn arcs(&self) -> impl Iterator<Item = GraphArc> + '_ {
        self.representation.arcs()
    }

    pub fn arc_exists(&self, from: VertexId, to: VertexId) -> bool {
        self.representation.arc_exists(from, to)
    }

    pub fn get_arc(&self, from: VertexId, to: VertexId) -> Option<GraphArc> {
        self.representation.get_arc(from, to)
    }
}

pub type AdjacencyListGraph = Graph<AdjacencyList>;
impl AdjacencyListGraph {
    pub fn new(vertices: Vec<GraphVertex>, adjacency_list: AdjacencyList) -> AdjacencyListGraph {
        AdjacencyListGraph {
            vertices,
            representation: adjacency_list,
        }
    }

    pub fn from_definition(definition: &GraphDefinition) -> AdjacencyListGraph {
        let vertices = definition.vertices.clone();
        let mut adjacency_list = AdjacencyList::default();

        let vertex_count = vertices.len();
        for _ in 0..vertex_count {
            adjacency_list.outgoing.push(Vec::new());
        }

        for arc in &definition.arcs {
            adjacency_list.outgoing[arc.source.0].push(*arc);
        }

        AdjacencyListGraph::new(vertices, adjacency_list)
    }
}

pub type AdjacencyMatrixGraph = Graph<AdjacencyMatrix>;
impl AdjacencyMatrixGraph {
    pub fn new(
        vertices: Vec<GraphVertex>,
        adjacency_matrix: AdjacencyMatrix,
    ) -> AdjacencyMatrixGraph {
        AdjacencyMatrixGraph {
            vertices,
            representation: adjacency_matrix,
        }
    }

    pub fn from_definition(definition: &GraphDefinition) -> AdjacencyMatrixGraph {
        let vertices = definition.vertices.clone();
        let vertex_count = vertices.len();

        let mut adjacency_matrix = AdjacencyMatrix::new(vertex_count);

        for GraphArc {
            source,
            destination,
            weight,
        } in &definition.arcs
        {
            adjacency_matrix.set(source.0, destination.0, Some(*weight));
        }

        AdjacencyMatrixGraph::new(vertices, adjacency_matrix)
    }
}

pub type ArcListGraph = Graph<ArcList>;
impl ArcListGraph {
    pub fn new(vertices: Vec<GraphVertex>, arc_list: ArcList) -> ArcListGraph {
        ArcListGraph {
            vertices,
            representation: arc_list,
        }
    }

    pub fn from_definition(definition: &GraphDefinition) -> ArcListGraph {
        let vertices = definition.vertices.clone();
        let arc_list = ArcList::new(definition.arcs.clone());

        ArcListGraph::new(vertices, arc_list)
    }

    pub fn from_definition_with_arcs(
        definition: &GraphDefinition,
        arcs_reordered: Vec<GraphArc>,
    ) -> ArcListGraph {
        debug_assert_eq!(arcs_reordered.len(), definition.arcs.len());

        let vertices = definition.vertices.clone();
        let arc_list = ArcList::new(arcs_reordered);

        ArcListGraph::new(vertices, arc_list)
    }
}

pub trait GraphRepresentation {
    fn arcs(&self) -> impl Iterator<Item = GraphArc> + '_;
    fn outgoing_arcs(&self, from: VertexId) -> impl Iterator<Item = GraphArc> + '_;
    fn arc_exists(&self, from: VertexId, to: VertexId) -> bool;
    fn get_arc(&self, from: VertexId, to: VertexId) -> Option<GraphArc>;
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub struct VertexId(pub usize);

#[derive(Default)]
pub struct AdjacencyList {
    outgoing: Vec<Vec<GraphArc>>,
}

impl GraphRepresentation for AdjacencyList {
    fn arcs(&self) -> impl Iterator<Item = GraphArc> + '_ {
        let vertex_count = self.outgoing.len();
        (0..vertex_count).flat_map(move |id: usize| self.outgoing_arcs(VertexId(id)))
    }

    fn outgoing_arcs(&self, from: VertexId) -> impl Iterator<Item = GraphArc> + '_ {
        self.outgoing[from.0].iter().copied()
    }

    fn arc_exists(&self, from: VertexId, to: VertexId) -> bool {
        self.outgoing[from.0]
            .iter()
            .any(|arc| arc.destination == to)
    }

    fn get_arc(&self, from: VertexId, to: VertexId) -> Option<GraphArc> {
        self.outgoing[from.0]
            .iter()
            .find(|arc| arc.destination == to)
            .map(|&arc| arc)
    }
}

pub struct AdjacencyMatrix {
    vertex_count: usize,

    // Matrix of weights, or None if no connection
    // Linear row-major representation: M[r, c] = r * vertex_count + c
    // Row is FROM, Column is TO
    matrix: Vec<Option<i64>>,
}

impl GraphRepresentation for AdjacencyMatrix {
    fn arcs(&self) -> impl Iterator<Item = GraphArc> + '_ {
        (0..self.vertex_count).flat_map(move |id: usize| self.outgoing_arcs(VertexId(id)))
    }

    fn outgoing_arcs(&self, from: VertexId) -> impl Iterator<Item = GraphArc> + '_ {
        let n = self.vertex_count;
        assert!(from.0 < n);

        let start = from.0 * n;
        let row = &self.matrix[start..start + n];

        row.iter()
            .enumerate()
            .filter_map(move |(to, &weight)| weight.map(|w| GraphArc::new(from, VertexId(to), w)))
    }

    fn arc_exists(&self, from: VertexId, to: VertexId) -> bool {
        self.get(from.0, to.0).is_some()
    }

    fn get_arc(&self, from: VertexId, to: VertexId) -> Option<GraphArc> {
        self.get(from.0, to.0)
            .map(|weight| GraphArc::new(from, to, weight))
    }
}

impl AdjacencyMatrix {
    pub fn new(vertex_count: usize) -> AdjacencyMatrix {
        let cell_count = vertex_count
            .checked_mul(vertex_count)
            .expect("Adjacency matrix dimensions overflow usize");

        AdjacencyMatrix {
            vertex_count,
            matrix: vec![None; cell_count],
        }
    }

    /// Validates both coordinates before calculating the row-major storage index.
    fn calculate_idx(&self, row_idx: usize, col_idx: usize) -> usize {
        assert!(
            row_idx < self.vertex_count,
            "Adjacency matrix row out of bounds"
        );
        assert!(
            col_idx < self.vertex_count,
            "Adjacency matrix column out of bounds"
        );
        row_idx * self.vertex_count + col_idx
    }

    pub fn get(&self, row_idx: usize, col_idx: usize) -> Option<i64> {
        let idx = self.calculate_idx(row_idx, col_idx);
        self.matrix[idx]
    }

    pub fn set(&mut self, row_idx: usize, col_idx: usize, value: Option<i64>) {
        let idx = self.calculate_idx(row_idx, col_idx);
        self.matrix[idx] = value;
    }
}

/// Simple list of arcs. Taken verbatim from the definition, unless otherwise reordered.
pub struct ArcList {
    arcs: Vec<GraphArc>,
}

impl GraphRepresentation for ArcList {
    fn arcs(&self) -> impl Iterator<Item = GraphArc> + '_ {
        self.arcs.iter().copied()
    }

    fn outgoing_arcs(&self, from: VertexId) -> impl Iterator<Item = GraphArc> + '_ {
        self.arcs
            .iter()
            .filter(move |&arc| arc.source == from)
            .copied()
    }

    fn arc_exists(&self, from: VertexId, to: VertexId) -> bool {
        self.arcs
            .iter()
            .any(move |&arc| arc.source == from && arc.destination == to)
    }

    fn get_arc(&self, from: VertexId, to: VertexId) -> Option<GraphArc> {
        self.arcs
            .iter()
            .find(move |&arc| arc.source == from && arc.destination == to)
            .copied()
    }
}

impl ArcList {
    pub fn new(arcs: Vec<GraphArc>) -> ArcList {
        ArcList { arcs }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct GraphVertex {
    pub coords: Option<IntCoords2D>,
}

impl GraphVertex {
    pub fn new(coords: IntCoords2D) -> Self {
        GraphVertex {
            coords: Some(coords),
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct GraphArc {
    pub source: VertexId,
    pub destination: VertexId,
    pub weight: i64,
}

impl GraphArc {
    pub fn new(source: VertexId, destination: VertexId, weight: i64) -> Self {
        GraphArc {
            source,
            destination,
            weight,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::AdjacencyMatrix;

    /// Rejects invalid rows and columns for both reads and writes.
    #[test]
    fn adjacency_matrix_rejects_each_out_of_bounds_coordinate() {
        const VERTEX_COUNT: usize = 2;
        for (row, column) in [(0, VERTEX_COUNT), (VERTEX_COUNT, 0)] {
            assert!(
                std::panic::catch_unwind(|| {
                    let matrix = AdjacencyMatrix::new(VERTEX_COUNT);
                    matrix.get(row, column)
                })
                .is_err()
            );
            assert!(
                std::panic::catch_unwind(|| {
                    let mut matrix = AdjacencyMatrix::new(VERTEX_COUNT);
                    matrix.set(row, column, Some(1));
                })
                .is_err()
            );
        }
    }
}
