"""Validate Report 3 campaigns and create reproducible aggregates and figures."""

import argparse
import csv
import hashlib
import io
import json
import platform
import statistics
import tarfile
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


def polish_number(value: float, decimals: int) -> str:
    """Format a fixed-point value with a Polish decimal separator."""
    return f"{value:.{decimals}f}".replace(".", "{,}")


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
        "Mediany z~200 instancji; wyniki dla pozostałych rozmiarów zawiera "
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
        "Mediany z~200 instancji; pełne wartości zawierają tabele "
        r"\ref{tab:report-three-full-logic-comparison-count}--"
        r"\ref{tab:report-three-full-logic-expanded-vertices-count} w~dodatku.",
        ("Wariant algorytmu",),
        [((variant_name,), ("logic", largest, variant, metric),
          counter_divisors.get(metric_name, 1), 1)
         for variant_name, metric_name, variant, metric in counter_rows],
        group_headings=[metric_name for _, metric_name, _, _ in counter_rows],
    )


def write_repetition_diagnostics(
    current_manifest: Path,
    reference_manifest: Path | None,
    preview_directory: Path,
) -> None:
    """Retain every configuration's repetition medians and illustrate sparse list runs."""
    records: list[dict[str, str | int | float]] = []
    selected = ("DIJK-LST-HEAP", "BF-LST", "AST-LST-HEAP-H100")
    figure, axes = plt.subplots(1, len(selected), figsize=(6.1, 2.9), layout="constrained")
    titles = ("Dijkstra, lista/kopiec", "BF, lista", "A*, lista/kopiec H100")
    manifests = [("current", current_manifest)]
    if reference_manifest is not None:
        manifests.append(("reference", reference_manifest))
    for cohort, manifest_path in manifests:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        warmups = int(manifest.get("warmups_per_series", 0))
        directory = Path(manifest["programs"]["performance"]["directory"])
        if not directory.exists():
            directory = REPOSITORY / "project" / "results" / directory.name
        for metadata_path in sorted(directory.glob("scenario_*/*/metadata.csv")):
            metadata = csv_rows(metadata_path)[0]
            n = int(metadata["vertex_count"])
            density = float(metadata["density"])
            repetitions = int(metadata["repetition_count"])
            grouped: dict[tuple[str, int], list[int]] = defaultdict(list)
            for row in csv_rows(metadata_path.parent / "measurements.csv"):
                grouped[(row["algorithm_id"], int(row["repetition"]))].append(int(row["value"]))
            for variant in VARIANTS:
                values: list[float] = []
                for repetition in range(1, repetitions + 1):
                    times = grouped[(variant, repetition)]
                    assert len(times) == SAMPLE_SIZE
                    median = float(statistics.median(times))
                    values.append(median / 1_000)
                    records.append({
                        "campaign": cohort, "vertex_count": n, "density": density,
                        "algorithm_id": variant, "repetition": repetition,
                        "warmups_per_series": warmups, "count": len(times),
                        "median_ns": median,
                    })
                if n == 500 and density == 0.01 and variant in selected:
                    axis = axes[selected.index(variant)]
                    axis.plot(
                        range(1, repetitions + 1), values,
                        color=COLORS[0 if cohort == "current" else 1],
                        marker="o", markersize=4, linewidth=1.5,
                        label=f"{warmups} rozgrz.",
                    )
    for axis, title in zip(axes, titles, strict=True):
        axis.set_title(title, fontsize=9)
        axis.set_xlabel("Numer pomiaru")
        axis.set_xticks(range(1, 6))
        axis.set_ylabel("Mediana czasu [µs]")
        axis.set_ylim(bottom=0)
        axis.grid(color="#D5DADF", linewidth=0.5)
        axis.spines[["top", "right"]].set_visible(False)
        axis.legend(fontsize=7.5)
    with (REPORT / "data" / "timing-repetitions.csv").open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    save_figure(figure, "results-timing-repetitions", preview_directory)


