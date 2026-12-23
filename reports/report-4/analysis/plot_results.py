"""Draw the Report 4 research-question figures from validated derived data.

Run after analyze_results.py. No raw measurements are changed. The R3 map
divides existing medians without pooling them with paired PB1/PB2 results.
PDF files are report inputs; optional PNG previews are written outside
the repository for visual inspection.
"""

from __future__ import annotations

import argparse
import csv
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Final

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.axes import Axes
from matplotlib.colors import LinearSegmentedColormap, LogNorm, Normalize, TwoSlopeNorm
from matplotlib.figure import Figure

REPORT: Final = Path(__file__).resolve().parents[1]
DATA_DIRECTORY: Final = REPORT / "data" / "rq"
FIGURE_DIRECTORY: Final = REPORT / "figures"
DENSITIES_RQ1: Final = (0.01, 0.05, 0.20, 0.50, 0.90, 1.0)
DENSITIES_RQ2: Final = (
    0.01, 0.05, 0.20, 0.30, 0.40, 0.50, 0.60, 0.70, 0.80, 0.90, 1.0,
)
VERTEX_COUNTS: Final = (25, 50, 100, 250, 500)
REFERENCE_VARIANT: Final = "RQ1-BF-SRC"
DIJKSTRA: Final = "RQ2-APSPDIJK-LST-HEAP"
FLOYD_WARSHALL: Final = "RQ2-FW-MAT"
NANOSECONDS_PER_MILLISECOND: Final = 1_000_000.0


@dataclass(frozen=True)
class LineStyle:
    """One distinguishable line in a result figure."""

    label: str
    color: str
    marker: str
    linestyle: str


ARC_ORDERS: Final = (
    ("RQ1-BF-LST", "lista sąsiedztwa"),
    (REFERENCE_VARIANT, "odniesienia"),
    ("RQ1-BF-REV", "odwrócona"),
    ("RQ1-BF-RND", "losowa"),
    ("RQ1-BF-SRCDEG-DESC", "stopień początku,\nmalejąco"),
    ("RQ1-BF-SRCDEG-ASC", "stopień początku,\nrosnąco"),
    ("RQ1-BF-DSTDEG-DESC", "stopień końca,\nmalejąco"),
    ("RQ1-BF-DSTDEG-ASC", "stopień końca,\nrosnąco"),
    ("RQ1-BF-BFS", "BFS"),
)
SIZE_STYLES: Final = (
    LineStyle("25", "#0072B2", "o", "-"),
    LineStyle("50", "#D55E00", "s", "--"),
    LineStyle("100", "#009E73", "^", "-."),
    LineStyle("250", "#CC79A7", "D", ":"),
    LineStyle("500", "#000000", "X", "-"),
)
ALGORITHM_STYLES: Final = {
    DIJKSTRA: LineStyle("wielokrotna Dijkstra", "#0072B2", "o", "-"),
    FLOYD_WARSHALL: LineStyle("Floyd-Warshall", "#D55E00", "s", "--"),
}
APSP_RATIO_LIMITS: Final = (0.15, 1.6)
APSP_TIME_PANEL_SIZE: Final = 500
REPRESENTATION_PAIRS: Final = (
    ("Dijkstra\nliniowy wybór wierzchołka", "DIJK-MAT-LIN", "DIJK-LST-LIN"),
    ("Dijkstra\nkopcowy wybór wierzchołka", "DIJK-MAT-HEAP", "DIJK-LST-HEAP"),
    ("Bellman-Ford", "BF-MAT", "BF-LST"),
    ("A* H000\nliniowy wybór wierzchołka", "AST-MAT-LIN-H000", "AST-LST-LIN-H000"),
    ("A* H050\nliniowy wybór wierzchołka", "AST-MAT-LIN-H050", "AST-LST-LIN-H050"),
    ("A* H100\nliniowy wybór wierzchołka", "AST-MAT-LIN-H100", "AST-LST-LIN-H100"),
    ("A* H000\nkopcowy wybór wierzchołka", "AST-MAT-HEAP-H000", "AST-LST-HEAP-H000"),
    ("A* H050\nkopcowy wybór wierzchołka", "AST-MAT-HEAP-H050", "AST-LST-HEAP-H050"),
    ("A* H100\nkopcowy wybór wierzchołka", "AST-MAT-HEAP-H100", "AST-LST-HEAP-H100"),
)
REPORT_THREE_AGGREGATES: Final = REPORT.parent / "report-3" / "data" / "aggregates.csv"
SAMPLE_SIZE: Final = 200
NANOSECONDS_PER_MICROSECOND: Final = 1_000.0
BYTES_PER_KIBIBYTE: Final = 1_024.0
BYTES_PER_MEGABYTE: Final = 1_000_000.0
REPORT_THREE: Final = "R3"
RESEARCH_QUESTION_TWO: Final = "rq2"


@dataclass(frozen=True)
class SummaryPanel:
    """One variant shown as a size-by-density map in the summary figures.

    Variants listed in ``identical_to`` must have exactly the same medians.
    They are checked and represented by this single panel, for example list
    and matrix variants whose measured memory excludes the input graph.
    """

    source: str
    variant: str
    title: str = ""
    identical_to: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class SummaryMetric:
    """How one metric is read from both campaigns and shown in a summary figure."""

    report_three_campaign: str
    research_question_metric: str
    divisor: float
    colorbar_label: str


@dataclass(frozen=True)
class SummaryFigure:
    """One problem class and one metric drawn as a grid of size-by-density maps."""

    name: str
    metric: SummaryMetric
    panels: tuple[tuple[SummaryPanel | None, ...], ...]
    height: float
    column_titles: tuple[str, ...] = ()
    row_titles: tuple[str, ...] = ()
    width: float = 7.4
    densities: tuple[float, ...] = DENSITIES_RQ1


TIME: Final = SummaryMetric(
    "performance", "time_ns", NANOSECONDS_PER_MICROSECOND,
    "Mediana czasu wykonania [µs], skala log.",
)
MEMORY: Final = SummaryMetric(
    "memory", "auxiliary_memory_bytes", BYTES_PER_KIBIBYTE,
    "Mediana szczytowej pamięci pomocniczej i wynikowej [KiB], skala log.",
)
HEURISTIC_SCALES: Final = ("H000", "H025", "H050", "H075", "H100")
LIST_AND_MATRIX: Final = "lista i macierz\nsąsiedztwa"


def r3_panel(variant: str, title: str = "", identical: tuple[str, ...] = ()) -> SummaryPanel:
    """Describe a Report 3 panel, optionally standing for identical R3 variants."""
    return SummaryPanel(
        REPORT_THREE, variant, title,
        tuple((REPORT_THREE, other) for other in identical),
    )


def astar_variant(representation: str, selection: str, scale: str) -> str:
    """Build a Report 3 A* identifier from its three independent features."""
    return f"AST-{representation}-{selection}-{scale}"


