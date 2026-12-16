//! Named algorithm configurations from the performance experiment plan.

/// Graph representation selected for an algorithm experiment.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum ExperimentGraphRepresentation {
    /// Adjacency matrix.
    Matrix,
    /// Adjacency list.
    List,
}

/// Method used to select the next vertex.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum VertexSelection {
    /// Linear search.
    Linear,
    /// Binary heap.
    Heap,
}

/// Scaling factor applied to the Euclidean A* heuristic.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum HeuristicScaleFactor {
    /// Zero percent.
    H000,
    /// Twenty-five percent.
    H025,
    /// Fifty percent.
    H050,
    /// Seventy-five percent.
    H075,
    /// One hundred percent.
    H100,
}

impl HeuristicScaleFactor {
    pub fn create_heuristic(&self) -> EuclideanHeuristic {
        match self {
            H000 => EuclideanHeuristic::new(0.0f64),
            H025 => EuclideanHeuristic::new(0.25f64),
            H050 => EuclideanHeuristic::new(0.50f64),
            H075 => EuclideanHeuristic::new(0.75f64),
            H100 => EuclideanHeuristic::new(1.0f64),
        }
    }
}

/// A valid algorithm configuration in the performance experiment plan.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum AlgorithmConfiguration {
    /// Dijkstra's algorithm with its graph representation and selection method.
    Dijkstra {
        /// Input graph representation.
        representation: ExperimentGraphRepresentation,
        /// Next-vertex selection method.
        selection: VertexSelection,
    },
    /// Bellman–Ford with its graph representation.
    BellmanFord {
        /// Input graph representation.
        representation: ExperimentGraphRepresentation,
    },
    /// A* with its graph representation, selection method and heuristic scale.
    AStar {
        /// Input graph representation.
        representation: ExperimentGraphRepresentation,
        /// Next-vertex selection method.
        selection: VertexSelection,
        /// Scaling factor for the Euclidean heuristic.
        heuristic_scale_factor: HeuristicScaleFactor,
    },
    /// Floyd–Warshall using a distance matrix.
    FloydWarshall,
    /// Bellman–Ford over an arc list in a given order.
    BellmanFordArcOrder {
        /// Order in which the arcs are listed.
        order: ArcOrder,
    },
    /// All-pairs shortest paths by running Dijkstra's algorithm from every vertex.
    DijkstraApsp {
        /// Input graph representation.
        representation: ExperimentGraphRepresentation,
        /// Next-vertex selection method.
        selection: VertexSelection,
    },
}

impl AlgorithmConfiguration {
    /// Returns the segment identifier used in Report 1.
    pub fn id(self) -> String {
        use AlgorithmConfiguration::{
            AStar, BellmanFord, BellmanFordArcOrder, Dijkstra, DijkstraApsp, FloydWarshall,
        };
        use ExperimentGraphRepresentation::{List, Matrix};
        use HeuristicScaleFactor::{H000, H025, H050, H075, H100};
        use VertexSelection::{Heap, Linear};

        let representation_id = |representation| match representation {
            Matrix => "MAT",
            List => "LST",
        };
        let selection_id = |selection| match selection {
            Linear => "LIN",
            Heap => "HEAP",
        };

        match self {
            Dijkstra {
                representation,
                selection,
            } => {
                format!(
                    "DIJK-{}-{}",
                    representation_id(representation),
                    selection_id(selection)
                )
            }
            DijkstraApsp {
                representation,
                selection,
            } => {
                format!(
                    "APSPDIJK-{}-{}",
                    representation_id(representation),
                    selection_id(selection)
                )
            }
            BellmanFord { representation } => format!("BF-{}", representation_id(representation)),
            BellmanFordArcOrder { order } => String::from(match order {
                ArcOrder::BySource => "BF-SRC",
                ArcOrder::Reversed => "BF-REV",
                ArcOrder::Random => "BF-RND",
                ArcOrder::SourceOutdegree(SortDirection::Descending) => "BF-SRCDEG-DESC",
                ArcOrder::SourceOutdegree(SortDirection::Ascending) => "BF-SRCDEG-ASC",
                ArcOrder::DestinationOutdegree(SortDirection::Descending) => "BF-DSTDEG-DESC",
                ArcOrder::DestinationOutdegree(SortDirection::Ascending) => "BF-DSTDEG-ASC",
                ArcOrder::BfsHopDistance => "BF-BFS",
            }),
            AStar {
                representation,
                selection,
                heuristic_scale_factor,
            } => {
                let scale_id = match heuristic_scale_factor {
                    H000 => "H000",
                    H025 => "H025",
                    H050 => "H050",
                    H075 => "H075",
                    H100 => "H100",
                };
                format!(
                    "AST-{}-{}-{}",
                    representation_id(representation),
                    selection_id(selection),
                    scale_id
                )
            }
            FloydWarshall => String::from("FW-MAT"),
        }
    }
}

