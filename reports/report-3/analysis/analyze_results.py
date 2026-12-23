"""Validate Report 3 campaigns and create reproducible aggregates and figures."""

import argparse
import csv
import hashlib
import json
import platform
import statistics
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

import matplotlib
import numpy

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import NullFormatter, NullLocator, ScalarFormatter

REPOSITORY = Path(__file__).resolve().parents[3]
REPORT = Path(__file__).resolve().parents[1]
SAMPLE_SIZE = 200
TABLE_VARIANT_WIDTH_FRACTION = 0.185
TABLE_COLUMN_PADDING_PT = 1
SUPPORTED_REPETITION_COUNTS = {
    "performance": {3, 5},
    "logic": {1, 3},
    "memory": {1, 3},
}
VERTEX_COUNTS = (25, 50, 100, 250, 500)
DENSITIES = (0.01, 0.05, 0.20, 0.50, 0.90, 1.0)
SCALES = (0, 25, 50, 75, 100)
COUNTERS = (
    "comparison_count", "update_count", "datastructure_op_count",
    "iteration_count", "expanded_vertices_count",
)
TABLE_METRICS = (
    ("performance", "value", "Czas wykonania w~mikrosekundach", 1_000, 4),
    ("memory", "value", "Szczytowa pamięć pomocnicza i~wynikowa w~kibibajtach (KiB)", 1024, 3),
    ("logic", "comparison_count", "Liczba porównań", 1, 1),
    ("logic", "datastructure_op_count", "Liczba operacji na~strukturach danych", 1, 1),
    ("logic", "update_count", "Liczba aktualizacji wyniku", 1, 1),
    ("logic", "iteration_count", "Liczba iteracji Bellmana-Forda", 1, 1),
    ("logic", "expanded_vertices_count", "Liczba rozwiniętych wierzchołków A*", 1, 1),
)
VARIANTS = (
    "DIJK-MAT-LIN", "DIJK-MAT-HEAP", "DIJK-LST-LIN", "DIJK-LST-HEAP",
    "BF-MAT", "BF-LST",
) + tuple(
    f"AST-{representation}-{selection}-H{scale:03}"
    for representation in ("MAT", "LST")
    for selection in ("LIN", "HEAP")
    for scale in SCALES
) + ("FW-MAT",)
COLORS = ("#0072B2", "#D55E00", "#009E73", "#CC79A7")
REPRESENTATION_SELECTION = (
    ("LST", "LIN"), ("LST", "HEAP"), ("MAT", "LIN"), ("MAT", "HEAP"),
)
GROUPS = (
    ("Dijkstra (SSSP)", tuple(f"DIJK-{r}-{s}" for r, s in REPRESENTATION_SELECTION)),
    ("Bellman-Ford (SSSP)", ("BF-LST", "BF-MAT")),
    ("A* (SPSP), H100", tuple(f"AST-{r}-{s}-H100" for r, s in REPRESENTATION_SELECTION)),
    ("Floyd-Warshall (APSP)", ("FW-MAT",)),
)


@dataclass(frozen=True)
class Aggregate:
    """Two-stage median and range of instance medians for one cohort."""

    campaign: str
    vertex_count: int
    density: float
    algorithm_id: str
    cohort: str
    metric: str
    unit: str
    count: int
    median: float
    minimum: float
    maximum: float


def file_hash(path: Path) -> str:
    """Hash a raw CSV in blocks before reading its measurements."""
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def csv_rows(path: Path) -> list[dict[str, str]]:
    """Read a scenario-sized CSV using the original column names."""
    with path.open(newline="", encoding="utf-8") as source:
        return list(csv.DictReader(source))