SUMMARY_FIGURES: Final = (
    SummaryFigure(
        "results-summary-sssp-time", TIME,
        ((r3_panel("DIJK-LST-LIN"), r3_panel("DIJK-LST-HEAP"), r3_panel("BF-LST")),
         (r3_panel("DIJK-MAT-LIN"), r3_panel("DIJK-MAT-HEAP"), r3_panel("BF-MAT"))),
        4.7,
        ("Dijkstra\nwybór liniowy", "Dijkstra\nwybór kopcowy", "Bellman-Ford"),
        ("lista sąsiedztwa", "macierz sąsiedztwa"),
    ),
    SummaryFigure(
        "results-summary-sssp-memory", MEMORY,
        ((r3_panel("DIJK-LST-LIN", identical=("DIJK-MAT-LIN",)),
          r3_panel("DIJK-LST-HEAP", identical=("DIJK-MAT-HEAP",)),
          r3_panel("BF-LST", identical=("BF-MAT",))),),
        2.9,
        ("Dijkstra\nwybór liniowy", "Dijkstra\nwybór kopcowy", "Bellman-Ford"),
        (LIST_AND_MATRIX,),
    ),
    SummaryFigure(
        "results-summary-spsp-time", TIME,
        tuple(
            tuple(r3_panel(astar_variant(representation, selection, scale))
                  for representation in ("LST", "MAT") for selection in ("LIN", "HEAP"))
            for scale in HEURISTIC_SCALES
        ),
        9.6,
        ("lista sąsiedztwa\nwybór liniowy", "lista sąsiedztwa\nwybór kopcowy",
         "macierz sąsiedztwa\nwybór liniowy", "macierz sąsiedztwa\nwybór kopcowy"),
        HEURISTIC_SCALES,
    ),
    SummaryFigure(
        "results-summary-spsp-memory", MEMORY,
        (
            (r3_panel(
                astar_variant("LST", "LIN", "H000"),
                "wybór liniowy, każda skala\nlista i macierz sąsiedztwa",
                tuple(astar_variant(representation, "LIN", scale)
                      for representation in ("LST", "MAT") for scale in HEURISTIC_SCALES
                      if (representation, scale) != ("LST", "H000")),
            ),
             *(r3_panel(astar_variant("LST", "HEAP", scale),
                        f"wybór kopcowy, {scale}\nlista i macierz sąsiedztwa",
                        (astar_variant("MAT", "HEAP", scale),))
               for scale in HEURISTIC_SCALES[:2])),
            tuple(r3_panel(astar_variant("LST", "HEAP", scale),
                           f"wybór kopcowy, {scale}\nlista i macierz sąsiedztwa",
                           (astar_variant("MAT", "HEAP", scale),))
                  for scale in HEURISTIC_SCALES[2:]),
        ),
        4.9,
    ),
    SummaryFigure(
        "results-summary-apsp-time", TIME,
        ((r3_panel("FW-MAT", "Floyd-Warshall\nmacierz sąsiedztwa"),),),
        3.1, width=4.4,
    ),
    SummaryFigure(
        "results-summary-apsp-memory", MEMORY,
        ((r3_panel("FW-MAT", "Floyd-Warshall\nmacierz sąsiedztwa"),),),
        3.1, width=4.4,
    ),
    SummaryFigure(
        "results-rq2-time-map", TIME,
        ((SummaryPanel(RESEARCH_QUESTION_TWO, DIJKSTRA,
                       "Wielokrotna Dijkstra, lista sąsiedztwa, wybór kopcowy"),),
         (SummaryPanel(RESEARCH_QUESTION_TWO, FLOYD_WARSHALL,
                       "Floyd-Warshall, macierz sąsiedztwa"),)),
        4.8, densities=DENSITIES_RQ2,
    ),
    SummaryFigure(
        "results-rq2-memory-map", MEMORY,
        ((SummaryPanel(RESEARCH_QUESTION_TWO, DIJKSTRA,
                       "Wielokrotna Dijkstra, lista sąsiedztwa, wybór kopcowy"),),
         (SummaryPanel(RESEARCH_QUESTION_TWO, FLOYD_WARSHALL,
                       "Floyd-Warshall, macierz sąsiedztwa"),)),
        4.8, densities=DENSITIES_RQ2,
    ),
)
SUMMARY_DARK_TEXT_THRESHOLD: Final = 0.62
SUMMARY_FONT: Final = 6.4
SUMMARY_TITLE_FONT: Final = 7.2
SUMMARY_SMALL_FONT: Final = 5.7
SUMMARY_LONG_LABEL_LENGTH: Final = 6
REPRESENTATION_COLOR_SATURATION: Final = 2.0  # log2(4)
APSP_COLOR_SATURATION: Final = 1.0  # log2(2)
REPRESENTATION_COLORS: Final = LinearSegmentedColormap.from_list(
    "representation", ("#28649A", "#FFFFFF", "#B65018"),
)


def read_csv(path: Path) -> list[dict[str, str]]:
    """Read one of the small, validated CSV files produced by the analysis."""
    with path.open(newline="", encoding="utf-8") as source:
        return list(csv.DictReader(source))


def read_aggregates() -> dict[tuple[str, int, float, str, str], float]:
    """Index median metrics by suite, size, density, variant and metric name."""
    result: dict[tuple[str, int, float, str, str], float] = {}
    for row in read_csv(DATA_DIRECTORY / "aggregates.csv"):
        if int(row["instance_count"]) != SAMPLE_SIZE:
            raise ValueError("A figure input does not cover all 200 instances")
        key = (
            row["suite"], int(row["vertex_count"]), float(row["density"]),
            row["variant"], row["metric"],
        )
        result[key] = float(row["median"])
    return result


def read_report_three_times() -> dict[tuple[int, float, str], float]:
    """Read the frozen Report 3 timing medians for all 200 tasks."""
    result: dict[tuple[int, float, str], float] = {}
    for row in read_csv(REPORT_THREE_AGGREGATES):
        if row["campaign"] != "performance" or row["cohort"] != "all":
            continue
        if row["metric"] != "value" or int(row["count"]) != 200:
            continue
        key = (int(row["vertex_count"]), float(row["density"]), row["algorithm_id"])
        result[key] = float(row["median"])
    return result


def read_time_ratios() -> dict[tuple[str, int, float, str, str], float]:
    """Index paired timing ratios, retaining their numerator and denominator."""
    result: dict[tuple[str, int, float, str, str], float] = {}
    for row in read_csv(DATA_DIRECTORY / "paired-comparisons.csv"):
        if row["metric"] != "time_ns" or int(row["instance_count"]) != 200:
            continue
        key = (
            row["suite"], int(row["vertex_count"]), float(row["density"]),
            row["numerator_variant"], row["denominator_variant"],
        )
        result[key] = float(row["median_ratio"])
    return result


def draw_line(axis: Axes, x: list[float], y: list[float], style: LineStyle) -> None:
    """Use the same line encoding in every panel and in the shared legend."""
    axis.plot(
        x, y, label=style.label, color=style.color, marker=style.marker,
        linestyle=style.linestyle, linewidth=1.5, markersize=4.5,
        markeredgecolor="white", markeredgewidth=0.4,
    )


def percent_tick(value: float, _: int) -> str:
    """Format a numeric fraction as a Polish percentage tick."""
    return f"{value:.0%}".replace(".", ",")


def decimal_tick(value: float, _: int) -> str:
    """Use a decimal comma in ratio tick labels."""
    return f"{value:g}".replace(".", ",")


def save_figure(figure: Figure, name: str, previews: Path | None) -> None:
    """Save a report-quality vector figure and an optional inspection image."""
    FIGURE_DIRECTORY.mkdir(exist_ok=True)
    figure.savefig(
        FIGURE_DIRECTORY / f"{name}.pdf",
        bbox_inches="tight",
        metadata={"Creator": "Report 4 analysis", "CreationDate": None, "ModDate": None},
    )
    if previews is not None:
        previews.mkdir(parents=True, exist_ok=True)
        figure.savefig(previews / f"{name}.png", dpi=180, bbox_inches="tight")
    plt.close(figure)


@dataclass(frozen=True)
class ArcOrderFigure:
    """One PB1 measure drawn as five variant-by-density maps, one per graph size."""

    name: str
    variants: tuple[tuple[str, str], ...]
    colors: LinearSegmentedColormap | str
    normalization: Normalize
    colorbar_label: str
    diverging: bool = True
    colorbar_ticks: tuple[tuple[float, str], ...] = ()
    scale_ends: tuple[str, str] = ()