use AlgorithmConfiguration::{
    AStar, BellmanFord, BellmanFordArcOrder, Dijkstra, DijkstraApsp, FloydWarshall,
};
use ExperimentGraphRepresentation::{List, Matrix};
use HeuristicScaleFactor::{H000, H025, H050, H075, H100};
use VertexSelection::{Heap, Linear};

use crate::algorithms::a_star::heuristics::EuclideanHeuristic;
use crate::utils::experiments::arc_orders::{ArcOrder, SortDirection};

/// Dijkstra with matrix and linear selection.
pub const DIJK_MAT_LIN: AlgorithmConfiguration = Dijkstra {
    representation: Matrix,
    selection: Linear,
};
/// Dijkstra with matrix and heap selection.
pub const DIJK_MAT_HEAP: AlgorithmConfiguration = Dijkstra {
    representation: Matrix,
    selection: Heap,
};
/// Dijkstra with list and linear selection.
pub const DIJK_LST_LIN: AlgorithmConfiguration = Dijkstra {
    representation: List,
    selection: Linear,
};
/// Dijkstra with list and heap selection.
pub const DIJK_LST_HEAP: AlgorithmConfiguration = Dijkstra {
    representation: List,
    selection: Heap,
};
/// Bellman–Ford with matrix representation.
pub const BF_MAT: AlgorithmConfiguration = BellmanFord {
    representation: Matrix,
};
/// Bellman–Ford with list representation.
pub const BF_LST: AlgorithmConfiguration = BellmanFord {
    representation: List,
};