def read_campaigns(manifest_path: Path) -> tuple[list[Aggregate], dict[str, object]]:
    """Verify raw files, matching problems, repetitions and deterministic counters."""
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    aggregates: list[Aggregate] = []
    reference_problems: dict[tuple[int, float], list[dict[str, str]]] = {}
    campaign_checks: dict[str, dict[str, str | int]] = {}
    reachability: list[dict[str, int | float]] = []
    validation: dict[str, object] = {
        "source_commit": manifest["source_commit"],
        "source_patch_sha256": manifest.get("source_patch_sha256"),
        "warmups_per_timed_repetition": manifest.get("warmups_per_timed_repetition", 0),
        "warmups_per_series": manifest.get("warmups_per_series", 0),
        "campaigns": campaign_checks,
        "reachability": reachability,
    }
    for campaign in ("performance", "logic", "memory"):
        run = manifest["programs"][campaign]
        assert run["state"] == "complete", (campaign, run)
        directory = Path(run["directory"])
        if not directory.exists():
            directory = REPOSITORY / "project" / "results" / directory.name
        checksums = json.loads(
            (manifest_path.parent / f"{campaign}-sha256.json").read_text()
        )
        for relative, expected_hash in checksums.items():
            assert file_hash(directory / relative) == expected_hash, relative

        scenario_keys: set[tuple[int, float]] = set()
        campaign_repetitions: set[int] = set()
        total_rows = 0
        for scenario in sorted(directory.glob("scenario_*")):
            metadata_files = list(scenario.glob("*/metadata.csv"))
            assert len(metadata_files) == 1, scenario
            run_directory = metadata_files[0].parent
            metadata_rows = csv_rows(metadata_files[0])
            assert len(metadata_rows) == 1
            metadata = metadata_rows[0]
            n = int(metadata["vertex_count"])
            density = float(metadata["density"])
            key = (n, density)
            assert key not in scenario_keys
            scenario_keys.add(key)
            assert n in VERTEX_COUNTS and density in DENSITIES
            assert int(metadata["sample_size"]) == SAMPLE_SIZE
            repetition_count = int(metadata["repetition_count"])
            assert repetition_count in SUPPORTED_REPETITION_COUNTS[campaign]
            campaign_repetitions.add(repetition_count)
            expected_repetitions = set(range(1, repetition_count + 1))
            assert int(metadata["graph_seed"]) == 42
            assert int(metadata["problem_seed"]) == 42
            assert float(metadata["max_weight_factor"]) == 1.1
            assert metadata["run_type"] == campaign
            problems = csv_rows(run_directory / "problems.csv")
            assert len(problems) == SAMPLE_SIZE
            assert [int(row["problem_id"]) for row in problems] == list(range(SAMPLE_SIZE))
            assert all(row["success"] == "true" for row in problems)
            if campaign == "performance":
                reference_problems[key] = problems
                reachability.append({
                    "vertex_count": n,
                    "density": density,
                    "reachable": sum(row["destination_accessible"] == "true" for row in problems),
                    "sample_size": SAMPLE_SIZE,
                })
            else:
                assert problems == reference_problems[key], (campaign, key)
            reachable = {
                int(row["problem_id"])
                for row in problems
                if row["destination_accessible"] == "true"
            }
            grouped: dict[tuple[int, str], list[dict[str, str]]] = defaultdict(list)
            rows = csv_rows(run_directory / "measurements.csv")
            assert len(rows) == SAMPLE_SIZE * len(VARIANTS) * repetition_count
            total_rows += len(rows)
            for row in rows:
                assert row["success"] == "true", (campaign, key, row)
                assert row["metric"] == campaign
                assert row["comments"] == ""
                grouped[(int(row["problem_id"]), row["algorithm_id"])].append(row)
            assert set(grouped) == {
                (problem_id, variant)
                for problem_id in range(SAMPLE_SIZE)
                for variant in VARIANTS
            }

            instance_medians: dict[tuple[str, str], dict[int, float]] = defaultdict(dict)
            for (problem_id, variant), repetitions in grouped.items():
                assert len(repetitions) == repetition_count
                assert {int(row["repetition"]) for row in repetitions} == expected_repetitions
                if campaign == "logic":
                    assert all(row["value"] == "" and row["unit"] == "" for row in repetitions)
                    counter_values = [tuple(row[counter] for counter in COUNTERS) for row in repetitions]
                    assert len(set(counter_values)) == 1, (key, problem_id, variant)
                    metrics = COUNTERS
                else:
                    expected_unit = "ns" if campaign == "performance" else "bytes"
                    assert all(row["unit"] == expected_unit for row in repetitions)
                    assert all(
                        row[counter] == ""
                        for row in repetitions for counter in COUNTERS
                    )
                    metrics = ("value",)
                for metric in metrics:
                    present = [row[metric] for row in repetitions if row[metric] != ""]
                    if not present:
                        continue
                    assert len(present) == repetition_count
                    values = [int(value) for value in present]
                    instance_medians[(variant, metric)][problem_id] = float(statistics.median(values))

            for (variant, metric), medians in instance_medians.items():
                for cohort, selected in (
                    ("all", set(range(SAMPLE_SIZE))),
                    ("reachable", reachable),
                    ("unreachable", set(range(SAMPLE_SIZE)) - reachable),
                ):
                    values = [value for problem_id, value in medians.items() if problem_id in selected]
                    if not values:
                        continue
                    unit = (
                        "count" if campaign == "logic"
                        else "ns" if campaign == "performance" else "bytes"
                    )
                    aggregates.append(Aggregate(
                        campaign, n, density, variant, cohort, metric, unit,
                        len(values), float(statistics.median(values)), min(values), max(values),
                    ))
        assert scenario_keys == {(n, density) for n in VERTEX_COUNTS for density in DENSITIES}
        assert len(campaign_repetitions) == 1
        repetitions_per_instance = campaign_repetitions.pop()
        assert total_rows == (
            len(VERTEX_COUNTS) * len(DENSITIES) * SAMPLE_SIZE
            * len(VARIANTS) * repetitions_per_instance
        )
        campaign_checks[campaign] = {
            "directory": str(directory.relative_to(REPOSITORY)),
            "scenario_count": len(scenario_keys),
            "rows": total_rows,
            "repetitions": repetitions_per_instance,
            "failures": 0,
            "checksums_verified": len(checksums),
        }
    validation["matching_problems"] = True
    logic_repeats_checked = campaign_checks["logic"]["repetitions"] > 1
    validation["logic_repetitions_checked"] = logic_repeats_checked
    validation["logic_repetitions_identical"] = True if logic_repeats_checked else None
    return aggregates, validation