ARC_ORDER_CANDIDATES: Final = tuple(
    (variant, label) for variant, label in ARC_ORDERS if variant != REFERENCE_VARIANT
)
# LST runs the same relaxations as SRC, so its pass counts always tie with SRC.
ARC_ORDER_REORDERINGS: Final = tuple(
    (variant, label) for variant, label in ARC_ORDER_CANDIDATES if variant != "RQ1-BF-LST"
)
ARC_ORDER_SEQUENTIAL_DARK_THRESHOLD: Final = 0.6
ARC_ORDER_FIGURE_WIDTH: Final = 7.4
ARC_ORDER_FIGURE_HEIGHT: Final = 3.6
ARC_ORDER_FONT: Final = 5.6
ARC_ORDER_BALANCE_FONT: Final = 5.0
ARC_ORDER_DARK_TEXT_THRESHOLD: Final = 0.25
MISSING_CELL_COLOR: Final = "#D9D9D9"
UPDATE_RATIO_SATURATION: Final = 2.0  # log2(4)


def read_iteration_outcomes() -> dict[tuple[int, float, str], tuple[int, int, int]]:
    """Index per-instance iteration comparisons with SRC: fewer, equal and more."""
    result: dict[tuple[int, float, str], tuple[int, int, int]] = {}
    for row in read_csv(DATA_DIRECTORY / "rq1-iteration-outcomes.csv"):
        counts = (int(row["fewer_than_source"]), int(row["equal_to_source"]),
                  int(row["more_than_source"]))
        if sum(counts) != SAMPLE_SIZE:
            raise ValueError("An iteration outcome does not cover all 200 instances")
        result[(int(row["vertex_count"]), float(row["density"]),
                row["candidate_variant"])] = counts
    return result


def draw_arc_order_figure(
    spec: ArcOrderFigure,
    color_values: dict[int, list[list[float]]],
    labels: dict[int, list[list[str]]],
    previews: Path | None,
) -> None:
    """Draw one PB1 measure for all sizes with a shared color scale and cell labels.

    Cells whose color value is NaN have no defined value and are drawn in grey.
    """
    figure, axes = plt.subplots(
        1, len(VERTEX_COUNTS), figsize=(ARC_ORDER_FIGURE_WIDTH, ARC_ORDER_FIGURE_HEIGHT),
        sharey=True, layout="constrained",
    )
    colormap = plt.get_cmap(spec.colors).copy()
    colormap.set_bad(MISSING_CELL_COLOR)
    for axis, vertex_count in zip(axes, VERTEX_COUNTS):
        values = color_values[vertex_count]
        axis.imshow(values, cmap=colormap, norm=spec.normalization, aspect="auto")
        axis.set_title(f"{vertex_count} wierzchołków", fontsize=SUMMARY_TITLE_FONT)
        axis.set_xticks(range(len(DENSITIES_RQ1)),
                        [f"{density * 100:g}" for density in DENSITIES_RQ1])
        axis.set_yticks(range(len(spec.variants)), [label for _, label in spec.variants])
        axis.tick_params(axis="both", labelsize=6.3)
        axis.set_xticks([index - 0.5 for index in range(1, len(DENSITIES_RQ1))], minor=True)
        axis.set_yticks([index - 0.5 for index in range(1, len(spec.variants))], minor=True)
        axis.grid(which="minor", color="white", linewidth=0.8)
        axis.tick_params(which="minor", length=0)
        axis.set_xlabel("Gęstość [%]", fontsize=7)
        for row_index, row in enumerate(values):
            for column_index, value in enumerate(row):
                label = labels[vertex_count][row_index][column_index]
                position = 0.5 if math.isnan(value) else spec.normalization(value)
                if spec.diverging:
                    dark_cell = (position < ARC_ORDER_DARK_TEXT_THRESHOLD
                                 or position > 1 - ARC_ORDER_DARK_TEXT_THRESHOLD)
                else:
                    dark_cell = position > ARC_ORDER_SEQUENTIAL_DARK_THRESHOLD
                axis.text(column_index, row_index, label, ha="center", va="center",
                          fontsize=ARC_ORDER_BALANCE_FONT if "\n" in label
                          else ARC_ORDER_FONT,
                          linespacing=0.95, color="white" if dark_cell else "#202020")
    colorbar = figure.colorbar(
        plt.cm.ScalarMappable(norm=spec.normalization, cmap=colormap),
        ax=list(axes), orientation="horizontal", shrink=0.55, aspect=45, pad=0.03,
    )
    colorbar.ax.tick_params(labelsize=6.5)
    if spec.colorbar_ticks:
        colorbar.set_ticks([position for position, _ in spec.colorbar_ticks],
                           labels=[label for _, label in spec.colorbar_ticks])
    else:
        colorbar.ax.xaxis.set_major_formatter(plt.FuncFormatter(decimal_tick))
    colorbar.set_label(spec.colorbar_label, fontsize=7.5)
    if spec.scale_ends:
        left_label, right_label = spec.scale_ends
        colorbar.ax.text(-0.01, 0.5, left_label, transform=colorbar.ax.transAxes,
                         ha="right", va="center", fontsize=6.5)
        colorbar.ax.text(1.01, 0.5, right_label, transform=colorbar.ax.transAxes,
                         ha="left", va="center", fontsize=6.5)
    save_figure(figure, spec.name, previews)


def ratio_label(value: float) -> str:
    """Format a ratio with two decimals and a decimal comma."""
    return f"{value:.2f}".replace(".", ",")