def write_hardware_diagnostics(archive_path: Path | None) -> None:
    """Reaggregate both frozen hardware research runs without mixing them into campaigns."""
    events = ("elapsed_ns", "cycles", "instructions", "branches", "branch_misses")
    output: dict[str, object] = {"performed": archive_path is not None}
    lines: list[str] = []
    if archive_path is not None:
        summaries: list[dict[str, str | int | float]] = []
        with tarfile.open(archive_path, "r:gz") as archive:
            for name in ("hardware.csv", "hardware-repeat.csv"):
                grouped: dict[tuple[float, str, str], list[dict[str, str]]] = defaultdict(list)
                source = archive.extractfile(f"results/anomalies/{name}")
                assert source is not None
                with io.TextIOWrapper(source, encoding="utf-8", newline="") as text:
                    for row in csv.DictReader(text):
                        assert int(row["running_ns"]) > 0
                        assert int(row["running_ns"]) / int(row["enabled_ns"]) > 0.999
                        grouped[(float(row["density"]), row["kernel"], row["stage"])].append(row)
                assert len(grouped) == len(DENSITIES) * 8 * 7
                for (density, kernel, stage), rows in sorted(grouped.items()):
                    assert len(rows) == 20
                    assert {int(row["problem_id"]) for row in rows} == set(range(20))
                    summary: dict[str, str | int | float] = {
                        "run": name, "vertex_count": 500, "density": density,
                        "kernel": kernel, "stage": stage, "problem_count": len(rows),
                    }
                    for event in events:
                        summary[event] = float(statistics.median(
                            int(row[event]) / int(row["invocations"]) for row in rows
                        ))
                    summaries.append(summary)
        output.update({
            "archive": str(archive_path),
            "archive_sha256": file_hash(archive_path),
            "counter_scope": "Calling thread, user space only; >99.9% running/enabled.",
            "statistics": "Median over 20 problems of per-invocation values within each problem.",
            "summaries": summaries,
        })
        primary = {
            (row["density"], row["kernel"], row["stage"]): row
            for row in summaries if row["run"] == "hardware.csv"
        }
        for label, caption, heading, selections in (
            (
                "density-peak",
                "Diagnostyka sprzętowa dla 500 wierzchołków: mediany z~20 grafów, po~10 wykonań w~partii.",
                r"Wariant & Gęstość & Czas [$\mu$s] & Instrukcje & Błędne predykcje \\",
                [
                    (density, kernel, "batch", f"{density * 100:g}" + r"\%")
                    for kernel in ("DIJK-MAT-HEAP", "BF-MAT", "SCAN-MAT")
                    for density in (0.5, 1.0)
                ],
            ),
            (
                "early-runs",
                "Diagnostyka kolejnych pomiarów po~jednej rozgrzewce: 500 wierzchołków, gęstość 1\\%, 20 grafów.",
                r"Wariant & Pomiar & Czas [$\mu$s] & Instrukcje & Błędne predykcje \\",
                [
                    (0.01, kernel, f"rep_{repetition}", str(repetition))
                    for kernel in ("DIJK-LST-HEAP", "BF-LST") for repetition in (1, 5)
                ],
            ),
        ):
            lines.extend((
                r"\begin{table}[H]\centering",
                r"\caption{" + caption + r"}\label{tab:diagnostics-" + label + "}",
                r"\begingroup\footnotesize\setlength{\tabcolsep}{4pt}",
                r"\begin{tabular}{lrrrr}\toprule", heading, r"\midrule",
            ))
            for density, kernel, stage, condition in selections:
                row = primary[(density, kernel, stage)]
                values = [
                    condition,
                    polish_number(float(row["elapsed_ns"]) / 1_000, 2),
                    polish_number(float(row["instructions"]), 0),
                    polish_number(float(row["branch_misses"]), 1),
                ]
                lines.append(r"\texttt{" + kernel + "} & " + " & ".join(values) + r" \\")
            lines.extend((r"\bottomrule\end{tabular}\endgroup", r"\end{table}", ""))
    (REPORT / "data" / "hardware-diagnostics.json").write_text(
        json.dumps(output, indent=2) + "\n", encoding="utf-8"
    )
    (REPORT / "data" / "hardware-diagnostics-tables.tex").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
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
            "observations.json", "procedure-comparison.json",
            "full-results-tables.tex", "table-coverage.json", "timing-repetitions.csv",
            "hardware-diagnostics.json", "hardware-diagnostics-tables.tex",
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


def timing_stability(manifest_path: Path) -> dict[tuple[int, float, str], dict[str, float | int | None]]:
    """Summarize within-instance timing spread without removing any measurement."""
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    directory = Path(manifest["programs"]["performance"]["directory"])
    if not directory.exists():
        directory = REPOSITORY / "project" / "results" / directory.name
    result: dict[tuple[int, float, str], dict[str, float | int | None]] = {}
    for metadata_file in sorted(directory.glob("scenario_*/*/metadata.csv")):
        metadata = csv_rows(metadata_file)[0]
        n = int(metadata["vertex_count"])
        density = float(metadata["density"])
        grouped: dict[tuple[str, int], dict[int, int]] = defaultdict(dict)
        for row in csv_rows(metadata_file.parent / "measurements.csv"):
            grouped[(row["algorithm_id"], int(row["problem_id"]))][int(row["repetition"])] = int(row["value"])
        for variant in VARIANTS:
            first_last: list[float] = []
            spreads: list[float] = []
            zero_count = 0
            for problem_id in range(SAMPLE_SIZE):
                times = grouped[(variant, problem_id)]
                if min(times.values()) <= 0:
                    zero_count += 1
                    continue
                first_last.append(times[min(times)] / times[max(times)])
                spreads.append(max(times.values()) / min(times.values()))
            result[(n, density, variant)] = {
                "repetitions": int(metadata["repetition_count"]),
                "median_first_over_last": float(statistics.median(first_last)) if first_last else None,
                "median_max_over_min": float(statistics.median(spreads)) if spreads else None,
                "zero_duration_instances": zero_count,
            }
    return result