def aggregate_index(
    aggregates: list[Aggregate],
) -> dict[tuple[str, int, float, str, str, str], Aggregate]:
    """Index summary records without changing their cohort or aggregation."""
    return {
        (row.campaign, row.vertex_count, row.density, row.algorithm_id, row.cohort, row.metric): row
        for row in aggregates
    }


def variant_label(variant: str) -> str:
    """Explain representation and selection abbreviations in plot legends."""
    if variant == "FW-MAT":
        return "Macierz"
    parts = variant.split("-")
    representation = "Lista" if parts[1] == "LST" else "Macierz"
    if len(parts) < 3:
        return representation
    selection = "liniowy" if parts[2] == "LIN" else "kopiec"
    return f"{representation}, {selection}"


def configure_axes(axis: plt.Axes, title: str, ylabel: str) -> None:
    """Apply consistent readable logarithmic value axes and grid styling."""
    axis.set_title(title, fontsize=11, fontweight="bold", pad=9)
    axis.set_ylabel(ylabel)
    axis.set_yscale("log")
    axis.grid(which="major", color="#C8CDD2", linewidth=0.6)
    axis.grid(which="minor", axis="y", color="#E5E8EB", linewidth=0.35)
    axis.set_axisbelow(True)
    axis.spines[["top", "right"]].set_visible(False)


def save_figure(figure: plt.Figure, name: str, preview_directory: Path) -> None:
    """Save vector figures for the report and raster previews outside the repository."""
    figure.savefig(
        REPORT / "figures" / f"{name}.pdf", bbox_inches="tight",
        metadata={"Creator": "Report 3 analysis", "CreationDate": None, "ModDate": None},
    )
    figure.savefig(preview_directory / f"{name}.png", dpi=180, bbox_inches="tight")
    plt.close(figure)


def plot_size(
    index: dict[tuple[str, int, float, str, str, str], Aggregate],
    campaign: str,
    preview_directory: Path,
) -> None:
    """Plot size effects in separate algorithm panels with sparse/dense line styles."""
    figure, axes = plt.subplots(2, 2, figsize=(6.1, 6.9), layout="constrained")
    divisor = 1_000 if campaign == "performance" else 1024
    ylabel = "Czas [µs], skala log." if campaign == "performance" else "Pamięć pomocnicza [KiB], skala log."
    for axis, (title, variants) in zip(axes.flat, GROUPS, strict=True):
        configure_axes(axis, title, ylabel)
        for variant_index, variant in enumerate(variants):
            for density, linestyle, marker in ((0.01, "-", "o"), (0.90, "--", "s")):
                values = [
                    index[(campaign, n, density, variant, "all", "value")].median / divisor
                    for n in VERTEX_COUNTS
                ]
                axis.plot(
                    VERTEX_COUNTS, values, color=COLORS[variant_index],
                    linestyle=linestyle, marker=marker, markersize=4, linewidth=1.6,
                )
        axis.set_xscale("log")
        axis.set_xticks(VERTEX_COUNTS)
        axis.xaxis.set_major_formatter(ScalarFormatter())
        axis.xaxis.set_minor_formatter(NullFormatter())
        axis.xaxis.set_minor_locator(NullLocator())
        axis.set_xlabel("Liczba wierzchołków, skala log.")
        handles = [
            Line2D([], [], color=COLORS[i], linewidth=1.8, label=variant_label(variant))
            for i, variant in enumerate(variants)
        ]
        axis.legend(handles=handles, fontsize=7.6, loc="best", framealpha=0.9)
    figure.legend(
        handles=[
            Line2D([], [], color="#333333", linestyle="-", marker="o", label="Gęstość 1%"),
            Line2D([], [], color="#333333", linestyle="--", marker="s", label="Gęstość 90%"),
        ],
        loc="lower center", bbox_to_anchor=(0.5, -0.035), ncol=2, frameon=False,
    )
    name = "results-time-vs-vertices" if campaign == "performance" else "results-memory-vs-vertices"
    save_figure(figure, name, preview_directory)


