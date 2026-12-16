//! Arc orders compared in the Bellman-Ford arc-order experiment (PB1).
//!
//! Every order starts from the arcs sorted by (source, destination), so the result
//! does not depend on the order in which the generator produced them. Orders based
//! on a numeric criterion use a stable sort, which leaves ties in that base order.

use std::cmp::Reverse;
use std::collections::VecDeque;

use rand::{SeedableRng, rngs::StdRng, seq::SliceRandom};

use crate::data_model::graphs::{GraphArc, GraphDefinition, VertexId};

/// Hop distance given to vertices that cannot be reached from the source.
///
/// It is the largest possible value, so arcs leaving such vertices go last.
const UNREACHABLE_HOP_DISTANCE: usize = usize::MAX;

/// Direction in which arcs are sorted by a numeric criterion.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub enum SortDirection {
    Ascending,
    Descending,
}

/// Order in which Bellman-Ford goes through the arcs.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub enum ArcOrder {
    /// By source vertex, then by destination vertex.
    BySource,
    /// The `BySource` order reversed.
    Reversed,
    /// Shuffled with a given seed.
    Random,
    /// By the outdegree of the arc's source vertex.
    SourceOutdegree(SortDirection),
    /// By the outdegree of the arc's destination vertex.
    DestinationOutdegree(SortDirection),
    /// By the BFS hop distance of the arc's source from the task source, ascending.
    BfsHopDistance,
}

impl ArcOrder {
    /// All orders examined in PB1.
    pub const ALL: [ArcOrder; 8] = [
        ArcOrder::BySource,
        ArcOrder::Reversed,
        ArcOrder::Random,
        ArcOrder::SourceOutdegree(SortDirection::Descending),
        ArcOrder::SourceOutdegree(SortDirection::Ascending),
        ArcOrder::DestinationOutdegree(SortDirection::Descending),
        ArcOrder::DestinationOutdegree(SortDirection::Ascending),
        ArcOrder::BfsHopDistance,
    ];
}

/// Returns a copy of the definition's arcs arranged in the given order.
///
/// `source` is used only by `BfsHopDistance` and `seed` only by `Random`.
pub fn ordered_arcs(
    definition: &GraphDefinition,
    order: ArcOrder,
    source: VertexId,
    seed: u64,
) -> Vec<GraphArc> {
    let mut arcs: Vec<GraphArc> = definition.arcs.clone();
    arcs.sort_by_key(|arc: &GraphArc| (arc.source.0, arc.destination.0));

    match order {
        ArcOrder::BySource => {}
        ArcOrder::Reversed => arcs.reverse(),
        ArcOrder::Random => arcs.shuffle(&mut StdRng::seed_from_u64(seed)),
        ArcOrder::SourceOutdegree(direction) => {
            let degrees: Vec<usize> = outdegrees(definition);
            sort_by_criterion(&mut arcs, |arc: &GraphArc| degrees[arc.source.0], direction);
        }
        ArcOrder::DestinationOutdegree(direction) => {
            let degrees: Vec<usize> = outdegrees(definition);
            sort_by_criterion(
                &mut arcs,
                |arc: &GraphArc| degrees[arc.destination.0],
                direction,
            );
        }
        ArcOrder::BfsHopDistance => {
            let hops: Vec<usize> = hop_distances(definition, source);
            sort_by_criterion(
                &mut arcs,
                |arc: &GraphArc| hops[arc.source.0],
                SortDirection::Ascending,
            );
        }
    }

    arcs
}

/// Stable sort by `criterion`, so arcs with equal values keep their current order.
fn sort_by_criterion(
    arcs: &mut [GraphArc],
    criterion: impl Fn(&GraphArc) -> usize,
    direction: SortDirection,
) {
    match direction {
        SortDirection::Ascending => arcs.sort_by_key(|arc: &GraphArc| criterion(arc)),
        SortDirection::Descending => arcs.sort_by_key(|arc: &GraphArc| Reverse(criterion(arc))),
    }
}

/// Counts the outgoing arcs of every vertex.
fn outdegrees(definition: &GraphDefinition) -> Vec<usize> {
    let mut degrees: Vec<usize> = vec![0; definition.vertices.len()];
    for arc in &definition.arcs {
        degrees[arc.source.0] += 1;
    }
    degrees
}

/// Counts how many arcs separate each vertex from `source`, using BFS.
fn hop_distances(definition: &GraphDefinition, source: VertexId) -> Vec<usize> {
    let vertex_count: usize = definition.vertices.len();
    let mut neighbours: Vec<Vec<usize>> = vec![Vec::new(); vertex_count];
    for arc in &definition.arcs {
        neighbours[arc.source.0].push(arc.destination.0);
    }

    let mut hops: Vec<usize> = vec![UNREACHABLE_HOP_DISTANCE; vertex_count];
    let mut queue: VecDeque<usize> = VecDeque::new();
    hops[source.0] = 0;
    queue.push_back(source.0);

    while let Some(vertex) = queue.pop_front() {
        for &neighbour in &neighbours[vertex] {
            if hops[neighbour] == UNREACHABLE_HOP_DISTANCE {
                hops[neighbour] = hops[vertex] + 1;
                queue.push_back(neighbour);
            }
        }
    }

    hops
}

