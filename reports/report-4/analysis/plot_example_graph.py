"""Draw the example graph of Report 4 with the A* path and the expanded vertices.

Reads the CSV files written by the `demo` program (`reports/report-4/data/example-graph/`)
and saves two paired figures: H000 with H025 and H050 with H100.
All panels use the same graph, source and target.
"""

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import FancyArrowPatch

REPORT = Path(__file__).resolve().parents[1]
DATA = REPORT / "data" / "example-graph"
FIGURES = (
    ("example-graph", (("H000", 0), ("H025", 25))),
    ("example-graph-h050-h100", (("H050", 50), ("H100", 100))),
)

ARC_COLOR = "#B7BDC3"
PATH_COLOR = "#D55E00"
EXPANDED_COLOR = "#0072B2"
VERTEX_SIZE = 190
ARC_CURVATURE = 0.10
ARROW_SHRINK_POINTS = 7
COORDINATE_PADDING = 0.8


def read_rows(name: str) -> list[dict[str, str]]:
    """Read one CSV file of the example graph."""
    with (DATA / name).open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def draw_arc(
    axis: plt.Axes,
    start: tuple[float, float],
    end: tuple[float, float],
    color: str,
    width: float,
    zorder: int,
) -> None:
    """Draw one directed arc as a slightly curved arrow, so opposite arcs stay visible."""
    axis.add_patch(
        FancyArrowPatch(
            start, end, arrowstyle="-|>", mutation_scale=7,
            connectionstyle=f"arc3,rad={ARC_CURVATURE}",
            shrinkA=ARROW_SHRINK_POINTS, shrinkB=ARROW_SHRINK_POINTS,
            color=color, linewidth=width, zorder=zorder,
        )
    )


def draw_panel(
    axis: plt.Axes,
    heuristic: str,
    percent: int,
    positions: dict[int, tuple[float, float]],
    arcs: list[tuple[int, int]],
    source: int,
    target: int,
) -> None:
    """Draw the graph, the found path and the expanded vertices for one heuristic."""
    path = [
        int(row["vertex_id"]) for row in read_rows("path.csv") if row["heuristic"] == heuristic
    ]
    expanded = {
        int(row["vertex_id"]): int(row["expansion_order"])
        for row in read_rows("search.csv") if row["heuristic"] == heuristic
    }
    path_arcs = set(zip(path, path[1:]))

    for start, end in arcs:
        if (start, end) not in path_arcs:
            draw_arc(axis, positions[start], positions[end], ARC_COLOR, 0.7, zorder=1)
    for start, end in path_arcs:
        draw_arc(axis, positions[start], positions[end], PATH_COLOR, 2.3, zorder=2)

    for vertex, (x, y) in positions.items():
        is_expanded = vertex in expanded
        is_endpoint = vertex in (source, target)
        axis.scatter(
            [x], [y], s=VERTEX_SIZE, zorder=3,
            facecolor=EXPANDED_COLOR if is_expanded else "white",
            edgecolor="black" if is_endpoint else ("#7A828A" if not is_expanded else EXPANDED_COLOR),
            linewidth=2.0 if is_endpoint else 0.9,
        )
        if is_expanded:
            axis.text(
                x, y, str(expanded[vertex]), color="white", fontsize=7.5,
                fontweight="bold", ha="center", va="center", zorder=4,
            )
    # The source label goes to the left, because another vertex lies right below the source.
    endpoint_labels = (
        (source, "S", (-14, 0), "right", "center"),
        (target, "T", (0, -13), "center", "top"),
    )
    for vertex, label, offset, horizontal, vertical in endpoint_labels:
        x, y = positions[vertex]
        axis.annotate(
            label, (x, y), xytext=offset, textcoords="offset points",
            ha=horizontal, va=vertical, fontsize=10, fontweight="bold", zorder=5,
        )

    axis.set_title(
        f"Heurystyka {percent} %\nrozwinięto {len(expanded)} wierzchołków",
        fontsize=10, fontweight="bold", pad=8,
    )
    xs = [x for x, _ in positions.values()]
    ys = [y for _, y in positions.values()]
    axis.set_xlim(min(xs) - COORDINATE_PADDING, max(xs) + COORDINATE_PADDING)
    axis.set_ylim(min(ys) - COORDINATE_PADDING, max(ys) + COORDINATE_PADDING)
    axis.set_aspect("equal")
    axis.axis("off")


def main() -> None:
    """Create the figure from the exported data."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previews", type=Path, default=None,
                        help="optional directory for a PNG preview kept outside the repository")
    arguments = parser.parse_args()

    positions = {
        int(row["vertex_id"]): (float(row["x"]), float(row["y"]))
        for row in read_rows("vertices.csv")
    }
    arcs = [(int(row["source"]), int(row["destination"])) for row in read_rows("arcs.csv")]
    problem = read_rows("problem.csv")[0]
    source, target = int(problem["source"]), int(problem["destination"])

    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 9,
        "pdf.fonttype": 42, "savefig.facecolor": "white",
    })
    (REPORT / "figures").mkdir(exist_ok=True)
    if arguments.previews is not None:
        arguments.previews.mkdir(parents=True, exist_ok=True)
    for figure_name, heuristics in FIGURES:
        figure, axes = plt.subplots(1, 2, figsize=(7.4, 4.0))
        for axis, (heuristic, percent) in zip(axes, heuristics, strict=True):
            draw_panel(axis, heuristic, percent, positions, arcs, source, target)

        figure.legend(
            handles=[
                Line2D([], [], color=ARC_COLOR, linewidth=1.2, label="łuk grafu"),
                Line2D([], [], color=PATH_COLOR, linewidth=2.3, label="najkrótsza ścieżka"),
                Line2D([], [], marker="o", linestyle="", markersize=9, markerfacecolor=EXPANDED_COLOR,
                       markeredgecolor=EXPANDED_COLOR, label="wierzchołek rozwinięty (numer = kolejność)"),
                Line2D([], [], marker="o", linestyle="", markersize=9, markerfacecolor="white",
                       markeredgecolor="#7A828A", label="wierzchołek nierozwinięty"),
                Line2D([], [], marker="o", linestyle="", markersize=9, markerfacecolor="white",
                       markeredgecolor="black", markeredgewidth=2.0, label="źródło S i cel T"),
            ],
            loc="lower center", ncol=3, frameon=False, fontsize=8, bbox_to_anchor=(0.5, -0.04),
        )
        figure.tight_layout(rect=(0, 0.07, 1, 1))

        figure.savefig(
            REPORT / "figures" / f"{figure_name}.pdf", bbox_inches="tight",
            metadata={"Creator": "Report 4 analysis", "CreationDate": None, "ModDate": None},
        )
        if arguments.previews is not None:
            figure.savefig(arguments.previews / f"{figure_name}.png", dpi=180, bbox_inches="tight")
        plt.close(figure)


if __name__ == "__main__":
    main()