def plot_density(
    index: dict[tuple[str, int, float, str, str, str], Aggregate],
    preview_directory: Path,
) -> None:
    """Plot timing against density at 500 vertices without mixing task classes."""
    figure, axes = plt.subplots(2, 2, figsize=(6.1, 6.7), layout="constrained")
    for axis, (title, variants) in zip(axes.flat, GROUPS, strict=True):
        configure_axes(axis, title, "Czas [µs], skala log.")
        is_all_pairs = variants == ("FW-MAT",)
        if is_all_pairs:
            axis.set_yscale("linear")
            axis.set_ylabel("Czas [ms]")
        for variant_index, variant in enumerate(variants):
            values = [
                index[("performance", 500, density, variant, "all", "value")].median
                / (1_000_000 if is_all_pairs else 1_000)
                for density in DENSITIES
            ]
            axis.plot(
                [density * 100 for density in DENSITIES], values,
                color=COLORS[variant_index], marker="o", markersize=4, linewidth=1.7,
                label=variant_label(variant),
            )
        if is_all_pairs:
            axis.set_ylim(bottom=0)
        axis.set_xticks([density * 100 for density in DENSITIES])
        labels = axis.get_xticklabels()
        labels[0].set_horizontalalignment("right")
        labels[1].set_horizontalalignment("left")
        axis.set_xlabel("Gęstość grafu [%]")
        axis.legend(fontsize=7.6, framealpha=0.9)
    save_figure(figure, "results-time-vs-density", preview_directory)


def plot_heuristics(
    index: dict[tuple[str, int, float, str, str, str], Aggregate],
    preview_directory: Path,
) -> None:
    """Compare heuristic scales on reachable tasks at 500 vertices."""
    figure, axes = plt.subplots(2, 2, figsize=(6.1, 6.7), layout="constrained")
    for column, density in enumerate((0.01, 0.90)):
        count = index[("performance", 500, density, "AST-LST-LIN-H000", "reachable", "value")].count
        for row, (campaign, metric, divisor, ylabel) in enumerate((
            ("performance", "value", 1_000, "Czas [µs]"),
            ("logic", "expanded_vertices_count", 1, "Rozwinięte wierzchołki"),
        )):
            axis = axes[row, column]
            axis.set_title(
                f"Gęstość {density:.0%}\nCel osiągalny: {count}/200", fontsize=10
            )
            for i, (representation, selection) in enumerate(REPRESENTATION_SELECTION):
                variants = [f"AST-{representation}-{selection}-H{scale:03}" for scale in SCALES]
                values = [
                    index[(campaign, 500, density, variant, "reachable", metric)].median / divisor
                    for variant in variants
                ]
                axis.plot(
                    SCALES, values, color=COLORS[i], marker="o", linewidth=1.7,
                    markersize=4, label=variant_label(variants[0]),
                )
            axis.set_xticks(SCALES)
            axis.set_xlabel("Skala heurystyki [%]")
            axis.set_ylabel(ylabel)
            axis.grid(color="#D5DADF", linewidth=0.5)
            axis.spines[["top", "right"]].set_visible(False)
            axis.legend(fontsize=7.5, framealpha=0.9)
    save_figure(figure, "results-astar-heuristic", preview_directory)