#[cfg(test)]
mod tests {
    use super::{ArcOrder, SortDirection, hop_distances, ordered_arcs, outdegrees};

    use crate::algorithms::bellman_ford::BellmanFord;
    use crate::data_model::graphs::{
        AdjacencyListGraph, ArcListGraph, GraphArc, GraphDefinition, GraphDefinitionBuilder,
        VertexId,
    };
    use crate::utils::experiments::graph_generator::RandomGraphGenerator;

    const SEED: u64 = 42;
    const OTHER_SEED: u64 = 7;
    const MAX_WEIGHT_FACTOR: f64 = 1.1;
    const VERTEX_COUNT: u16 = 30;
    const DENSITIES: [f64; 4] = [0.05, 0.3, 0.75, 1.0];

    /// Six vertices; vertex 0 has three outgoing arcs, the rest have one.
    /// Nothing leads to vertex 5. Arcs are added out of order on purpose.
    fn small_definition() -> GraphDefinition {
        let mut builder = GraphDefinitionBuilder::default();
        let vertices: Vec<VertexId> = (0..6).map(|_| builder.add_vertex(None)).collect();
        for (source, destination) in [
            (2, 0),
            (0, 1),
            (3, 4),
            (0, 2),
            (5, 0),
            (1, 2),
            (0, 3),
            (4, 1),
        ] {
            builder.add_arc(vertices[source], vertices[destination], 1);
        }
        builder.build()
    }

    /// Turns arcs into (source, destination) pairs for readable comparisons.
    fn pairs(arcs: &[GraphArc]) -> Vec<(usize, usize)> {
        arcs.iter()
            .map(|arc: &GraphArc| (arc.source.0, arc.destination.0))
            .collect()
    }

    /// Graphs from the generator at several densities.
    fn generated_definitions() -> Vec<GraphDefinition> {
        let mut generator = RandomGraphGenerator::new(SEED);
        DENSITIES
            .iter()
            .map(|&density| {
                generator
                    .random_graph(VERTEX_COUNT, density, Some(MAX_WEIGHT_FACTOR))
                    .unwrap()
            })
            .collect()
    }

    /// Checks every deterministic order on a small graph where the result can be written by hand.
    #[test]
    fn orders_match_hand_written_expectations() {
        let definition = small_definition();
        let source = VertexId(3);
        let by_source = vec![
            (0, 1),
            (0, 2),
            (0, 3),
            (1, 2),
            (2, 0),
            (3, 4),
            (4, 1),
            (5, 0),
        ];
        let expectations: [(ArcOrder, Vec<(usize, usize)>); 7] = [
            (ArcOrder::BySource, by_source.clone()),
            (
                ArcOrder::Reversed,
                by_source.iter().rev().copied().collect(),
            ),
            (
                ArcOrder::SourceOutdegree(SortDirection::Descending),
                vec![
                    (0, 1),
                    (0, 2),
                    (0, 3),
                    (1, 2),
                    (2, 0),
                    (3, 4),
                    (4, 1),
                    (5, 0),
                ],
            ),
            (
                ArcOrder::SourceOutdegree(SortDirection::Ascending),
                vec![
                    (1, 2),
                    (2, 0),
                    (3, 4),
                    (4, 1),
                    (5, 0),
                    (0, 1),
                    (0, 2),
                    (0, 3),
                ],
            ),
            (
                ArcOrder::DestinationOutdegree(SortDirection::Descending),
                vec![
                    (2, 0),
                    (5, 0),
                    (0, 1),
                    (0, 2),
                    (0, 3),
                    (1, 2),
                    (3, 4),
                    (4, 1),
                ],
            ),
            (
                ArcOrder::DestinationOutdegree(SortDirection::Ascending),
                vec![
                    (0, 1),
                    (0, 2),
                    (0, 3),
                    (1, 2),
                    (3, 4),
                    (4, 1),
                    (2, 0),
                    (5, 0),
                ],
            ),
            // From vertex 3: 3 -> 4 -> 1 -> 2 -> 0, and vertex 5 is unreachable.
            (
                ArcOrder::BfsHopDistance,
                vec![
                    (3, 4),
                    (4, 1),
                    (1, 2),
                    (2, 0),
                    (0, 1),
                    (0, 2),
                    (0, 3),
                    (5, 0),
                ],
            ),
        ];

        for (order, expected) in expectations {
            let arcs: Vec<GraphArc> = ordered_arcs(&definition, order, source, SEED);
            assert_eq!(pairs(&arcs), expected, "order={order:?}");
        }
    }