def plot_arc_orders(
    aggregates: dict[tuple[str, int, float, str, str], float],
    time_ratios: dict[tuple[str, int, float, str, str], float],
    outcomes: dict[tuple[int, float, str], tuple[int, int, int]],
    previews: Path | None,
) -> None:
    """Draw the four PB1 figures: passes, pass balance, time and distance updates."""
    def median(vertex_count: int, density: float, variant: str, metric: str) -> float:
        return aggregates[("rq1", vertex_count, density, variant, metric)]

    iterations = {
        vertex_count: [[median(vertex_count, density, variant, "iteration_count")
                        for density in DENSITIES_RQ1] for variant, _ in ARC_ORDERS]
        for vertex_count in VERTEX_COUNTS
    }
    largest_iteration_count = max(value for grid in iterations.values()
                                  for row in grid for value in row)
    draw_arc_order_figure(
        ArcOrderFigure(
            "results-rq1-iterations", ARC_ORDERS, "Oranges",
            Normalize(vmin=1, vmax=largest_iteration_count),
            "Mediana liczby przejść po łukach", diverging=False,
        ),
        iterations,
        {vertex_count: [[f"{value:g}".replace(".", ",") for value in row] for row in grid]
         for vertex_count, grid in iterations.items()},
        previews,
    )

    balance_values: dict[int, list[list[float]]] = {}
    balance_labels: dict[int, list[list[str]]] = {}
    for vertex_count in VERTEX_COUNTS:
        balance_values[vertex_count] = []
        balance_labels[vertex_count] = []
        for variant, _ in ARC_ORDER_REORDERINGS:
            value_row: list[float] = []
            label_row: list[str] = []
            for density in DENSITIES_RQ1:
                fewer, _, more = outcomes[(vertex_count, density, variant)]
                value_row.append(fewer - more)
                label_row.append(f"{fewer}\n{more}")
            balance_values[vertex_count].append(value_row)
            balance_labels[vertex_count].append(label_row)
    draw_arc_order_figure(
        ArcOrderFigure(
            "results-rq1-iteration-balance", ARC_ORDER_REORDERINGS,
            REPRESENTATION_COLORS.reversed(),
            TwoSlopeNorm(vmin=-SAMPLE_SIZE, vcenter=0, vmax=SAMPLE_SIZE),
            "Liczba grafów, na których wariant potrzebował mniej przejść niż kolejność "
            "odniesienia,\n"
            "pomniejszona o liczbę grafów, na których potrzebował ich więcej (z 200)",
            scale_ends=("częściej więcej\nprzejść", "częściej mniej\nprzejść"),
        ),
        balance_values, balance_labels, previews,
    )

    time_values = {
        vertex_count: [[time_ratios[("rq1", vertex_count, density, variant, REFERENCE_VARIANT)]
                        for density in DENSITIES_RQ1] for variant, _ in ARC_ORDER_CANDIDATES]
        for vertex_count in VERTEX_COUNTS
    }
    draw_arc_order_figure(
        ArcOrderFigure(
            "results-rq1-time-ratio", ARC_ORDER_CANDIDATES, REPRESENTATION_COLORS,
            TwoSlopeNorm(vmin=0.5, vcenter=1.0, vmax=1.5),
            "Mediana sparowanego ilorazu czasu: wariant / kolejność odniesienia",
            scale_ends=("wariant\nszybszy", "wariant\nwolniejszy"),
        ),
        time_values,
        {vertex_count: [[ratio_label(value) for value in row] for row in grid]
         for vertex_count, grid in time_values.items()},
        previews,
    )

    update_values: dict[int, list[list[float]]] = {}
    update_labels: dict[int, list[list[str]]] = {}
    for vertex_count in VERTEX_COUNTS:
        update_values[vertex_count] = []
        update_labels[vertex_count] = []
        for variant, _ in ARC_ORDER_REORDERINGS:
            value_row = []
            label_row = []
            for density in DENSITIES_RQ1:
                reference = median(vertex_count, density, REFERENCE_VARIANT, "update_count")
                if reference == 0:
                    value_row.append(math.nan)
                    label_row.append("–")
                    continue
                ratio = median(vertex_count, density, variant, "update_count") / reference
                value_row.append(math.log2(ratio))
                label_row.append(ratio_label(ratio))
            update_values[vertex_count].append(value_row)
            update_labels[vertex_count].append(label_row)
    update_figure = ArcOrderFigure(
        "results-rq1-update-ratio", ARC_ORDER_REORDERINGS, REPRESENTATION_COLORS,
        TwoSlopeNorm(vmin=-UPDATE_RATIO_SATURATION, vcenter=0, vmax=UPDATE_RATIO_SATURATION),
        "Iloraz median liczby aktualizacji odległości: wariant / kolejność odniesienia",
        colorbar_ticks=((-2, "0,25"), (-1, "0,5"), (0, "1"), (1, "2"), (2, "4")),
        scale_ends=("mniej\naktualizacji", "więcej\naktualizacji"),
    )
    draw_arc_order_figure(update_figure, update_values, update_labels, previews)


def plot_representation_map(
    report_three_times: dict[tuple[int, float, str], float],
    previews: Path | None,
) -> None:
    """Show matrix/list ratios of Report 3 medians on one saturated log color scale."""
    figure, axes = plt.subplots(3, 3, figsize=(7.4, 8.25))
    normalization = TwoSlopeNorm(
        vmin=-REPRESENTATION_COLOR_SATURATION,
        vcenter=0,
        vmax=REPRESENTATION_COLOR_SATURATION,
    )
    for index, (title, matrix, adjacency_list) in enumerate(REPRESENTATION_PAIRS):
        axis = axes.flat[index]
        ratios = [
            [report_three_times[(vertex_count, density, matrix)]
             / report_three_times[(vertex_count, density, adjacency_list)]
             for density in DENSITIES_RQ1]
            for vertex_count in VERTEX_COUNTS
        ]
        log_ratios = [
            [math.log2(ratio) for ratio in row] for row in ratios
        ]
        image = axis.imshow(
            log_ratios, cmap=REPRESENTATION_COLORS, norm=normalization, aspect="auto",
        )
        axis.set_title(title, fontsize=9)
        axis.set_xticks(range(len(DENSITIES_RQ1)),
                        [percent_tick(density, 0) for density in DENSITIES_RQ1])
        axis.tick_params(axis="x", labelsize=7)
        axis.set_yticks(range(len(VERTEX_COUNTS)), [str(count) for count in VERTEX_COUNTS])
        axis.set_xticks([index - 0.5 for index in range(1, len(DENSITIES_RQ1))], minor=True)
        axis.set_yticks([index - 0.5 for index in range(1, len(VERTEX_COUNTS))], minor=True)
        axis.grid(which="minor", color="white", linewidth=1)
        axis.tick_params(which="minor", length=0)
        axis.set_xlabel("Gęstość [%]")
        if index % 3 == 0:
            axis.set_ylabel("Wierzchołki")
        for row_index, row in enumerate(ratios):
            for column_index, ratio in enumerate(row):
                axis.text(
                    column_index, row_index, f"{ratio:.2f}".replace(".", ","),
                    ha="center", va="center", fontsize=7,
                    color="white" if abs(log_ratios[row_index][column_index]) > 1.15
                    else "#202020",
                )
    colorbar_axis = figure.add_axes((0.20, 0.14, 0.60, 0.025))
    colorbar = figure.colorbar(
        image, cax=colorbar_axis, orientation="horizontal", extend="both",
    )
    colorbar.set_ticks([-2, -1, 0, 1, 2], labels=["0,25", "0,5", "1", "2", "4"])
    colorbar.set_label("Iloraz median czasu: macierz / lista")
    figure.subplots_adjust(left=0.11, right=0.99, top=0.95, bottom=0.25,
                           hspace=0.68, wspace=0.3)
    save_figure(figure, "results-representation-map", previews)


def plot_representation_memory_map(previews: Path | None) -> None:
    """Compare analytic input-representation buffers in every campaign configuration."""
    cells: list[list[tuple[int, float, float, float]]] = []
    for vertex_count in VERTEX_COUNTS:
        row: list[tuple[int, float, float, float]] = []
        matrix_mb = 16 * vertex_count**2 / BYTES_PER_MEGABYTE
        for density in DENSITIES_RQ1:
            arc_count = math.ceil(density * vertex_count * (vertex_count - 1))
            list_mb = (24 * vertex_count + 24 * arc_count) / BYTES_PER_MEGABYTE
            row.append((arc_count, matrix_mb, list_mb, list_mb / matrix_mb))
        cells.append(row)

    normalization = TwoSlopeNorm(vmin=-6.0, vcenter=0.0, vmax=6.0)
    figure, axis = plt.subplots(figsize=(7.4, 5.6))
    log_ratios = [[math.log2(cell[3]) for cell in row] for row in cells]
    image = axis.imshow(
        log_ratios, cmap=REPRESENTATION_COLORS, norm=normalization, aspect="auto",
    )
    axis.set_xticks(
        range(len(DENSITIES_RQ1)),
        [percent_tick(density, 0) for density in DENSITIES_RQ1],
    )
    axis.set_yticks(range(len(VERTEX_COUNTS)), [str(count) for count in VERTEX_COUNTS])
    axis.set_xticks(
        [index - 0.5 for index in range(1, len(DENSITIES_RQ1))], minor=True,
    )
    axis.set_yticks(
        [index - 0.5 for index in range(1, len(VERTEX_COUNTS))], minor=True,
    )
    axis.grid(which="minor", color="white", linewidth=1)
    axis.tick_params(which="minor", length=0)
    axis.set_xlabel("Gęstość [%]")
    axis.set_ylabel("Liczba wierzchołków")

    def format_mb(value: float) -> str:
        """Format decimal megabytes without hiding small sparse-graph buffers."""
        decimals = 3 if value < 0.1 else 2
        return f"{value:.{decimals}f}".replace(".", ",")

    for row_index, row in enumerate(cells):
        for column_index, (arc_count, matrix_mb, list_mb, ratio) in enumerate(row):
            arcs_label = f"{arc_count:,}".replace(",", " ")
            text = (
                f"Łuki: {arcs_label}\n"
                f"Macierz: {format_mb(matrix_mb)} MB\n"
                f"Lista ≥ {format_mb(list_mb)} MB"
            )
            axis.text(
                column_index, row_index, text,
                ha="center", va="center", fontsize=6.8, linespacing=1.55,
                color="white" if ratio < 0.125 else "#202020",
            )

    colorbar = figure.colorbar(image, ax=axis, orientation="horizontal", pad=0.13, aspect=40)
    colorbar_ticks = [2.0**index for index in range(-6, 7, 2)]
    colorbar.set_ticks(
        [math.log2(value) for value in colorbar_ticks],
        labels=[decimal_tick(value, 0) for value in colorbar_ticks],
    )
    colorbar.set_label(
        "Dolne oszacowanie pamięci listy / pamięć macierzy\n"
        "< 1: mniejsze oszacowanie listy, > 1: mniejsza macierz"
    )
    figure.tight_layout()
    save_figure(figure, "results-representation-memory-map", previews)