def compact_number(value: float, decimals: int) -> str:
    """Keep display precision and separate thousands without unnecessary trailing zeroes."""
    formatted = f"{value:.{decimals}f}"
    if decimals > 0:
        formatted = formatted.rstrip("0").rstrip(".")
    integer, separator, fraction = formatted.partition(".")
    grouped_integer = f"{int(integer):,}".replace(",", r"\,")
    return grouped_integer + ("{,}" + fraction if separator else "")


def write_full_tables(
    index: dict[tuple[str, int, float, str, str, str], Aggregate],
) -> None:
    """Export one full-width, explicitly named table per metric without coded row references."""
    lines: list[str] = []
    coverage: set[tuple[str, int, float, str, str]] = set()
    table_rows: list[dict[str, object]] = []
    for campaign, metric, title, divisor, decimals in TABLE_METRICS:
        label = f"tab:report-three-full-{campaign}-{metric.replace('_', '-')}"
        heading = (
            r"Wariant algorytmu & \shortstack{Rozmiar\\grafu} & "
            + " & ".join(f"{density * 100:g}" + r"\%" for density in DENSITIES)
            + r" \\"
        )
        caption = (
            title + ". Mediany z~200 instancji dla każdej konfiguracji. "
            "Rozmiar grafu podano jako liczbę wierzchołków."
        )
        lines.extend((
            r"\begingroup\footnotesize\setlength{\tabcolsep}{"
            + str(TABLE_COLUMN_PADDING_PT) + r"pt}",
            r"\begin{xltabular}{\textwidth}{@{}>{\raggedright\arraybackslash}p{"
            + str(TABLE_VARIANT_WIDTH_FRACTION)
            + r"\textwidth}r*{" + str(len(DENSITIES))
            + r"}{>{\raggedleft\arraybackslash}X}@{}}",
            r"\caption{" + caption + r"}\label{" + label + r"}\\",
            r"\toprule",
            r"& & \multicolumn{6}{c}{Gęstość grafu}\\",
            heading, r"\midrule", r"\endfirsthead",
            r"\multicolumn{8}{@{}p{\textwidth}@{}}{" + title + r" (ciąg dalszy)}\\",
            r"\toprule",
            r"& & \multicolumn{6}{c}{Gęstość grafu}\\",
            heading, r"\midrule", r"\endhead",
            r"\midrule\multicolumn{8}{r}{Ciąg dalszy na~następnej stronie}\\",
            r"\endfoot", r"\bottomrule", r"\endlastfoot",
        ))
        for n in VERTEX_COUNTS:
            lines.append(r"\addlinespace")
            for variant in VARIANTS:
                aggregates = [
                    index.get((campaign, n, density, variant, "all", metric))
                    for density in DENSITIES
                ]
                if all(aggregate is None for aggregate in aggregates):
                    continue
                assert all(aggregate is not None for aggregate in aggregates)
                raw_values: list[float] = []
                rendered: list[str] = []
                for density, aggregate in zip(DENSITIES, aggregates, strict=True):
                    assert aggregate is not None and aggregate.count == SAMPLE_SIZE
                    raw_values.append(aggregate.median)
                    rendered.append(compact_number(aggregate.median / divisor, decimals))
                    coverage.add((campaign, n, density, variant, metric))
                lines.append(
                    r"\texttt{" + variant + "} & " + str(n) + " & " + " & ".join(rendered) + r" \\"
                )
                table_rows.append({
                    "vertex_count": n, "campaign": campaign, "metric": metric,
                    "algorithm_id": variant, "table_title": title,
                    "raw_values": raw_values, "rendered_values": rendered,
                })
        lines.extend((r"\end{xltabular}", r"\endgroup", ""))
    expected = {
        (row.campaign, row.vertex_count, row.density, row.algorithm_id, row.metric)
        for row in index.values() if row.cohort == "all"
    }
    assert coverage == expected, (expected - coverage, coverage - expected)
    (REPORT / "data" / "full-results-tables.tex").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    (REPORT / "data" / "table-coverage.json").write_text(json.dumps({
        "configurations": len(VERTEX_COUNTS) * len(DENSITIES),
        "variants_per_configuration": len(VARIANTS),
        "instance_count_per_value": SAMPLE_SIZE,
        "covered_metric_values": len(coverage),
        "all_aggregate_metrics_covered": True,
        "unmeasured_metrics": "Only variants collecting the metric are included in its table.",
        "multipage_tables": len(TABLE_METRICS),
        "data_rows": len(table_rows),
        "layout": "One full-width table per metric; explicit variant and vertex count; six density columns.",
        "rows": table_rows,
    }, indent=2) + "\n", encoding="utf-8")