    /// Checks that every order only rearranges the arcs and gives the same list for the same seed.
    #[test]
    fn orders_are_repeatable_permutations_of_the_definition() {
        for definition in generated_definitions() {
            let mut expected: Vec<GraphArc> = definition.arcs.clone();
            expected.sort_by_key(|arc: &GraphArc| (arc.source.0, arc.destination.0));

            for order in ArcOrder::ALL {
                let arcs: Vec<GraphArc> = ordered_arcs(&definition, order, VertexId(0), SEED);
                assert_eq!(
                    arcs,
                    ordered_arcs(&definition, order, VertexId(0), SEED),
                    "order={order:?}"
                );

                let mut sorted: Vec<GraphArc> = arcs.clone();
                sorted.sort_by_key(|arc: &GraphArc| (arc.source.0, arc.destination.0));
                assert_eq!(sorted, expected, "order={order:?}");
            }
        }
    }

    /// Checks that the random order depends on the seed and differs from the base order.
    #[test]
    fn random_order_depends_on_the_seed() {
        let definition = generated_definitions().pop().unwrap();
        let base: Vec<GraphArc> = ordered_arcs(&definition, ArcOrder::BySource, VertexId(0), SEED);
        let first: Vec<GraphArc> = ordered_arcs(&definition, ArcOrder::Random, VertexId(0), SEED);
        let second: Vec<GraphArc> =
            ordered_arcs(&definition, ArcOrder::Random, VertexId(0), OTHER_SEED);

        assert_ne!(first, base);
        assert_ne!(first, second);
    }

    /// Checks the criterion direction and that ties stay sorted by (source, destination).
    #[test]
    fn criterion_orders_keep_direction_and_break_ties_by_vertex_ids() {
        for definition in generated_definitions() {
            let degrees: Vec<usize> = outdegrees(&definition);
            let hops: Vec<usize> = hop_distances(&definition, VertexId(0));
            let cases: [(ArcOrder, Box<dyn Fn(&GraphArc) -> usize>, SortDirection); 5] = [
                (
                    ArcOrder::SourceOutdegree(SortDirection::Descending),
                    Box::new(|arc: &GraphArc| degrees[arc.source.0]),
                    SortDirection::Descending,
                ),
                (
                    ArcOrder::SourceOutdegree(SortDirection::Ascending),
                    Box::new(|arc: &GraphArc| degrees[arc.source.0]),
                    SortDirection::Ascending,
                ),
                (
                    ArcOrder::DestinationOutdegree(SortDirection::Descending),
                    Box::new(|arc: &GraphArc| degrees[arc.destination.0]),
                    SortDirection::Descending,
                ),
                (
                    ArcOrder::DestinationOutdegree(SortDirection::Ascending),
                    Box::new(|arc: &GraphArc| degrees[arc.destination.0]),
                    SortDirection::Ascending,
                ),
                (
                    ArcOrder::BfsHopDistance,
                    Box::new(|arc: &GraphArc| hops[arc.source.0]),
                    SortDirection::Ascending,
                ),
            ];

            for (order, criterion, direction) in cases {
                let arcs: Vec<GraphArc> = ordered_arcs(&definition, order, VertexId(0), SEED);
                for pair in arcs.windows(2) {
                    let (earlier, later): (usize, usize) =
                        (criterion(&pair[0]), criterion(&pair[1]));
                    let direction_kept: bool = match direction {
                        SortDirection::Ascending => earlier <= later,
                        SortDirection::Descending => earlier >= later,
                    };
                    assert!(direction_kept, "order={order:?}");
                    if earlier == later {
                        assert!(
                            (pair[0].source.0, pair[0].destination.0)
                                < (pair[1].source.0, pair[1].destination.0),
                            "order={order:?}"
                        );
                    }
                }
            }
        }
    }

    /// Checks that Bellman-Ford finds the same distances whatever the arc order.
    #[test]
    fn bellman_ford_distances_do_not_depend_on_the_order() {
        for definition in generated_definitions() {
            let source = VertexId(0);
            let expected: Vec<Option<i64>> =
                BellmanFord::run(&AdjacencyListGraph::from_definition(&definition), source)
                    .unwrap()
                    .distances;

            for order in ArcOrder::ALL {
                let arcs: Vec<GraphArc> = ordered_arcs(&definition, order, source, SEED);
                let graph = ArcListGraph::from_definition_with_arcs(&definition, arcs);
                assert_eq!(
                    BellmanFord::run(&graph, source).unwrap().distances,
                    expected,
                    "order={order:?}"
                );
            }
        }
    }
}