@dataclass(frozen=True)
class PairedTiming:
    """Paired PB2 timing ratio Dijkstra/Floyd-Warshall for one configuration."""

    median: float
    lower_quartile: float
    upper_quartile: float
    dijkstra_wins: int


def read_apsp_paired_timings() -> dict[tuple[int, float], PairedTiming]:
    """Index the PB2 paired timing summaries by graph size and density."""
    result: dict[tuple[int, float], PairedTiming] = {}
    for row in read_csv(DATA_DIRECTORY / "paired-comparisons.csv"):
        if row["suite"] != "rq2" or row["metric"] != "time_ns":
            continue
        if row["numerator_variant"] != DIJKSTRA or row["denominator_variant"] != FLOYD_WARSHALL:
            continue
        if int(row["instance_count"]) != SAMPLE_SIZE:
            raise ValueError("A PB2 comparison does not cover all 200 instances")
        result[(int(row["vertex_count"]), float(row["density"]))] = PairedTiming(
            float(row["median_ratio"]), float(row["lower_quartile"]),
            float(row["upper_quartile"]), int(row["numerator_wins"]),
        )
    return result


def plot_apsp_advantage_map(previews: Path | None) -> None:
    """Map where repeated Dijkstra or Floyd-Warshall was faster in all PB2 configurations."""
    timings = read_apsp_paired_timings()
    normalization = TwoSlopeNorm(
        vmin=-APSP_COLOR_SATURATION, vcenter=0.0, vmax=APSP_COLOR_SATURATION,
    )
    log_ratios = [
        [math.log2(timings[(vertex_count, density)].median) for density in DENSITIES_RQ2]
        for vertex_count in VERTEX_COUNTS
    ]
    figure, axis = plt.subplots(figsize=(7.4, 3.2))
    image = axis.imshow(
        log_ratios, cmap=REPRESENTATION_COLORS, norm=normalization, aspect="auto",
    )
    axis.set_xticks(
        range(len(DENSITIES_RQ2)), [percent_tick(density, 0) for density in DENSITIES_RQ2],
    )
    axis.set_yticks(range(len(VERTEX_COUNTS)), [str(count) for count in VERTEX_COUNTS])
    axis.set_xticks([index - 0.5 for index in range(1, len(DENSITIES_RQ2))], minor=True)
    axis.set_yticks([index - 0.5 for index in range(1, len(VERTEX_COUNTS))], minor=True)
    axis.grid(which="minor", color="white", linewidth=1)
    axis.tick_params(which="minor", length=0)
    axis.set_xlabel("Gęstość [%]")
    axis.set_ylabel("Liczba wierzchołków")
    for row_index, vertex_count in enumerate(VERTEX_COUNTS):
        for column_index, density in enumerate(DENSITIES_RQ2):
            timing = timings[(vertex_count, density)]
            axis.text(
                column_index, row_index,
                f"{timing.median:.2f}".replace(".", ",")
                + f"\n{timing.dijkstra_wins}/{SAMPLE_SIZE}",
                ha="center", va="center", fontsize=6.4, linespacing=1.4,
                color="white" if abs(log_ratios[row_index][column_index]) > 0.7
                else "#202020",
            )
            if timing.lower_quartile < 1.0 < timing.upper_quartile:
                axis.add_patch(plt.Rectangle(
                    (column_index - 0.46, row_index - 0.44), 0.92, 0.88,
                    fill=False, edgecolor="#202020", linewidth=1.3,
                ))
    colorbar = figure.colorbar(
        image, ax=axis, orientation="horizontal", extend="both", pad=0.2, aspect=40,
    )
    colorbar.set_ticks([-1.0, 0.0, 1.0], labels=["0,5", "1", "2"])
    colorbar.set_label(
        "Mediana sparowanego ilorazu czasu Dijkstra / Floyd-Warshall\n"
        "< 1: szybsza Dijkstra, > 1: szybszy Floyd-Warshall; "
        "obwódka: bliski remis (51–149/200)"
    )
    save_figure(figure, "results-rq2-advantage-map", previews)


def format_density_axes(axis: Axes) -> None:
    """Share the density scale, tick format and grid between both PB2 panels."""
    axis.yaxis.set_major_formatter(plt.FuncFormatter(decimal_tick))
    axis.yaxis.set_minor_formatter(plt.NullFormatter())
    axis.set_xlim(-2, 102)
    axis.set_xticks(range(0, 101, 20))
    axis.set_xlabel("Gęstość grafu [%]")
    axis.grid(axis="y", color="#D9D9D9", linewidth=0.6)
    axis.set_axisbelow(True)


def draw_apsp_ratio_panel(
    axis: Axes, time_ratios: dict[tuple[str, int, float, str, str], float],
) -> None:
    """Show how the PB2 timing relationship depends on both size and density."""
    lower_limit, upper_limit = APSP_RATIO_LIMITS
    for vertex_count, style in zip(VERTEX_COUNTS, SIZE_STYLES, strict=True):
        ratios = [
            time_ratios[("rq2", vertex_count, density, DIJKSTRA, FLOYD_WARSHALL)]
            for density in DENSITIES_RQ2
        ]
        draw_line(axis, [density * 100 for density in DENSITIES_RQ2], ratios, style)
    axis.axhline(1.0, color="#555555", linestyle=":", linewidth=1.0)
    axis.axhspan(lower_limit, 1.0, color="#0072B2", alpha=0.035)
    axis.axhspan(1.0, upper_limit, color="#D55E00", alpha=0.035)
    axis.set_yscale("log", base=2)
    axis.set_ylim(lower_limit, upper_limit)
    axis.set_yticks([0.2, 0.25, 0.5, 1.0, 1.5])
    format_density_axes(axis)
    axis.set_title("a) iloraz czasów, pięć rozmiarów", loc="left", fontsize=9)
    axis.set_ylabel("Mediana ilorazu czasu\nDijkstra / Floyd-Warshall")
    axis.text(
        0.97, 0.04, "poniżej 1: Dijkstra szybsza",
        transform=axis.transAxes, fontsize=7.5, color="#005A8D", ha="right",
    )
    axis.text(
        0.03, 0.965, "powyżej 1: Floyd-Warshall szybszy",
        transform=axis.transAxes, fontsize=7.5, color="#9B4300", va="top",
    )


def draw_apsp_time_panel(
    axis: Axes, aggregates: dict[tuple[str, int, float, str, str], float],
) -> None:
    """Show the absolute PB2 times that explain why the ratio grows with density."""
    for variant, style in ALGORITHM_STYLES.items():
        milliseconds = [
            aggregates[("rq2", APSP_TIME_PANEL_SIZE, density, variant, "time_ns")]
            / NANOSECONDS_PER_MILLISECOND
            for density in DENSITIES_RQ2
        ]
        draw_line(axis, [density * 100 for density in DENSITIES_RQ2], milliseconds, style)
    axis.set_yscale("log")
    axis.set_yticks([10, 30, 100])
    format_density_axes(axis)
    axis.set_title(f"b) {APSP_TIME_PANEL_SIZE} wierzchołków", loc="left", fontsize=9)
    axis.set_ylabel("Mediana czasu [ms], skala log.")