def write_slice_table(
    index: dict[tuple[str, int, float, str, str, str], Aggregate],
    filename: str,
    label: str,
    caption: str,
    row_headings: tuple[str, ...],
    rows: list[tuple[tuple[str, ...], tuple[str, int, str, str], float, int]],
    column_padding_pt: int = 3,
    group_headings: list[str] | None = None,
) -> None:
    """Export a full-width excerpt with six density columns from validated aggregates.

    Each row gives its descriptive cells, the aggregate key (campaign, vertex count,
    variant, metric), the display divisor and the number of decimals. Optional group
    headings, aligned with rows, start a labelled block whenever the heading changes.
    """
    label_columns = len(row_headings)
    lines = [
        r"\begin{table}[H]",
        r"\centering",
        r"\caption{" + caption + r"}\label{" + label + "}",
        r"\begingroup\footnotesize\setlength{\tabcolsep}{" + str(column_padding_pt) + "pt}",
        r"\begin{tabularx}{\textwidth}{@{}"
        + "l" * label_columns
        + ">{\\raggedleft\\arraybackslash}X" * len(DENSITIES) + "@{}}",
        r"\toprule",
        "&" * label_columns + r"\multicolumn{" + str(len(DENSITIES)) + r"}{c}{Gęstość grafu}\\",
        " & ".join(row_headings) + " & "
        + " & ".join(f"{density * 100:g}" + r"\%" for density in DENSITIES) + r" \\",
        r"\midrule",
    ]
    previous_heading: str | None = None
    for row_index, (cells, (campaign, n, variant, metric), divisor, decimals) in enumerate(rows):
        if group_headings is not None and group_headings[row_index] != previous_heading:
            previous_heading = group_headings[row_index]
            if row_index > 0:
                lines.append(r"\addlinespace")
            lines.append(
                r"\multicolumn{" + str(label_columns + len(DENSITIES)) + r"}{@{}l}{\textit{"
                + previous_heading + r"}}\\"
            )
        values: list[str] = []
        for density in DENSITIES:
            aggregate = index[(campaign, n, density, variant, "all", metric)]
            assert aggregate.count == SAMPLE_SIZE
            values.append(compact_number(aggregate.median / divisor, decimals))
        lines.append(" & ".join(cells) + " & " + " & ".join(values) + r" \\")
    lines.extend((r"\bottomrule", r"\end{tabularx}", r"\endgroup", r"\end{table}"))
    (REPORT / "data" / filename).write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_excerpt_tables(
    index: dict[tuple[str, int, float, str, str, str], Aggregate],
) -> None:
    """Export the timing, Floyd–Warshall and selected-counter excerpts used in chapter 6."""
    largest = max(VERTEX_COUNTS)
    counter_divisors = {"Porównania [mln]": 1_000_000, "Aktualizacje wyniku [tys.]": 1_000}
    write_slice_table(
        index, "summary-time-table.tex", "tab:report-three-summary-time",
        f"Wycinek wyników: czas wykonania w~mikrosekundach dla {largest} wierzchołków. "
        "Mediany z~200 instancji. Wyniki dla pozostałych rozmiarów zawiera "
        r"tabela~\ref{tab:report-three-full-performance-value} w~dodatku.",
        ("Wariant algorytmu",),
        [((r"\texttt{" + variant + "}",), ("performance", largest, variant, "value"), 1_000, 1)
         for variant in VARIANTS],
    )
    write_slice_table(
        index, "floyd-time-table.tex", "tab:report-three-floyd-time",
        "Wycinek wyników: czas wykonania algorytmu Floyda-Warshalla w~mikrosekundach "
        "dla wszystkich rozmiarów grafu. Mediany z~200 instancji.",
        ("Liczba wierzchołków",),
        [((str(n),), ("performance", n, "FW-MAT", "value"), 1_000, 1) for n in VERTEX_COUNTS],
    )
    counter_rows = (
        (r"\texttt{DIJK-LST-HEAP}", "Operacje na~strukturach", "DIJK-LST-HEAP", "datastructure_op_count"),
        (r"\texttt{DIJK-MAT-HEAP}", "Operacje na~strukturach", "DIJK-MAT-HEAP", "datastructure_op_count"),
        (r"\texttt{BF-LST}, \texttt{BF-MAT}", "Iteracje", "BF-LST", "iteration_count"),
        (r"\texttt{AST-LST-HEAP-H000}", "Rozwinięte wierzchołki", "AST-LST-HEAP-H000", "expanded_vertices_count"),
        (r"\texttt{AST-LST-HEAP-H050}", "Rozwinięte wierzchołki", "AST-LST-HEAP-H050", "expanded_vertices_count"),
        (r"\texttt{AST-LST-HEAP-H100}", "Rozwinięte wierzchołki", "AST-LST-HEAP-H100", "expanded_vertices_count"),
        (r"\texttt{FW-MAT}", "Porównania [mln]", "FW-MAT", "comparison_count"),
        (r"\texttt{FW-MAT}", "Aktualizacje wyniku [tys.]", "FW-MAT", "update_count"),
    )
    for density in DENSITIES:
        assert (
            index[("logic", largest, density, "BF-LST", "all", "iteration_count")].median
            == index[("logic", largest, density, "BF-MAT", "all", "iteration_count")].median
        )
    write_slice_table(
        index, "selected-counters-table.tex", "tab:report-three-selected-counters",
        f"Wycinek wyników: wybrane liczniki logiczne dla {largest} wierzchołków. "
        "Mediany z~200 instancji. Pełne wartości zawierają tabele "
        r"\ref{tab:report-three-full-logic-comparison-count}--"
        r"\ref{tab:report-three-full-logic-expanded-vertices-count} w~dodatku.",
        ("Wariant algorytmu",),
        [((variant_name,), ("logic", largest, variant, metric),
          counter_divisors.get(metric_name, 1), 1)
         for variant_name, metric_name, variant, metric in counter_rows],
        group_headings=[metric_name for _, metric_name, _, _ in counter_rows],
    )