/// A* with matrix, linear selection and zero heuristic.
pub const AST_MAT_LIN_H000: AlgorithmConfiguration = AStar {
    representation: Matrix,
    selection: Linear,
    heuristic_scale_factor: H000,
};
/// A* with matrix, linear selection and 25% heuristic.
pub const AST_MAT_LIN_H025: AlgorithmConfiguration = AStar {
    representation: Matrix,
    selection: Linear,
    heuristic_scale_factor: H025,
};
/// A* with matrix, linear selection and 50% heuristic.
pub const AST_MAT_LIN_H050: AlgorithmConfiguration = AStar {
    representation: Matrix,
    selection: Linear,
    heuristic_scale_factor: H050,
};
/// A* with matrix, linear selection and 75% heuristic.
pub const AST_MAT_LIN_H075: AlgorithmConfiguration = AStar {
    representation: Matrix,
    selection: Linear,
    heuristic_scale_factor: H075,
};
/// A* with matrix, linear selection and 100% heuristic.
pub const AST_MAT_LIN_H100: AlgorithmConfiguration = AStar {
    representation: Matrix,
    selection: Linear,
    heuristic_scale_factor: H100,
};
/// A* with matrix, heap selection and zero heuristic.
pub const AST_MAT_HEAP_H000: AlgorithmConfiguration = AStar {
    representation: Matrix,
    selection: Heap,
    heuristic_scale_factor: H000,
};
/// A* with matrix, heap selection and 25% heuristic.
pub const AST_MAT_HEAP_H025: AlgorithmConfiguration = AStar {
    representation: Matrix,
    selection: Heap,
    heuristic_scale_factor: H025,
};
/// A* with matrix, heap selection and 50% heuristic.
pub const AST_MAT_HEAP_H050: AlgorithmConfiguration = AStar {
    representation: Matrix,
    selection: Heap,
    heuristic_scale_factor: H050,
};
/// A* with matrix, heap selection and 75% heuristic.
pub const AST_MAT_HEAP_H075: AlgorithmConfiguration = AStar {
    representation: Matrix,
    selection: Heap,
    heuristic_scale_factor: H075,
};
/// A* with matrix, heap selection and 100% heuristic.
pub const AST_MAT_HEAP_H100: AlgorithmConfiguration = AStar {
    representation: Matrix,
    selection: Heap,
    heuristic_scale_factor: H100,
};
/// A* with list, linear selection and zero heuristic.
pub const AST_LST_LIN_H000: AlgorithmConfiguration = AStar {
    representation: List,
    selection: Linear,
    heuristic_scale_factor: H000,
};
/// A* with list, linear selection and 25% heuristic.
pub const AST_LST_LIN_H025: AlgorithmConfiguration = AStar {
    representation: List,
    selection: Linear,
    heuristic_scale_factor: H025,
};
/// A* with list, linear selection and 50% heuristic.
pub const AST_LST_LIN_H050: AlgorithmConfiguration = AStar {
    representation: List,
    selection: Linear,
    heuristic_scale_factor: H050,
};
/// A* with list, linear selection and 75% heuristic.
pub const AST_LST_LIN_H075: AlgorithmConfiguration = AStar {
    representation: List,
    selection: Linear,
    heuristic_scale_factor: H075,
};
/// A* with list, linear selection and 100% heuristic.
pub const AST_LST_LIN_H100: AlgorithmConfiguration = AStar {
    representation: List,
    selection: Linear,
    heuristic_scale_factor: H100,
};
/// A* with list, heap selection and zero heuristic.
pub const AST_LST_HEAP_H000: AlgorithmConfiguration = AStar {
    representation: List,
    selection: Heap,
    heuristic_scale_factor: H000,
};
/// A* with list, heap selection and 25% heuristic.
pub const AST_LST_HEAP_H025: AlgorithmConfiguration = AStar {
    representation: List,
    selection: Heap,
    heuristic_scale_factor: H025,
};
/// A* with list, heap selection and 50% heuristic.
pub const AST_LST_HEAP_H050: AlgorithmConfiguration = AStar {
    representation: List,
    selection: Heap,
    heuristic_scale_factor: H050,
};
/// A* with list, heap selection and 75% heuristic.
pub const AST_LST_HEAP_H075: AlgorithmConfiguration = AStar {
    representation: List,
    selection: Heap,
    heuristic_scale_factor: H075,
};
/// A* with list, heap selection and 100% heuristic.
pub const AST_LST_HEAP_H100: AlgorithmConfiguration = AStar {
    representation: List,
    selection: Heap,
    heuristic_scale_factor: H100,
};

/// Floyd–Warshall with a distance matrix.
pub const FW_MAT: AlgorithmConfiguration = FloydWarshall;

/// Bellman–Ford over arcs ordered by source vertex.
pub const BF_SRC: AlgorithmConfiguration = BellmanFordArcOrder {
    order: ArcOrder::BySource,
};
/// Bellman–Ford over arcs in the reverse of the source-vertex order.
pub const BF_REV: AlgorithmConfiguration = BellmanFordArcOrder {
    order: ArcOrder::Reversed,
};
/// Bellman–Ford over arcs in a seeded random order.
pub const BF_RND: AlgorithmConfiguration = BellmanFordArcOrder {
    order: ArcOrder::Random,
};
/// Bellman–Ford over arcs by descending outdegree of the source vertex.
pub const BF_SRCDEG_DESC: AlgorithmConfiguration = BellmanFordArcOrder {
    order: ArcOrder::SourceOutdegree(SortDirection::Descending),
};
/// Bellman–Ford over arcs by ascending outdegree of the source vertex.
pub const BF_SRCDEG_ASC: AlgorithmConfiguration = BellmanFordArcOrder {
    order: ArcOrder::SourceOutdegree(SortDirection::Ascending),
};
/// Bellman–Ford over arcs by descending outdegree of the destination vertex.
pub const BF_DSTDEG_DESC: AlgorithmConfiguration = BellmanFordArcOrder {
    order: ArcOrder::DestinationOutdegree(SortDirection::Descending),
};
/// Bellman–Ford over arcs by ascending outdegree of the destination vertex.
pub const BF_DSTDEG_ASC: AlgorithmConfiguration = BellmanFordArcOrder {
    order: ArcOrder::DestinationOutdegree(SortDirection::Ascending),
};
/// Bellman–Ford over arcs by ascending BFS hop distance of the source vertex.
pub const BF_BFS: AlgorithmConfiguration = BellmanFordArcOrder {
    order: ArcOrder::BfsHopDistance,
};