def plot_apsp_ratios_and_times(
    aggregates: dict[tuple[str, int, float, str, str], float],
    time_ratios: dict[tuple[str, int, float, str, str], float],
    previews: Path | None,
) -> None:
    """Place the PB2 timing ratios next to the absolute times of the largest graphs."""
    figure, (ratio_axis, time_axis) = plt.subplots(
        1, 2, figsize=(7.4, 3.9), gridspec_kw={"width_ratios": (1.45, 1.0)},
    )
    draw_apsp_ratio_panel(ratio_axis, time_ratios)
    draw_apsp_time_panel(time_axis, aggregates)
    figure.tight_layout(rect=(0, 0.13, 1, 1), w_pad=0.8)
    for axis, title in ((ratio_axis, "Liczba wierzchołków"), (time_axis, "Algorytm")):
        handles, labels = axis.get_legend_handles_labels()
        position = axis.get_position()
        figure.legend(
            handles, labels, title=title, loc="upper center", ncol=len(labels),
            frameon=False, fontsize=8, title_fontsize=8,
            columnspacing=1.0, handlelength=1.9, handletextpad=0.4,
            bbox_to_anchor=((position.x0 + position.x1) / 2, 0.135),
        )
    save_figure(figure, "results-rq2-time-ratio", previews)


def read_report_three_summary() -> dict[tuple[str, int, float, str], float]:
    """Read Report 3 medians in the cohort used by the summary figures.

    A* uses tasks with a reachable target, the other algorithms all tasks.
    """
    result: dict[tuple[str, int, float, str], float] = {}
    for row in read_csv(REPORT_THREE_AGGREGATES):
        if row["metric"] != "value":
            continue
        cohort = "reachable" if row["algorithm_id"].startswith("AST-") else "all"
        if row["cohort"] != cohort:
            continue
        key = (
            row["campaign"], int(row["vertex_count"]), float(row["density"]),
            row["algorithm_id"],
        )
        result[key] = float(row["median"])
    return result


def format_summary_value(value: float) -> str:
    """Show about three significant digits with a Polish decimal comma."""
    if value < 10:
        text = f"{value:.2f}"
    elif value < 100:
        text = f"{value:.1f}"
    else:
        text = f"{value:.0f}"
    return text.replace(".", ",")


def raw_median(
    source: str,
    variant: str,
    metric: SummaryMetric,
    vertex_count: int,
    density: float,
    report_three: dict[tuple[str, int, float, str], float],
    aggregates: dict[tuple[str, int, float, str, str], float],
) -> float:
    """Return one stored median, before unit conversion, from either campaign."""
    if source == REPORT_THREE:
        return report_three[(metric.report_three_campaign, vertex_count, density, variant)]
    return aggregates[(source, vertex_count, density, variant, metric.research_question_metric)]


def summary_grid(
    panel: SummaryPanel,
    metric: SummaryMetric,
    densities: tuple[float, ...],
    report_three: dict[tuple[str, int, float, str], float],
    aggregates: dict[tuple[str, int, float, str, str], float],
) -> list[list[float]]:
    """Build one size-by-density grid and verify the variants it stands for."""
    grid: list[list[float]] = []
    for vertex_count in VERTEX_COUNTS:
        row: list[float] = []
        for density in densities:
            value = raw_median(panel.source, panel.variant, metric, vertex_count, density,
                               report_three, aggregates)
            for source, variant in panel.identical_to:
                other = raw_median(source, variant, metric, vertex_count, density,
                                   report_three, aggregates)
                if other != value:
                    raise ValueError(
                        f"{variant} differs from {panel.variant} at {vertex_count}, {density}"
                    )
            row.append(value / metric.divisor)
        grid.append(row)
    return grid


def draw_summary_panel(
    axis: Axes,
    grid: list[list[float]],
    densities: tuple[float, ...],
    normalization: LogNorm,
) -> None:
    """Draw one map with its median values written into the cells."""
    axis.imshow(grid, cmap=plt.get_cmap("YlGnBu"), norm=normalization, aspect="auto")
    axis.set_xticks(range(len(densities)),
                    [f"{density * 100:g}" for density in densities])
    axis.set_yticks(range(len(VERTEX_COUNTS)), [str(count) for count in VERTEX_COUNTS])
    axis.tick_params(axis="both", labelsize=6.5)
    axis.set_xticks([position - 0.5 for position in range(1, len(densities))], minor=True)
    axis.set_yticks([position - 0.5 for position in range(1, len(VERTEX_COUNTS))], minor=True)
    axis.grid(which="minor", color="white", linewidth=1)
    axis.tick_params(which="minor", length=0)
    for row_index, row in enumerate(grid):
        for column_index, value in enumerate(row):
            label = format_summary_value(value)
            axis.text(
                column_index, row_index, label, ha="center", va="center",
                fontsize=SUMMARY_SMALL_FONT if len(label) >= SUMMARY_LONG_LABEL_LENGTH
                else SUMMARY_FONT,
                color="white" if normalization(value) > SUMMARY_DARK_TEXT_THRESHOLD
                else "#202020",
            )


def plot_summary(
    figure_spec: SummaryFigure,
    report_three: dict[tuple[str, int, float, str], float],
    aggregates: dict[tuple[str, int, float, str, str], float],
    previews: Path | None,
) -> None:
    """Draw one problem class and one metric with its own logarithmic color scale."""
    rows = figure_spec.panels
    column_count = max(len(row) for row in rows)
    grids = {
        (row_index, column_index): summary_grid(panel, figure_spec.metric,
                                                figure_spec.densities,
                                                report_three, aggregates)
        for row_index, row in enumerate(rows)
        for column_index, panel in enumerate(row) if panel is not None
    }
    all_values = [value for grid in grids.values() for row in grid for value in row]
    normalization = LogNorm(vmin=min(all_values), vmax=max(all_values))
    figure, axes = plt.subplots(
        len(rows), column_count, figsize=(figure_spec.width, figure_spec.height),
        squeeze=False, layout="constrained",
    )
    used_axes: list[Axes] = []
    for row_index, row in enumerate(rows):
        for column_index in range(column_count):
            axis = axes[row_index][column_index]
            panel = row[column_index] if column_index < len(row) else None
            if panel is None:
                axis.set_axis_off()
                continue
            used_axes.append(axis)
            draw_summary_panel(axis, grids[(row_index, column_index)], figure_spec.densities,
                               normalization)
            title = panel.title
            if not title and row_index == 0 and figure_spec.column_titles:
                title = figure_spec.column_titles[column_index]
            if title:
                axis.set_title(title, fontsize=SUMMARY_TITLE_FONT)
            if column_index == 0:
                label = "Wierzchołki"
                if figure_spec.row_titles:
                    label = f"{figure_spec.row_titles[row_index]}\n{label}"
                axis.set_ylabel(label, fontsize=7.5)
            if row_index == len(rows) - 1:
                axis.set_xlabel("Gęstość [%]", fontsize=7.5)
    colorbar = figure.colorbar(
        plt.cm.ScalarMappable(norm=normalization, cmap=plt.get_cmap("YlGnBu")),
        ax=used_axes, orientation="horizontal", shrink=0.6, aspect=45, pad=0.02,
    )
    colorbar.ax.tick_params(labelsize=7)
    colorbar.ax.xaxis.set_major_formatter(plt.FuncFormatter(decimal_tick))
    colorbar.set_label(figure_spec.metric.colorbar_label, fontsize=8)
    save_figure(figure, figure_spec.name, previews)