def write_observations(
    index: dict[tuple[str, int, float, str, str, str], Aggregate],
) -> None:
    """Export the unrounded medians and ratios used in the report discussion."""
    def value(
        campaign: str,
        n: int,
        density: float,
        variant: str,
        metric: str = "value",
        cohort: str = "all",
    ) -> float:
        """Read a validated median without rounding or changing its cohort."""
        return index[(campaign, n, density, variant, cohort, metric)].median

    heuristic_effects: list[dict[str, str | float]] = []
    for density in (0.01, 0.90):
        for representation, selection in REPRESENTATION_SELECTION:
            zero = f"AST-{representation}-{selection}-H000"
            full = f"AST-{representation}-{selection}-H100"
            time_zero = value("performance", 500, density, zero, cohort="reachable")
            time_full = value("performance", 500, density, full, cohort="reachable")
            expanded_zero = value(
                "logic", 500, density, zero, "expanded_vertices_count", "reachable"
            )
            expanded_full = value(
                "logic", 500, density, full, "expanded_vertices_count", "reachable"
            )
            heuristic_effects.append({
                "density": density,
                "variant": f"{representation}-{selection}",
                "time_h000_us": time_zero / 1_000,
                "time_h100_us": time_full / 1_000,
                "time_speedup": time_zero / time_full,
                "expanded_h000": expanded_zero,
                "expanded_h100": expanded_full,
                "expansion_reduction_factor": expanded_zero / expanded_full,
                "memory_h000_kib": value("memory", 500, density, zero) / 1024,
                "memory_h100_kib": value("memory", 500, density, full) / 1024,
            })

    dijkstra_effects: list[dict[str, float]] = []
    floyd_effects: list[dict[str, float]] = []
    for density in (0.01, 0.90):
        heap_list = value("performance", 500, density, "DIJK-LST-HEAP")
        dijkstra_effects.append({
            "density": density,
            "list_heap_us": heap_list / 1_000,
            "list_linear_us": value("performance", 500, density, "DIJK-LST-LIN") / 1_000,
            "matrix_heap_us": value("performance", 500, density, "DIJK-MAT-HEAP") / 1_000,
            "linear_over_heap_list": value("performance", 500, density, "DIJK-LST-LIN") / heap_list,
            "matrix_over_list_heap": value("performance", 500, density, "DIJK-MAT-HEAP") / heap_list,
        })
        floyd_effects.append({
            "density": density,
            "time_100_ms": value("performance", 100, density, "FW-MAT") / 1_000_000,
            "time_500_ms": value("performance", 500, density, "FW-MAT") / 1_000_000,
            "memory_100_kib": value("memory", 100, density, "FW-MAT") / 1024,
            "memory_500_kib": value("memory", 500, density, "FW-MAT") / 1024,
        })

    density_peaks: list[dict[str, str | float]] = []
    for variant in ("DIJK-MAT-LIN", "DIJK-MAT-HEAP", "BF-MAT"):
        peak_density = max(
            DENSITIES, key=lambda density: value("performance", 500, density, variant)
        )
        density_peaks.append({
            "variant": variant,
            "peak_density": peak_density,
            "peak_time_us": value("performance", 500, peak_density, variant) / 1_000,
            "time_full_us": value("performance", 500, 1.0, variant) / 1_000,
        })
    counter_examples = [
        asdict(index[("logic", 500, density, variant, "all", metric)])
        for density in (0.01, 0.90)
        for variant in ("DIJK-LST-HEAP", "DIJK-MAT-HEAP", "BF-LST", "BF-MAT", "FW-MAT")
        for metric in ("comparison_count", "datastructure_op_count", "update_count")
    ]
    output = {
        "heuristic_effects": heuristic_effects,
        "dijkstra_effects": dijkstra_effects,
        "floyd_effects": floyd_effects,
        "density_peaks": density_peaks,
        "counter_examples": counter_examples,
    }
    (REPORT / "data" / "observations.json").write_text(
        json.dumps(output, indent=2) + "\n", encoding="utf-8"
    )