/// The configurations compared in RQ1: the list variant from the main study as a
/// reference, followed by the eight arc orders.
pub const RQ1_CONFIGURATIONS: [AlgorithmConfiguration; 9] = [
    BF_LST,
    BF_SRC,
    BF_REV,
    BF_RND,
    BF_SRCDEG_DESC,
    BF_SRCDEG_ASC,
    BF_DSTDEG_DESC,
    BF_DSTDEG_ASC,
    BF_BFS,
];

/// All-pairs Dijkstra with list and heap selection.
pub const APSP_DIJK_LST_HEAP: AlgorithmConfiguration = DijkstraApsp {
    representation: List,
    selection: Heap,
};

/// The two configurations compared in RQ2, in report order.
pub const RQ2_CONFIGURATIONS: [AlgorithmConfiguration; 2] = [APSP_DIJK_LST_HEAP, FW_MAT];

/// All named algorithm configurations, in the order specified by Report 1.
pub const ALGORITHM_CONFIGURATIONS: [AlgorithmConfiguration; 27] = [
    DIJK_MAT_LIN,
    DIJK_MAT_HEAP,
    DIJK_LST_LIN,
    DIJK_LST_HEAP,
    BF_MAT,
    BF_LST,
    AST_MAT_LIN_H000,
    AST_MAT_LIN_H025,
    AST_MAT_LIN_H050,
    AST_MAT_LIN_H075,
    AST_MAT_LIN_H100,
    AST_MAT_HEAP_H000,
    AST_MAT_HEAP_H025,
    AST_MAT_HEAP_H050,
    AST_MAT_HEAP_H075,
    AST_MAT_HEAP_H100,
    AST_LST_LIN_H000,
    AST_LST_LIN_H025,
    AST_LST_LIN_H050,
    AST_LST_LIN_H075,
    AST_LST_LIN_H100,
    AST_LST_HEAP_H000,
    AST_LST_HEAP_H025,
    AST_LST_HEAP_H050,
    AST_LST_HEAP_H075,
    AST_LST_HEAP_H100,
    FW_MAT,
];

#[cfg(test)]
mod tests {
    use super::*;
    use std::collections::HashSet;

    /// Verifies every configuration and its identifier against the report table.
    #[test]
    fn configurations_match_report_identifiers_in_order() {
        let expected = [
            "DIJK-MAT-LIN",
            "DIJK-MAT-HEAP",
            "DIJK-LST-LIN",
            "DIJK-LST-HEAP",
            "BF-MAT",
            "BF-LST",
            "AST-MAT-LIN-H000",
            "AST-MAT-LIN-H025",
            "AST-MAT-LIN-H050",
            "AST-MAT-LIN-H075",
            "AST-MAT-LIN-H100",
            "AST-MAT-HEAP-H000",
            "AST-MAT-HEAP-H025",
            "AST-MAT-HEAP-H050",
            "AST-MAT-HEAP-H075",
            "AST-MAT-HEAP-H100",
            "AST-LST-LIN-H000",
            "AST-LST-LIN-H025",
            "AST-LST-LIN-H050",
            "AST-LST-LIN-H075",
            "AST-LST-LIN-H100",
            "AST-LST-HEAP-H000",
            "AST-LST-HEAP-H025",
            "AST-LST-HEAP-H050",
            "AST-LST-HEAP-H075",
            "AST-LST-HEAP-H100",
            "FW-MAT",
        ];
        let actual: Vec<String> = ALGORITHM_CONFIGURATIONS
            .iter()
            .map(|configuration| configuration.id())
            .collect();
        assert_eq!(actual, expected);
        assert_eq!(actual.iter().collect::<HashSet<_>>().len(), expected.len());
        assert_eq!(
            ALGORITHM_CONFIGURATIONS
                .iter()
                .collect::<HashSet<_>>()
                .len(),
            expected.len()
        );
    }
}
