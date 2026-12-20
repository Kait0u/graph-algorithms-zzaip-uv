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
    DIJKSTRA: LineStyle("wielokrotna Dijkstra, lista sąsiedztwa, wybór kopcowy", "#0072B2", "o", "-"),
    FLOYD_WARSHALL: LineStyle("Floyd-Warshall, macierz sąsiedztwa", "#D55E00", "s", "--"),
}
REPRESENTATION_PAIRS: Final = (
    ("Dijkstra\nliniowy wybór wierzchołka", "DIJK-MAT-LIN", "DIJK-LST-LIN"),
    ("Dijkstra\nkopcowy wybór wierzchołka", "DIJK-MAT-HEAP", "DIJK-LST-HEAP"),
    ("Bellman-Ford", "BF-MAT", "BF-LST"),
    ("A* H100\nliniowy wybór wierzchołka", "AST-MAT-LIN-H100", "AST-LST-LIN-H100"),
    ("A* H100\nkopcowy wybór wierzchołka", "AST-MAT-HEAP-H100", "AST-LST-HEAP-H100"),
)
REPORT_THREE_AGGREGATES: Final = REPORT.parent / "report-3" / "data" / "aggregates.csv"
SAMPLE_SIZE: Final = 200
NANOSECONDS_PER_MICROSECOND: Final = 1_000.0
BYTES_PER_KIBIBYTE: Final = 1_024.0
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
    figure, axes = plt.subplots(2, 3, figsize=(7.4, 6.7))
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
    axes.flat[-1].axis("off")
    colorbar_axis = figure.add_axes((0.20, 0.14, 0.60, 0.025))
    colorbar = figure.colorbar(
        image, cax=colorbar_axis, orientation="horizontal", extend="both",
    )
    colorbar.set_ticks([-2, -1, 0, 1, 2], labels=["0,25", "0,5", "1", "2", "4"])
    colorbar.set_label("Iloraz median czasu: macierz / lista (R3)")
    figure.text(
        0.5, 0.02,
        "Powyżej 1 szybsza lista, poniżej 1 macierz. Kolor nasyca się przy przewadze 4 razy.\n"
        "Liczby w komórkach to rzeczywiste ilorazy median, nie mediany sparowanych ilorazów.",
        ha="center", fontsize=8,
    )
    figure.subplots_adjust(left=0.11, right=0.99, top=0.95, bottom=0.30,
                           hspace=0.48, wspace=0.3)
    save_figure(figure, "results-representation-map", previews)


def plot_apsp_ratios(
    time_ratios: dict[tuple[str, int, float, str, str], float],
    previews: Path | None,
) -> None:
    """Show how the PB2 timing relationship depends on both size and density."""
    figure, axis = plt.subplots(figsize=(7.4, 4.2))
    for vertex_count, style in zip(VERTEX_COUNTS, SIZE_STYLES, strict=True):
        ratios = [
            time_ratios[("rq2", vertex_count, density, DIJKSTRA, FLOYD_WARSHALL)]
            for density in DENSITIES_RQ2
        ]
        draw_line(axis, [density * 100 for density in DENSITIES_RQ2], ratios, style)
    axis.axhline(1.0, color="#555555", linestyle=":", linewidth=1.0)
    axis.axhspan(0.15, 1.0, color="#0072B2", alpha=0.035)
    axis.axhspan(1.0, 1.5, color="#D55E00", alpha=0.035)
    axis.set_ylim(0.15, 1.5)
    axis.set_yscale("log", base=2)
    axis.set_yticks([0.2, 0.25, 0.5, 1.0, 1.25, 1.5])
    axis.yaxis.set_major_formatter(plt.FuncFormatter(decimal_tick))
    axis.set_xlim(-2, 102)
    axis.set_xticks(range(0, 101, 20))
    axis.set_xlabel("Gęstość grafu [%]")
    axis.set_ylabel("Mediana ilorazu czasu\nDijkstra / Floyd-Warshall")
    axis.grid(axis="y", color="#D9D9D9", linewidth=0.6)
    axis.set_axisbelow(True)
    axis.text(
        0.02, 0.04, "poniżej 1: Dijkstra szybsza",
        transform=axis.transAxes, fontsize=8, color="#005A8D",
    )
    axis.text(
        0.02, 0.96, "powyżej 1: Floyd-Warshall szybszy",
        transform=axis.transAxes, fontsize=8, color="#9B4300", va="top",
    )
    figure.legend(
        title="Liczba wierzchołków", loc="lower center", ncol=5,
        frameon=False, fontsize=8, title_fontsize=8, bbox_to_anchor=(0.5, -0.035),
    )
    figure.tight_layout(rect=(0, 0.09, 1, 1))
    save_figure(figure, "results-rq2-time-ratio", previews)


def plot_apsp_absolute_times(
    aggregates: dict[tuple[str, int, float, str, str], float],
    previews: Path | None,
) -> None:
    """Retain the absolute scale of PB2 in two representative size panels."""
    figure, axes = plt.subplots(1, 2, figsize=(7.4, 3.7))
    for axis, vertex_count, panel in zip(axes, (100, 500), ("a", "b"), strict=True):
        for variant in (DIJKSTRA, FLOYD_WARSHALL):
            milliseconds = [
                aggregates[("rq2", vertex_count, density, variant, "time_ns")]
                / NANOSECONDS_PER_MILLISECOND
                for density in DENSITIES_RQ2
            ]
            draw_line(
                axis, [density * 100 for density in DENSITIES_RQ2],
                milliseconds, ALGORITHM_STYLES[variant],
            )
        axis.set_title(f"{panel}) n = {vertex_count}", loc="left")
        axis.set_xlabel("Gęstość grafu [%]")
        axis.set_ylabel("Mediana czasu [ms]")
        axis.set_xlim(-2, 102)
        axis.set_xticks(range(0, 101, 20))
        axis.set_yscale("log")
        axis.set_yticks([0.01, 0.1, 1.0] if vertex_count == 100 else [10, 30, 100])
        axis.yaxis.set_major_formatter(plt.FuncFormatter(decimal_tick))
        axis.grid(axis="y", color="#D9D9D9", linewidth=0.6)
        axis.set_axisbelow(True)
    handles, labels = axes[0].get_legend_handles_labels()
    figure.legend(handles, labels, loc="lower center", ncol=2,
                  frameon=False, fontsize=8, bbox_to_anchor=(0.5, -0.02))
    figure.tight_layout(rect=(0, 0.08, 1, 1))
    save_figure(figure, "results-rq2-selected-times", previews)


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
    plot_apsp_ratios(time_ratios, arguments.previews)
    plot_apsp_absolute_times(aggregates, arguments.previews)
    plot_representation_map(read_report_three_times(), arguments.previews)
    report_three = read_report_three_summary()
    for figure_spec in SUMMARY_FIGURES:
        plot_summary(figure_spec, report_three, aggregates, arguments.previews)
    print(f"Figures saved in {FIGURE_DIRECTORY}")


if __name__ == "__main__":
    main()