def write_artifact_checksums() -> None:
    """Record the exact analysis source, report text, derived data and vector figures."""
    paths = [
        Path(__file__),
        REPORT / "analysis" / "README.md",
        REPORT / "main.tex",
        *(REPORT / "data" / name for name in (
            "aggregates.csv", "validation.json", "analysis-environment.json",
            "observations.json", "full-results-tables.tex", "table-coverage.json",
            "summary-time-table.tex", "floyd-time-table.tex", "selected-counters-table.tex",
        )),
        *sorted((REPORT / "figures").glob("results-*.pdf")),
    ]
    checksums = {
        str(path.relative_to(REPOSITORY)): file_hash(path)
        for path in paths
    }
    (REPORT / "data" / "artifacts-sha256.json").write_text(
        json.dumps(checksums, indent=2) + "\n", encoding="utf-8"
    )


def main() -> None:
    """Create validated data products and figures without building the report PDF."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--previews", type=Path, required=True)
    arguments = parser.parse_args()
    (REPORT / "data").mkdir(exist_ok=True)
    arguments.previews.mkdir(parents=True, exist_ok=True)
    aggregates, validation = read_campaigns(arguments.manifest.resolve())
    with (REPORT / "data" / "aggregates.csv").open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=list(asdict(aggregates[0])))
        writer.writeheader()
        writer.writerows(asdict(row) for row in aggregates)
    (REPORT / "data" / "validation.json").write_text(
        json.dumps(validation, indent=2) + "\n", encoding="utf-8"
    )
    analysis_environment = {
        "python": platform.python_version(),
        "matplotlib": matplotlib.__version__,
        "numpy": numpy.__version__,
        "script_sha256": file_hash(Path(__file__)),
        "campaign_manifest_sha256": file_hash(arguments.manifest),
        "source_commit": validation["source_commit"],
        "source_patch_sha256": validation["source_patch_sha256"],
        "command": (
            "uv run --no-project --offline --python /usr/bin/python3 "
            "reports/report-3/analysis/analyze_results.py "
            f"--manifest {arguments.manifest} --previews {arguments.previews}"
        ),
    }
    (REPORT / "data" / "analysis-environment.json").write_text(
        json.dumps(analysis_environment, indent=2) + "\n", encoding="utf-8"
    )
    index = aggregate_index(aggregates)
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 9,
        "pdf.fonttype": 42, "axes.labelsize": 9,
        "xtick.labelsize": 8, "ytick.labelsize": 8,
        "savefig.facecolor": "white",
    })
    plot_size(index, "performance", arguments.previews)
    plot_density(index, arguments.previews)
    plot_heuristics(index, arguments.previews)
    plot_size(index, "memory", arguments.previews)
    write_full_tables(index)
    write_excerpt_tables(index)
    write_observations(index)
    write_artifact_checksums()
    print(json.dumps(validation, indent=2))
    print(f"Saved {len(aggregates)} aggregate records, complete tables and four vector figures.")


if __name__ == "__main__":
    main()