def compare_reference(
    index: dict[tuple[str, int, float, str, str, str], Aggregate],
    current_manifest: Path,
    reference_manifest: Path | None,
) -> None:
    """Compare procedure versions while retaining all original campaign files."""
    if reference_manifest is None:
        output: dict[str, object] = {"comparison_performed": False}
    else:
        reference_aggregates, reference_validation = read_campaigns(reference_manifest)
        reference_index = aggregate_index(reference_aggregates)
        differences: list[dict[str, object]] = []
        compared = 0
        for key, row in index.items():
            if row.campaign not in ("logic", "memory"):
                continue
            previous = reference_index[key]
            compared += 1
            if (
                row.median, row.minimum, row.maximum, row.count
            ) != (
                previous.median, previous.minimum, previous.maximum, previous.count
            ):
                differences.append({"previous": asdict(previous), "current": asdict(row)})
        previous_stability = timing_stability(reference_manifest)
        current_stability = timing_stability(current_manifest)
        timing_comparison = [
            {
                "vertex_count": n,
                "density": density,
                "algorithm_id": variant,
                "previous": previous_stability[(n, density, variant)],
                "current": values,
            }
            for (n, density, variant), values in current_stability.items()
        ]
        output = {
            "comparison_performed": True,
            "reference_manifest": str(reference_manifest),
            "reference_manifest_sha256": file_hash(reference_manifest),
            "reference_source_commit": reference_validation["source_commit"],
            "logic_memory_aggregates_compared": compared,
            "logic_memory_aggregate_differences": differences,
            "expected_floyd_operation_differences": sum(
                item["current"]["campaign"] == "logic"
                and item["current"]["algorithm_id"] == "FW-MAT"
                and item["current"]["metric"] in ("comparison_count", "datastructure_op_count")
                for item in differences
            ),
            "other_logic_memory_differences": [
                item for item in differences
                if not (
                    item["current"]["campaign"] == "logic"
                    and item["current"]["algorithm_id"] == "FW-MAT"
                    and item["current"]["metric"] in ("comparison_count", "datastructure_op_count")
                )
            ],
            "timing_stability": timing_comparison,
            "interpretation": (
                "First/last and max/min ratios are per-instance ratios summarized "
                "by a median over 200 instances. Timing campaigns may differ in warm-up, "
                "repetition count and execution time; differences are not attributed "
                "exclusively to warm-up."
            ),
        }
    (REPORT / "data" / "procedure-comparison.json").write_text(
        json.dumps(output, indent=2) + "\n", encoding="utf-8"
    )


def main() -> None:
    """Create validated data products and figures without building the report PDF."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--previews", type=Path, required=True)
    parser.add_argument("--reference-manifest", type=Path)
    parser.add_argument("--diagnostics-archive", type=Path)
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
        "reference_manifest_sha256": (
            file_hash(arguments.reference_manifest)
            if arguments.reference_manifest is not None else None
        ),
        "diagnostics_archive_sha256": (
            file_hash(arguments.diagnostics_archive)
            if arguments.diagnostics_archive is not None else None
        ),
        "command": (
            "uv run --no-project --offline --python /usr/bin/python3 "
            "reports/report-3/analysis/analyze_results.py "
            f"--manifest {arguments.manifest} --previews {arguments.previews}"
            + (
                f" --reference-manifest {arguments.reference_manifest}"
                if arguments.reference_manifest is not None else ""
            )
            + (
                f" --diagnostics-archive {arguments.diagnostics_archive}"
                if arguments.diagnostics_archive is not None else ""
            )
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
    write_repetition_diagnostics(
        arguments.manifest, arguments.reference_manifest, arguments.previews,
    )
    write_hardware_diagnostics(arguments.diagnostics_archive)
    write_observations(index)
    compare_reference(index, arguments.manifest, arguments.reference_manifest)
    write_artifact_checksums()
    print(json.dumps(validation, indent=2))
    print(f"Saved {len(aggregates)} aggregate records, complete tables and five vector figures.")


if __name__ == "__main__":
    main()
