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
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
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
    ("RQ1-BF-LST", "LST"),
    (REFERENCE_VARIANT, "SRC"),
    ("RQ1-BF-REV", "REV"),
    ("RQ1-BF-RND", "RND"),
    ("RQ1-BF-SRCDEG-DESC", "SRCDEG↓"),
    ("RQ1-BF-SRCDEG-ASC", "SRCDEG↑"),
    ("RQ1-BF-DSTDEG-DESC", "DSTDEG↓"),
    ("RQ1-BF-DSTDEG-ASC", "DSTDEG↑"),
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
    DIJKSTRA: LineStyle("Dijkstra, lista i kopiec", "#0072B2", "o", "-"),
    FLOYD_WARSHALL: LineStyle("Floyd-Warshall, macierz", "#D55E00", "s", "--"),
}
REPRESENTATION_PAIRS: Final = (
    ("Dijkstra, wybór liniowy", "DIJK-MAT-LIN", "DIJK-LST-LIN"),
    ("Dijkstra, kopiec", "DIJK-MAT-HEAP", "DIJK-LST-HEAP"),
    ("Bellman-Ford", "BF-MAT", "BF-LST"),
    ("A* H100, wybór liniowy", "AST-MAT-LIN-H100", "AST-LST-LIN-H100"),
    ("A* H100, kopiec", "AST-MAT-HEAP-H100", "AST-LST-HEAP-H100"),
)
REPORT_THREE_AGGREGATES: Final = REPORT.parent / "report-3" / "data" / "aggregates.csv"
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
        if int(row["instance_count"]) != 200:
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


def plot_arc_orders(
    aggregates: dict[tuple[str, int, float, str, str], float],
    time_ratios: dict[tuple[str, int, float, str, str], float],
    previews: Path | None,
) -> None:
    """Compare all nine arc orders without overlapping lines or hiding ties."""
    figure, axes = plt.subplots(1, 2, figsize=(7.4, 4.5))
    iteration_values = [
        [aggregates[("rq1", 500, density, variant, "iteration_count")]
         for density in DENSITIES_RQ1]
        for variant, _ in ARC_ORDERS
    ]
    ratio_values = [
        [time_ratios[("rq1", 500, density, variant, REFERENCE_VARIANT)]
         if variant != REFERENCE_VARIANT else 1.0
         for density in DENSITIES_RQ1]
        for variant, _ in ARC_ORDERS
    ]
    for axis, values, title, colors, normalization, format_value in (
        (axes[0], iteration_values, "a) Iteracje", "YlGnBu", None, lambda value: f"{value:g}"),
        (axes[1], ratio_values, "b) Czas wariantu / SRC", REPRESENTATION_COLORS,
         TwoSlopeNorm(vmin=0.5, vcenter=1.0, vmax=1.5),
         lambda value: f"{value:.2f}".replace(".", ",")),
    ):
        axis.imshow(values, cmap=colors, norm=normalization, aspect="auto")
        axis.set_xticks(range(len(DENSITIES_RQ1)),
                        [percent_tick(density, 0) for density in DENSITIES_RQ1])
        axis.set_yticks(range(len(ARC_ORDERS)), [label for _, label in ARC_ORDERS])
        axis.set_xlabel("Gęstość grafu")
        axis.set_title(title, loc="left")
        axis.set_xticks([index - 0.5 for index in range(1, len(DENSITIES_RQ1))], minor=True)
        axis.set_yticks([index - 0.5 for index in range(1, len(ARC_ORDERS))], minor=True)
        axis.grid(which="minor", color="white", linewidth=1)
        axis.tick_params(which="minor", length=0)
        for row_index, row in enumerate(values):
            for column_index, value in enumerate(row):
                axis.text(column_index, row_index, format_value(value),
                          ha="center", va="center", fontsize=7.5,
                          color="white" if (axis == axes[0] and value >= 4)
                          or (axis == axes[1] and (value < 0.65 or value > 1.35))
                          else "#202020")
    figure.text(0.5, 0.015,
                "n = 500. Iloraz czasu: mediana z 200 sparowanych instancji. "
                "Poniżej 1 wariant szybszy niż SRC.\n"
                "Czas przygotowania kolejności (w tym BFS i sortowanie) poza pomiarem.",
                ha="center", fontsize=8)
    figure.tight_layout(rect=(0, 0.12, 1, 1))
    save_figure(figure, "results-rq1-arc-order", previews)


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


def main() -> None:
    """Read validated derived data and render the four independent figures."""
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
    plot_arc_orders(aggregates, time_ratios, arguments.previews)
    plot_apsp_ratios(time_ratios, arguments.previews)
    plot_apsp_absolute_times(aggregates, arguments.previews)
    plot_representation_map(read_report_three_times(), arguments.previews)
    print(f"Figures saved in {FIGURE_DIRECTORY}")


if __name__ == "__main__":
    main()