EFFECT_COLORS: Final = (
    "#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#000000",
)
EFFECT_MARKERS: Final = ("o", "s", "^", "D", "v", "P", "X")
SIZE_RATIO_COLUMNS: Final = 3
SSSP_REFERENCE: Final = "DIJK-LST-HEAP"
SSSP_COMPARED: Final = (
    ("DIJK-LST-LIN", "Dijkstra, lista, wybór liniowy"),
    ("DIJK-MAT-LIN", "Dijkstra, macierz, wybór liniowy"),
    ("DIJK-MAT-HEAP", "Dijkstra, macierz, wybór kopcowy"),
    ("BF-LST", "Bellman-Ford, lista"),
    ("BF-MAT", "Bellman-Ford, macierz"),
)
SPSP_REFERENCE: Final = "AST-LST-HEAP-H100"
SPSP_COMPARED: Final = (
    ("AST-LST-LIN-H100", "A* H100, lista, wybór liniowy"),
    ("AST-MAT-LIN-H100", "A* H100, macierz, wybór liniowy"),
    ("AST-MAT-HEAP-H100", "A* H100, macierz, wybór kopcowy"),
    ("AST-LST-HEAP-H000", "A* H000, lista, wybór kopcowy"),
)
SIZE_RATIO_FIGURES: Final = (
    ("results-effects-size-sssp", SSSP_REFERENCE, SSSP_COMPARED,
     "Czas / czas Dijkstry\n(lista, wybór kopcowy)"),
    ("results-effects-size-spsp", SPSP_REFERENCE, SPSP_COMPARED,
     "Czas / czas A* H100\n(lista, wybór kopcowy)"),
)
DENSITY_COLOR_MAP: Final = "viridis"
DENSITY_COLOR_SPAN: Final = 0.9
MEMORY_PER_VERTEX_LIMIT: Final = 115.0
MEMORY_DENSITY_INDEPENDENT: Final = (
    ("DIJK-LST-LIN", "Dijkstra, wybór liniowy"),
    ("AST-LST-LIN-H100", "A*, wybór liniowy, każda skala"),
    ("BF-LST", "Bellman-Ford"),
)
MEMORY_HEAP_PANELS: Final = (
    ("b) Dijkstra, wybór kopcowy", "DIJK-LST-HEAP"),
    ("c) A*, wybór kopcowy, H000", "AST-LST-HEAP-H000"),
    ("d) A*, wybór kopcowy, H100", "AST-LST-HEAP-H100"),
)
DENSITY_PROFILE_SIZES: Final = (250, 500)
DENSITY_PROFILE_PANELS: Final = (
    ("lista sąsiedztwa", (
        ("DIJK-LST-LIN", "Dijkstra, wybór liniowy"),
        ("DIJK-LST-HEAP", "Dijkstra, wybór kopcowy"),
        ("BF-LST", "Bellman-Ford"),
        ("AST-LST-HEAP-H100", "A* H100, wybór kopcowy"),
    )),
    ("macierz sąsiedztwa", (
        ("DIJK-MAT-LIN", "Dijkstra, wybór liniowy"),
        ("DIJK-MAT-HEAP", "Dijkstra, wybór kopcowy"),
        ("BF-MAT", "Bellman-Ford"),
        ("AST-MAT-LIN-H000", "A* H000, wybór liniowy"),
        ("FW-MAT", "Floyd-Warshall"),
    )),
)
REACHABILITY_VARIANT_PREFIX: Final = "AST-"
REACHABILITY_DEGREE_LIMITS: Final = (0.2, 60.0)
PERCENT: Final = 100.0


def effect_style(index: int, label: str, linestyle: str = "-") -> LineStyle:
    """Give the n-th variant of an effect figure a color-blind-safe style."""
    return LineStyle(label, EFFECT_COLORS[index], EFFECT_MARKERS[index], linestyle)


def format_size_axis(axis: Axes) -> None:
    """Use a logarithmic size axis labelled with the measured sizes only."""
    axis.set_xscale("log")
    axis.set_xticks(VERTEX_COUNTS, [str(count) for count in VERTEX_COUNTS])
    axis.minorticks_off()
    axis.set_xlabel("Liczba wierzchołków, skala log.")
    axis.grid(color="#D9D9D9", linewidth=0.6)
    axis.set_axisbelow(True)


def plot_size_ratio_figure(
    name: str,
    reference: str,
    compared: tuple[tuple[str, str], ...],
    ylabel: str,
    report_three: dict[tuple[str, int, float, str], float],
    previews: Path | None,
) -> None:
    """Show, for every density, how far each variant is from one reference variant.

    One figure covers one problem class, so variants solving different tasks are
    never compared. Each panel is one of the six densities of the campaign.
    """
    row_count = math.ceil(len(DENSITIES_RQ1) / SIZE_RATIO_COLUMNS)
    figure, axes = plt.subplots(row_count, SIZE_RATIO_COLUMNS, figsize=(7.4, 5.6),
                                sharey=True, layout="constrained")
    for panel_index, (axis, density) in enumerate(zip(axes.flat, DENSITIES_RQ1, strict=True)):
        for index, (variant, label) in enumerate(compared):
            ratios = [
                report_three[("performance", count, density, variant)]
                / report_three[("performance", count, density, reference)]
                for count in VERTEX_COUNTS
            ]
            draw_line(axis, list(VERTEX_COUNTS), ratios, effect_style(index, label))
        axis.axhline(1.0, color="#555555", linestyle=":", linewidth=1.0)
        axis.set_yscale("log", base=2)
        axis.yaxis.set_major_formatter(plt.FuncFormatter(decimal_tick))
        format_size_axis(axis)
        axis.set_title(f"gęstość {percent_tick(density, 0)}", fontsize=9)
        if panel_index % SIZE_RATIO_COLUMNS == 0:
            axis.set_ylabel(ylabel)
    handles, labels = axes.flat[0].get_legend_handles_labels()
    figure.legend(handles, labels, fontsize=7.5, loc="outside lower center",
                  ncol=SIZE_RATIO_COLUMNS, frameon=False)
    save_figure(figure, name, previews)


def density_colors() -> list[tuple[float, float, float, float]]:
    """Return one sequential color per campaign density, light colors excluded."""
    color_map = plt.get_cmap(DENSITY_COLOR_MAP)
    last = len(DENSITIES_RQ1) - 1
    return [color_map(DENSITY_COLOR_SPAN * index / last) for index in range(last + 1)]


def plot_memory_per_vertex(
    report_three: dict[tuple[str, int, float, str], float],
    previews: Path | None,
) -> None:
    """Divide peak auxiliary and result memory by the number of vertices or pairs.

    Every density of the campaign is drawn. Variants whose memory does not
    depend on density share one panel, where their density lines coincide.
    """
    figure, axes = plt.subplots(2, 3, figsize=(7.4, 5.6), layout="constrained")
    flat_axis = axes[0][0]
    for index, (variant, label) in enumerate(MEMORY_DENSITY_INDEPENDENT):
        for density in DENSITIES_RQ1:
            per_vertex = [report_three[("memory", count, density, variant)] / count
                          for count in VERTEX_COUNTS]
            style = effect_style(index, label if density == DENSITIES_RQ1[0] else "_nolegend_")
            draw_line(flat_axis, list(VERTEX_COUNTS), per_vertex, style)
    flat_axis.set_title("a) bez kopca", fontsize=9, loc="left")
    flat_axis.legend(fontsize=6.5, loc="upper left", frameon=True, framealpha=0.9)
    heap_axes = (axes[0][1], axes[0][2], axes[1][0])
    for axis, (title, variant) in zip(heap_axes, MEMORY_HEAP_PANELS, strict=True):
        for density, color in zip(DENSITIES_RQ1, density_colors(), strict=True):
            per_vertex = [report_three[("memory", count, density, variant)] / count
                          for count in VERTEX_COUNTS]
            axis.plot(VERTEX_COUNTS, per_vertex, color=color, marker="o", markersize=3.5,
                      linewidth=1.4, label=f"gęstość {percent_tick(density, 0)}")
        axis.set_title(title, fontsize=9, loc="left")
    for axis in (flat_axis, *heap_axes):
        format_size_axis(axis)
        axis.set_ylim(0, MEMORY_PER_VERTEX_LIMIT)
        axis.set_ylabel("Pamięć na wierzchołek [B]")
    floyd_axis = axes[1][1]
    for density in DENSITIES_RQ1:
        per_pair = [report_three[("memory", count, density, "FW-MAT")] / count**2
                    for count in VERTEX_COUNTS]
        draw_line(floyd_axis, list(VERTEX_COUNTS), per_pair, effect_style(0, "_nolegend_"))
    format_size_axis(floyd_axis)
    floyd_axis.set_ylim(0, None)
    floyd_axis.set_title("e) Floyd-Warshall", fontsize=9, loc="left")
    floyd_axis.set_ylabel("Pamięć na parę wierzchołków [B]")
    legend_axis = axes[1][2]
    legend_axis.set_axis_off()
    handles, labels = heap_axes[0].get_legend_handles_labels()
    legend_axis.legend(handles, labels, title="Panele b, c i d", fontsize=8,
                       title_fontsize=8, loc="center", frameon=False)
    save_figure(figure, "results-effects-memory", previews)


def plot_density_profile(
    report_three: dict[tuple[str, int, float, str], float],
    previews: Path | None,
) -> None:
    """Show time at each density relative to the complete graph of the same size.

    Only the two largest sizes are drawn, because in smaller graphs the density
    effect is mixed with the share of vertices reachable from the source.
    """
    figure, axes = plt.subplots(len(DENSITY_PROFILE_SIZES), len(DENSITY_PROFILE_PANELS),
                                figsize=(7.4, 6.4), sharey=True, layout="constrained")
    complete = DENSITIES_RQ1[-1]
    panel_letters = iter("abcd")
    for row_index, vertex_count in enumerate(DENSITY_PROFILE_SIZES):
        for column_index, (title, variants) in enumerate(DENSITY_PROFILE_PANELS):
            axis = axes[row_index][column_index]
            for index, (variant, label) in enumerate(variants):
                reference = report_three[("performance", vertex_count, complete, variant)]
                relative = [
                    report_three[("performance", vertex_count, density, variant)] / reference
                    for density in DENSITIES_RQ1
                ]
                draw_line(axis, [density * PERCENT for density in DENSITIES_RQ1], relative,
                          effect_style(index, label))
            axis.axhline(1.0, color="#555555", linestyle=":", linewidth=1.0)
            axis.set_yscale("log", base=2)
            axis.set_yticks([0.03125, 0.125, 0.5, 1.0, 2.0, 4.0])
            axis.yaxis.set_major_formatter(plt.FuncFormatter(decimal_tick))
            axis.set_xlim(-2, 102)
            axis.set_xticks([density * PERCENT for density in DENSITIES_RQ1])
            axis.set_xlabel("Gęstość grafu [%]")
            axis.set_title(f"{next(panel_letters)}) {title}, {vertex_count} wierzchołków",
                           fontsize=9, loc="left")
            axis.grid(color="#D9D9D9", linewidth=0.6)
            axis.set_axisbelow(True)
            if column_index == 0:
                axis.set_ylabel("Czas / czas przy gęstości 100%")
            if row_index == len(DENSITY_PROFILE_SIZES) - 1:
                axis.legend(fontsize=6.5, loc="lower right", frameon=True, framealpha=0.9)
    save_figure(figure, "results-effects-density", previews)


def read_reachable_task_counts() -> dict[tuple[int, float], int]:
    """Count tasks with a reachable target per configuration, checked across A* variants."""
    result: dict[tuple[int, float], int] = {}
    for row in read_csv(REPORT_THREE_AGGREGATES):
        if (row["campaign"] != "performance" or row["metric"] != "value"
                or row["cohort"] != "reachable"
                or not row["algorithm_id"].startswith(REACHABILITY_VARIANT_PREFIX)):
            continue
        key = (int(row["vertex_count"]), float(row["density"]))
        count = int(row["count"])
        if result.setdefault(key, count) != count:
            raise ValueError(f"A* variants disagree on reachable tasks at {key}")
    for vertex_count in VERTEX_COUNTS:
        for density in DENSITIES_RQ1:
            result.setdefault((vertex_count, density), 0)
    return result


def average_out_degree(vertex_count: int, density: float) -> float:
    """Return arcs per vertex for the generator's arc count ceil(density n (n - 1))."""
    return math.ceil(density * vertex_count * (vertex_count - 1)) / vertex_count


def plot_reachability(previews: Path | None) -> None:
    """Relate the share of reachable targets to the average number of outgoing arcs."""
    counts = read_reachable_task_counts()
    figure, axis = plt.subplots(figsize=(7.4, 3.4))
    for vertex_count, style in zip(VERTEX_COUNTS, SIZE_STYLES, strict=True):
        degrees = [average_out_degree(vertex_count, density) for density in DENSITIES_RQ1]
        shares = [counts[(vertex_count, density)] / SAMPLE_SIZE * PERCENT
                  for density in DENSITIES_RQ1]
        draw_line(axis, degrees, shares, style)
    axis.set_xscale("log")
    axis.set_xlim(REACHABILITY_DEGREE_LIMITS)
    axis.set_xticks([0.25, 0.5, 1, 2.5, 5, 10, 25, 50])
    axis.xaxis.set_major_formatter(plt.FuncFormatter(decimal_tick))
    axis.minorticks_off()
    axis.set_xlabel("Średnia liczba łuków wychodzących z wierzchołka, skala log.")
    axis.set_ylabel("Zadania z osiągalnym celem [%]")
    axis.set_ylim(-3, 103)
    axis.grid(color="#D9D9D9", linewidth=0.6)
    axis.set_axisbelow(True)
    axis.legend(title="Liczba wierzchołków", fontsize=8, title_fontsize=8,
                loc="lower right", frameon=True, framealpha=0.9)
    figure.tight_layout()
    save_figure(figure, "results-effects-reachability", previews)


def main() -> None:
    """Read validated derived data and render the independent result figures."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--previews", type=Path, default=None,
        help="optional directory for PNG previews kept outside the repository",
    )
    arguments = parser.parse_args()
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 9,
        "pdf.fonttype": 42, "savefig.facecolor": "white",
    })
    aggregates = read_aggregates()
    time_ratios = read_time_ratios()
    plot_arc_orders(aggregates, time_ratios, read_iteration_outcomes(), arguments.previews)
    plot_apsp_ratios_and_times(aggregates, time_ratios, arguments.previews)
    plot_apsp_advantage_map(arguments.previews)
    plot_representation_map(read_report_three_times(), arguments.previews)
    plot_representation_memory_map(arguments.previews)
    report_three = read_report_three_summary()
    for figure_spec in SUMMARY_FIGURES:
        plot_summary(figure_spec, report_three, aggregates, arguments.previews)
    for name, reference, compared, ylabel in SIZE_RATIO_FIGURES:
        plot_size_ratio_figure(name, reference, compared, ylabel, report_three,
                               arguments.previews)
    plot_memory_per_vertex(report_three, arguments.previews)
    plot_density_profile(report_three, arguments.previews)
    plot_reachability(arguments.previews)
    print(f"Figures saved in {FIGURE_DIRECTORY}")


if __name__ == "__main__":
    main()
