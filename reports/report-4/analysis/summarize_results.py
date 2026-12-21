"""Summarize the per-instance spread behind the Report 4 final comparison.

Report 3 and the PB1 and PB2 aggregates store medians with minima and maxima only.
This script reads the raw campaign files again and writes quartiles over the
200 instances of each configuration. A timing value of one instance is the
median of its five repetitions, the same reduction as in Report 3 and in
analyze_results.py. Memory and logical counters have one value per instance.
A* is summarized over tasks with a reachable target, the other algorithms
over all tasks, as in the summary figures.

It also writes the spread of the five timing repetitions of one instance,
which separates measurement noise from differences between instances, and
LaTeX tables included by the final comparison chapter. Finally, it fits the
growth exponent k of time and memory against the number of
vertices at a fixed density, and of time against the number of arcs at a
fixed size, a slope in log-log scale, and writes it next to the exponent
predicted by the time or memory complexity from Report 1. Raw files are not
modified.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from statistics import median, quantiles
from typing import Final

from experiment_campaigns import CAMPAIGNS, COUNTERS, SAMPLE_SIZE, TIMING_REPETITIONS

REPOSITORY: Final = Path(__file__).resolve().parents[3]
RESULTS: Final = REPOSITORY / "project" / "results"
REPORT_THREE_VALIDATION: Final = REPOSITORY / "reports" / "report-3" / "data" / "validation.json"
OUTPUT: Final = Path(__file__).resolve().parents[1] / "data" / "summary"
PAIRED_COMPARISONS: Final = Path(__file__).resolve().parents[1] / "data" / "rq" / "paired-comparisons.csv"
PASS_COUNT_METRIC: Final = "iteration_count"
REFERENCE_ARC_ORDER: Final = "RQ1-BF-SRC"
BFS_ARC_ORDER: Final = "RQ1-BF-BFS"
PB1_VERTEX_COUNTS: Final = (25, 50, 100, 250, 500)
PB1_DENSITIES: Final = (0.01, 0.05, 0.20, 0.50, 0.90, 1.0)
RATIO_DECIMALS: Final = 2
# Exponents are fitted on the larger sizes, where fixed per-call costs no longer
# flatten the growth. Fits over all sizes are kept in the CSV for comparison.
GROWTH_VERTEX_COUNTS: Final = (100, 250, 500)
GROWTH_EXAMPLE_VARIANT: Final = "FW-MAT"
GROWTH_EXAMPLE_DENSITY: Final = 1.0
EXPONENT_DECIMALS: Final = 2
# Logarithms in the worked example keep four decimals, so that the rounded
# terms add up to the rounded sums quoted in the report text.
LOGARITHM_DECIMALS: Final = 4
# Descriptive columns of the model tables wrap so that the formulas fit the page.
# The density fit keeps the size fixed. At 500 vertices the target was reachable
# in every task even at 1%, so unlike the size fit it keeps all densities.
DENSITY_GROWTH_VERTEX_COUNT: Final = 500
DENSITY_GROWTH_DENSITIES: Final = (0.01, 0.05, 0.20, 0.50, 0.90, 1.0)
DENSITY_GROWTH_LOWER: Final = (0.01, 0.05, 0.20, 0.50)
DENSITY_GROWTH_UPPER: Final = (0.50, 0.90, 1.0)
DENSITY_FIELDS: Final = (
    "row", "variant", "expected_lower", "expected_upper", "exponent_all",
    "exponent_lower", "exponent_upper",
)
GROWTH_FIELDS: Final = (
    "table", "row", "variants", "metric", "density", "expected_lower", "expected_upper",
    "exponent_100_500", "exponent_25_500",
)
REPORT_THREE: Final = "R3"
RESEARCH_QUESTION_ONE: Final = "rq1"
RESEARCH_QUESTION_TWO: Final = "rq2"
TIME_METRIC: Final = "time_ns"
MEMORY_METRIC: Final = "memory_bytes"
TABLE_VERTEX_COUNT: Final = 500
TABLE_DENSITIES: Final = (0.01, 0.90)
NANOSECONDS_PER_MICROSECOND: Final = 1_000.0
BYTES_PER_KIBIBYTE: Final = 1_024.0
QUARTILE_FIELDS: Final = (
    "source", "vertex_count", "density", "variant", "metric", "instance_count",
    "median", "lower_quartile", "upper_quartile",
)
REPETITION_FIELDS: Final = (
    "source", "vertex_count", "density", "variant", "instance_count",
    "median_relative_range", "upper_quartile_relative_range",
)


@dataclass(frozen=True)
class Summary:
    """Median and quartiles of one metric over the instances of one configuration."""

    source: str
    vertex_count: int
    density: float
    variant: str
    metric: str
    instance_count: int
    median: float
    lower_quartile: float
    upper_quartile: float


@dataclass(frozen=True)
class TableRow:
    """One variant in the summary table, with the source campaign it comes from."""

    task: str
    label: str
    source: str
    variant: str


SUMMARY_ROWS: Final = (
    TableRow("SSSP", "Dijkstra, wybór kopcowy", REPORT_THREE, "DIJK-LST-HEAP"),
    TableRow("SSSP", "Dijkstra, wybór liniowy", REPORT_THREE, "DIJK-LST-LIN"),
    TableRow("SSSP", "Bellman-Ford", REPORT_THREE, "BF-LST"),
    TableRow("SPSP", "A* H100, wybór kopcowy", REPORT_THREE, "AST-LST-HEAP-H100"),
    TableRow("SPSP", "A* H100, wybór liniowy", REPORT_THREE, "AST-LST-LIN-H100"),
    TableRow("SPSP", "A* H000, wybór kopcowy", REPORT_THREE, "AST-LST-HEAP-H000"),
    TableRow("APSP", "Floyd-Warshall", REPORT_THREE, "FW-MAT"),
)
COUNTER_LABELS: Final = {
    "comparison_count": "porównania",
    "update_count": "aktualizacje",
    "datastructure_op_count": "operacje na strukturach",
    "iteration_count": "przejścia po łukach",
    "expanded_vertices_count": "rozwinięte wierzchołki",
}
COUNTER_GROUPS: Final = (
    ("Dijkstra, wybór kopcowy", REPORT_THREE, "DIJK-LST-HEAP",
     ("comparison_count", "update_count", "datastructure_op_count")),
    ("Dijkstra, wybór liniowy", REPORT_THREE, "DIJK-LST-LIN",
     ("comparison_count", "update_count", "datastructure_op_count")),
    ("Bellman-Ford", REPORT_THREE, "BF-LST",
     ("iteration_count", "comparison_count", "update_count", "datastructure_op_count")),
    ("A* H100, wybór kopcowy", REPORT_THREE, "AST-LST-HEAP-H100",
     ("expanded_vertices_count", "comparison_count", "update_count",
      "datastructure_op_count")),
    ("A* H000, wybór kopcowy", REPORT_THREE, "AST-LST-HEAP-H000",
     ("expanded_vertices_count", "comparison_count", "update_count",
      "datastructure_op_count")),
    ("Floyd-Warshall", REPORT_THREE, "FW-MAT",
     ("comparison_count", "update_count", "datastructure_op_count")),
)


def read_csv(path: Path) -> list[dict[str, str]]:
    """Read one raw or derived CSV file."""
    with path.open(newline="", encoding="utf-8") as source:
        return list(csv.DictReader(source))


def scenario_directories(campaign_directory: Path) -> list[Path]:
    """Return the run directory inside every scenario directory of a campaign."""
    runs: list[Path] = []
    for scenario in sorted(campaign_directory.glob("scenario_*")):
        inner = [path for path in scenario.iterdir() if path.is_dir()]
        if len(inner) != 1:
            raise ValueError(f"{scenario}: expected exactly one run directory")
        runs.append(inner[0])
    return runs


def is_target_dependent(variant: str) -> bool:
    """Tell whether the variant answers a single-pair query and uses the reachable cohort."""
    return variant.startswith("AST-")


def read_campaign(
    campaign_directory: Path,
    kind: str,
) -> dict[tuple[int, float, str, str], dict[int, list[float]]]:
    """Group raw values by configuration, variant, metric and problem.

    Failed rows are rejected rather than skipped, so a summary never hides a
    missing measurement.
    """
    grouped: dict[tuple[int, float, str, str], dict[int, list[float]]] = defaultdict(
        lambda: defaultdict(list),
    )
    for run in scenario_directories(campaign_directory):
        metadata = read_csv(run / "metadata.csv")[0]
        vertex_count = int(metadata["vertex_count"])
        density = float(metadata["density"])
        reachable = {
            int(row["problem_id"]) for row in read_csv(run / "problems.csv")
            if row["destination_accessible"] == "true"
        }
        for row in read_csv(run / "measurements.csv"):
            if row["success"] != "true":
                raise ValueError(f"{run}: failed measurement for {row['algorithm_id']}")
            problem_id = int(row["problem_id"])
            variant = row["algorithm_id"]
            if is_target_dependent(variant) and problem_id not in reachable:
                continue
            if kind == "logic":
                for counter in COUNTERS:
                    if row[counter]:
                        grouped[(vertex_count, density, variant, counter)][problem_id].append(
                            float(row[counter]),
                        )
            else:
                metric = TIME_METRIC if kind == "performance" else MEMORY_METRIC
                grouped[(vertex_count, density, variant, metric)][problem_id].append(
                    float(row["value"]),
                )
    return grouped


def summarize(
    source: str,
    grouped: dict[tuple[int, float, str, str], dict[int, list[float]]],
) -> tuple[list[Summary], list[dict[str, str | int | float]]]:
    """Reduce repetitions per instance, then compute quartiles over instances."""
    summaries: list[Summary] = []
    repetition_spread: list[dict[str, str | int | float]] = []
    for (vertex_count, density, variant, metric), problems in sorted(grouped.items()):
        expected = TIMING_REPETITIONS if metric == TIME_METRIC else 1
        if any(len(values) != expected for values in problems.values()):
            raise ValueError(f"{variant} {metric}: unexpected number of repetitions")
        if not is_target_dependent(variant) and len(problems) != SAMPLE_SIZE:
            raise ValueError(f"{variant} {metric}: incomplete sample")
        per_instance = [median(values) for values in problems.values()]
        if len(per_instance) == 1:
            lower = upper = per_instance[0]
        else:
            lower, _, upper = quantiles(per_instance, n=4)
        summaries.append(Summary(
            source, vertex_count, density, variant, metric, len(per_instance),
            median(per_instance), lower, upper,
        ))
        if metric == TIME_METRIC:
            relative_ranges = [
                (max(values) - min(values)) / median(values) for values in problems.values()
            ]
            upper_range = (
                relative_ranges[0] if len(relative_ranges) == 1
                else quantiles(relative_ranges, n=4)[2]
            )
            repetition_spread.append({
                "source": source, "vertex_count": vertex_count, "density": density,
                "variant": variant, "instance_count": len(relative_ranges),
                "median_relative_range": median(relative_ranges),
                "upper_quartile_relative_range": upper_range,
            })
    return summaries, repetition_spread


def report_three_directories() -> dict[str, Path]:
    """Use exactly the campaign directories validated by Report 3."""
    validation = json.loads(REPORT_THREE_VALIDATION.read_text(encoding="utf-8"))
    return {
        kind: REPOSITORY / details["directory"]
        for kind, details in validation["campaigns"].items()
    }


def load_summaries() -> tuple[list[Summary], list[dict[str, str | int | float]]]:
    """Summarize the three Report 3 campaigns and the PB1 and PB2 campaigns."""
    sources = [
        (REPORT_THREE, kind, directory)
        for kind, directory in report_three_directories().items()
    ] + [
        (suite, kind, RESULTS / directory)
        for (suite, kind), directory in CAMPAIGNS.items()
        if suite in (RESEARCH_QUESTION_ONE, RESEARCH_QUESTION_TWO)
    ]
    summaries: list[Summary] = []
    spread: list[dict[str, str | int | float]] = []
    for source, kind, directory in sources:
        campaign_summaries, campaign_spread = summarize(
            source, read_campaign(directory, kind),
        )
        summaries.extend(campaign_summaries)
        spread.extend(campaign_spread)
    return summaries, spread


def check_against_report_three(summaries: list[Summary]) -> None:
    """Confirm that the recomputed medians equal the published Report 3 medians."""
    campaign_of = {TIME_METRIC: "performance", MEMORY_METRIC: "memory"}
    published: dict[tuple[str, int, float, str, str], float] = {}
    for row in read_csv(REPOSITORY / "reports" / "report-3" / "data" / "aggregates.csv"):
        cohort = "reachable" if is_target_dependent(row["algorithm_id"]) else "all"
        if row["cohort"] != cohort:
            continue
        metric = row["metric"]
        campaign = row["campaign"]
        key_metric = (
            {"performance": TIME_METRIC, "memory": MEMORY_METRIC}[campaign]
            if metric == "value" else metric
        )
        published[(campaign, int(row["vertex_count"]), float(row["density"]),
                   row["algorithm_id"], key_metric)] = float(row["median"])
    for summary in summaries:
        if summary.source != REPORT_THREE:
            continue
        campaign = campaign_of.get(summary.metric, "logic")
        expected = published[(campaign, summary.vertex_count, summary.density,
                              summary.variant, summary.metric)]
        if expected != summary.median:
            raise ValueError(f"Median differs from Report 3 for {summary}")


def write_csv(path: Path, fields: tuple[str, ...], rows: list[dict[str, object]]) -> None:
    """Write one derived CSV file with a fixed column order."""
    with path.open("w", newline="", encoding="utf-8") as target:
        writer = csv.DictWriter(target, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def polish_number(value: float, decimals: int) -> str:
    """Format a number with a decimal comma and thin spaces between thousands.

    A value that rounds to zero is written without a minus sign. A negative
    value gets a typographic minus, which works in text and in math mode.
    """
    if round(value, decimals) == 0:
        value = 0.0
    text = f"{value:,.{decimals}f}"
    text = text.replace(",", "\\,").replace(".", "{,}")
    return text.replace("-", "\\ensuremath{-}", 1)


def significant(value: float) -> str:
    """Show about three significant digits, as on the summary maps."""
    if value < 10:
        return polish_number(value, 2)
    if value < 100:
        return polish_number(value, 1)
    return polish_number(value, 0)


def spread_cell(summary: Summary, divisor: float) -> str:
    """Write a median with its quartiles below it, so that columns stay narrow."""
    return (
        "\\begin{tabular}[c]{@{}r@{}}"
        f"{significant(summary.median / divisor)}\\\\"
        f"{{\\scriptsize {significant(summary.lower_quartile / divisor)}--"
        f"{significant(summary.upper_quartile / divisor)}}}"
        "\\end{tabular}"
    )


def summary_table(index: dict[tuple[str, int, float, str, str], Summary]) -> str:
    """Build the table of medians and quartiles of time and memory."""
    lines = [
        "\\begin{table}[H]",
        "\\centering",
        "\\caption{Zestawienie zbiorcze dla 500 wierzchołków i~gęstości 1\\% oraz 90\\%. "
        "W~każdej komórce podano medianę, a~pod nią kwartyl dolny i~górny z~200 instancji, "
        "dla A* z~zadań z~osiągalnym celem, których przy tym rozmiarze było 200. "
        "Warianty Dijkstry, Bellmana-Forda i~A* działają na liście sąsiedztwa. "
        "Pomiar pamięci nie obejmuje wejściowej reprezentacji grafu.}",
        "\\label{tab:r4-summary}",
        "\\begingroup\\small\\setlength{\\tabcolsep}{4pt}",
        "\\begin{tabular}{@{}llrrrr@{}}",
        "\\toprule",
        "& & \\multicolumn{2}{c}{Czas [$\\mu$s]} & \\multicolumn{2}{c}{Pamięć [KiB]} \\\\",
        "\\cmidrule(lr){3-4}\\cmidrule(l){5-6}",
        "Zadanie & Wariant & 1\\% & 90\\% & 1\\% & 90\\% \\\\",
        "\\midrule",
    ]
    previous_task = ""
    for row in SUMMARY_ROWS:
        if previous_task and row.task != previous_task:
            lines.append("\\addlinespace")
        cells = [row.task if row.task != previous_task else "", row.label]
        for metric, divisor in ((TIME_METRIC, NANOSECONDS_PER_MICROSECOND),
                                (MEMORY_METRIC, BYTES_PER_KIBIBYTE)):
            for density in TABLE_DENSITIES:
                summary = index[(row.source, TABLE_VERTEX_COUNT, density, row.variant, metric)]
                cells.append(spread_cell(summary, divisor))
        lines.append(" & ".join(cells) + " \\\\")
        previous_task = row.task
    lines += ["\\bottomrule", "\\end{tabular}", "\\endgroup", "\\end{table}", ""]
    return "\n".join(lines)


def counter_table(index: dict[tuple[str, int, float, str, str], Summary]) -> str:
    """Build the table of median logical counters for every algorithm."""
    lines = [
        "\\begin{table}[H]",
        "\\centering",
        "\\caption{Mediany liczników logicznych dla 500 wierzchołków i~gęstości 1\\% oraz 90\\%. "
        "Warianty Dijkstry, Bellmana-Forda i~A* działają na liście sąsiedztwa. "
        "Liczniki obejmują jawnie oznaczone czynności algorytmu, nie wszystkie operacje "
        "wewnątrz iteratorów i~kopca. Wartości dla pozostałych konfiguracji i~wariantów "
        "zawiera dodatek~A Raportu~3.}",
        "\\label{tab:r4-counters}",
        "\\begingroup\\small",
        "\\begin{tabular}{@{}llrr@{}}",
        "\\toprule",
        "Wariant & Licznik & 1\\% & 90\\% \\\\",
        "\\midrule",
    ]
    for group_index, (label, source, variant, metrics) in enumerate(COUNTER_GROUPS):
        if group_index:
            lines.append("\\addlinespace")
        for metric_index, metric in enumerate(metrics):
            cells = [label if metric_index == 0 else "", COUNTER_LABELS[metric]]
            for density in TABLE_DENSITIES:
                value = index[(source, TABLE_VERTEX_COUNT, density, variant, metric)].median
                cells.append(polish_number(value, 0 if value == int(value) else 1))
            lines.append(" & ".join(cells) + " \\\\")
    lines += ["\\bottomrule", "\\end{tabular}", "\\endgroup", "\\end{table}", ""]
    return "\n".join(lines)


def bfs_pass_ratio_table() -> str:
    """Build the table of paired pass-count ratios of the BFS order to the reference order."""
    ratios: dict[tuple[int, float], dict[str, str]] = {}
    for row in read_csv(PAIRED_COMPARISONS):
        if (row["metric"] == PASS_COUNT_METRIC and row["numerator_variant"] == BFS_ARC_ORDER
                and row["denominator_variant"] == REFERENCE_ARC_ORDER):
            if int(row["instance_count"]) != SAMPLE_SIZE:
                raise ValueError("A pass-count comparison does not cover all instances")
            ratios[(int(row["vertex_count"]), float(row["density"]))] = row
    lines = [
        "\\begin{table}[H]",
        "\\centering",
        "\\caption{Kampania PB1: sparowane ilorazy liczby przejść kolejności BFS do liczby "
        "przejść kolejności odniesienia. W~każdej komórce podano medianę, a~pod nią kwartyl "
        "dolny i~górny z~200 grafów. Iloraz $0{,}67$ oznacza na przykład 2 przejścia zamiast 3, "
        "a~iloraz 1 brak zmiany.}",
        "\\label{tab:r4-rq1-bfs-pass-ratio}",
        "\\begingroup\\small",
        "\\begin{tabular}{@{}r" + "r" * len(PB1_DENSITIES) + "@{}}",
        "\\toprule",
        "& \\multicolumn{" + str(len(PB1_DENSITIES)) + "}{c}{Gęstość} \\\\",
        "\\cmidrule(l){2-" + str(len(PB1_DENSITIES) + 1) + "}",
        "Wierzchołki & " + " & ".join(f"{density * 100:g}\\%" for density in PB1_DENSITIES)
        + " \\\\",
        "\\midrule",
    ]
    for vertex_count in PB1_VERTEX_COUNTS:
        cells = [str(vertex_count)]
        for density in PB1_DENSITIES:
            row = ratios[(vertex_count, density)]
            cells.append(
                "\\begin{tabular}[c]{@{}r@{}}"
                f"{polish_number(float(row['median_ratio']), RATIO_DECIMALS)}\\\\"
                f"{{\\scriptsize {polish_number(float(row['lower_quartile']), RATIO_DECIMALS)}--"
                f"{polish_number(float(row['upper_quartile']), RATIO_DECIMALS)}}}"
                "\\end{tabular}"
            )
        lines.append(" & ".join(cells) + " \\\\")
    lines += ["\\bottomrule", "\\end{tabular}", "\\endgroup", "\\end{table}", ""]
    return "\n".join(lines)


@dataclass(frozen=True)
class GrowthModel:
    """Time and memory complexity of one variant family from Report 1.

    Every term is a power ``|V|^a (log |V|)^b`` written as the pair ``(a, b)``,
    after substituting |E| = rho |V|^2. At a fixed |V| the time terms depend
    on the arc count only through the power of |E| they contain, listed in
    ``time_arc_powers``. A formula with several terms has
    unknown constants, so it bounds the expected exponent from both sides
    instead of fixing it.
    """

    representation: str
    selection: str
    time_complexity: str
    time_substituted: str
    time_terms: tuple[tuple[int, int], ...]
    time_arc_powers: tuple[int, ...]
    memory_complexity: str
    memory_substituted: str
    memory_terms: tuple[tuple[int, int], ...]


@dataclass(frozen=True)
class GrowthRow:
    """One row of a measured-exponent table and the variants it stands for."""

    label: str
    model: GrowthModel
    variants: tuple[str, ...]
    metric: str


def fitted_exponent(sizes: tuple[int, ...], values: list[float]) -> float:
    """Return the least-squares slope of ln(value) against ln(size).

    A quantity growing like c size^k forms a straight line of slope k in this
    plot, so the slope estimates k. The base of the logarithm cancels out.
    The size is the number of vertices, or the number of arcs at a fixed |V|.
    """
    xs = [math.log(size) for size in sizes]
    ys = [math.log(value) for value in values]
    mean_x = sum(xs) / len(xs)
    mean_y = sum(ys) / len(ys)
    covariance = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    variance = sum((x - mean_x) ** 2 for x in xs)
    return covariance / variance


def logarithm_contribution() -> float:
    """Return the exponent that one factor log |V| adds over the fitted sizes."""
    return fitted_exponent(
        GROWTH_VERTEX_COUNTS,
        [math.log(vertex_count) for vertex_count in GROWTH_VERTEX_COUNTS],
    )


def expected_range(terms: tuple[tuple[int, int], ...]) -> tuple[float, float]:
    """Bound the expected exponent by the weakest and the strongest term."""
    kappa = logarithm_contribution()
    exponents = [power + log_power * kappa for power, log_power in terms]
    return min(exponents), max(exponents)


def range_text(bounds: tuple[float, float]) -> str:
    """Write an expected exponent, or its range when the terms differ."""
    lower, upper = bounds
    if round(lower, EXPONENT_DECIMALS) == round(upper, EXPONENT_DECIMALS):
        return polish_number(lower, EXPONENT_DECIMALS)
    return (f"{polish_number(lower, EXPONENT_DECIMALS)}--"
            f"{polish_number(upper, EXPONENT_DECIMALS)}")


LINEAR_SELECTION: Final = GrowthModel(
    "lista lub macierz", "liniowy",
    "$O(|V|^2)$", "$|V|^2$", ((2, 0),), (0,),
    "$O(|V|)$", "$|V|$", ((1, 0),),
)
MATRIX_HEAP: Final = GrowthModel(
    "macierz", "kopcowy",
    "$O(|V|^2 + |E|\\log|V|)$", "$|V|^2 + \\rho|V|^2\\log|V|$", ((2, 0), (2, 1)), (0, 1),
    "$O(|V| + |E|)$", "$|V| + \\rho|V|^2$", ((1, 0), (2, 0)),
)
LIST_HEAP: Final = GrowthModel(
    "lista", "kopcowy",
    "$O((|V| + |E|)\\log|V|)$", "$|V|\\log|V| + \\rho|V|^2\\log|V|$", ((1, 1), (2, 1)), (0, 1),
    "$O(|V| + |E|)$", "$|V| + \\rho|V|^2$", ((1, 0), (2, 0)),
)
BELLMAN_FORD_LIST: Final = GrowthModel(
    "lista", "--",
    "$O(|V||E|)$", "$\\rho|V|^3$", ((3, 0),), (1,),
    "$O(|V|)$", "$|V|$", ((1, 0),),
)
BELLMAN_FORD_MATRIX: Final = GrowthModel(
    "macierz", "--",
    "$O(|V|^3)$", "$|V|^3$", ((3, 0),), (0,),
    "$O(|V|)$", "$|V|$", ((1, 0),),
)
FLOYD_WARSHALL: Final = GrowthModel(
    "macierz", "--",
    "$O(|V|^3)$", "$|V|^3$", ((3, 0),), (0,),
    "$O(|V|^2)$", "$|V|^2$", ((2, 0),),
)
GROWTH_MODELS: Final = (
    ("Dijkstra i~A*", LINEAR_SELECTION),
    ("", MATRIX_HEAP),
    ("", LIST_HEAP),
    ("Bellman-Ford", BELLMAN_FORD_LIST),
    ("", BELLMAN_FORD_MATRIX),
    ("Floyd-Warshall", FLOYD_WARSHALL),
)
SELECTION_LABELS: Final = {"LIN": "wybór liniowy", "HEAP": "wybór kopcowy"}
REPRESENTATION_LABELS: Final = {"LST": "lista", "MAT": "macierz"}
REPRESENTATIONS: Final = ("MAT", "LST")
HEURISTIC_SCALES: Final = ("H000", "H025", "H050", "H075", "H100")


def model_of(variant: str) -> GrowthModel:
    """Return the theoretical model of a Report 3 variant."""
    if variant == "FW-MAT":
        return FLOYD_WARSHALL
    if variant.startswith("BF-"):
        return BELLMAN_FORD_LIST if variant == "BF-LST" else BELLMAN_FORD_MATRIX
    representation, selection = variant.split("-")[1:3]
    if selection == "LIN":
        return LINEAR_SELECTION
    return LIST_HEAP if representation == "LST" else MATRIX_HEAP


def variant_families() -> list[tuple[str, dict[str, str]]]:
    """List the Report 3 variant families, each with its matrix and list variant.

    A family differs only by representation, so its two variants may share one
    table row when their medians agree. Floyd-Warshall has a matrix variant only.
    """
    families: list[tuple[str, dict[str, str]]] = []
    for selection in ("LIN", "HEAP"):
        families.append((f"Dijkstra, {SELECTION_LABELS[selection]}", {
            representation: f"DIJK-{representation}-{selection}"
            for representation in REPRESENTATIONS
        }))
    families.append(("Bellman-Ford", {
        representation: f"BF-{representation}" for representation in REPRESENTATIONS
    }))
    families.append(("Floyd-Warshall", {"MAT": "FW-MAT"}))
    for selection in ("LIN", "HEAP"):
        for scale in HEURISTIC_SCALES:
            families.append((f"A*, {SELECTION_LABELS[selection]}, {scale}", {
                representation: f"AST-{representation}-{selection}-{scale}"
                for representation in REPRESENTATIONS
            }))
    return families


def medians_agree(
    index: dict[tuple[str, int, float, str, str], Summary],
    variants: tuple[str, ...],
    metric: str,
) -> bool:
    """Tell whether variants have equal medians in every fitted configuration."""
    return all(
        len({index[(REPORT_THREE, vertex_count, density, variant, metric)].median
             for variant in variants}) == 1
        for vertex_count in PB1_VERTEX_COUNTS
        for density in PB1_DENSITIES
    )


def family_rows(
    index: dict[tuple[str, int, float, str, str], Summary],
    metric: str,
) -> tuple[GrowthRow, ...]:
    """Build one row per family, or one per representation where medians differ."""
    rows: list[GrowthRow] = []
    for label, variants_by_representation in variant_families():
        variants = tuple(variants_by_representation.values())
        if medians_agree(index, variants, metric):
            model = model_of(variants[0])
            # Merged rows appear only in the memory table, so their memory models must agree.
            if len({model_of(variant).memory_terms for variant in variants}) != 1:
                raise ValueError(f"{label}: merged variants have different memory models")
            rows.append(GrowthRow(label, model, variants, metric))
            continue
        algorithm, _, details = label.partition(", ")
        for representation, variant in variants_by_representation.items():
            row_label = ", ".join(part for part in (
                algorithm, REPRESENTATION_LABELS[representation], details) if part)
            rows.append(GrowthRow(row_label, model_of(variant), (variant,), metric))
    return tuple(rows)


def time_growth_rows() -> tuple[GrowthRow, ...]:
    """List every Report 3 variant, one row each, for the time exponents."""
    rows: list[GrowthRow] = []
    for representation in REPRESENTATIONS:
        for selection in ("LIN", "HEAP"):
            variant = f"DIJK-{representation}-{selection}"
            rows.append(GrowthRow(
                f"Dijkstra, {REPRESENTATION_LABELS[representation]}, "
                f"{SELECTION_LABELS[selection]}",
                model_of(variant), (variant,), TIME_METRIC,
            ))
    for variant, label in (("BF-MAT", "macierz"), ("BF-LST", "lista")):
        rows.append(GrowthRow(f"Bellman-Ford, {label}", model_of(variant), (variant,),
                              TIME_METRIC))
    rows.append(GrowthRow("Floyd-Warshall, macierz", FLOYD_WARSHALL, ("FW-MAT",),
                          TIME_METRIC))
    for representation in REPRESENTATIONS:
        for selection in ("LIN", "HEAP"):
            for scale in HEURISTIC_SCALES:
                variant = f"AST-{representation}-{selection}-{scale}"
                rows.append(GrowthRow(
                    f"A*, {REPRESENTATION_LABELS[representation]}, "
                    f"{SELECTION_LABELS[selection]}, {scale}",
                    model_of(variant), (variant,), TIME_METRIC,
                ))
    return tuple(rows)


def measured_exponent(
    index: dict[tuple[str, int, float, str, str], Summary],
    row: GrowthRow,
    density: float,
    vertex_counts: tuple[int, ...],
) -> float:
    """Fit k to the Report 3 medians of one row, checking that merged variants agree."""
    series = [
        [index[(REPORT_THREE, vertex_count, density, variant, row.metric)].median
         for vertex_count in vertex_counts]
        for variant in row.variants
    ]
    if any(values != series[0] for values in series[1:]):
        raise ValueError(f"{row.label}: merged variants have different medians")
    return fitted_exponent(vertex_counts, series[0])


def growth_exponent_records(
    index: dict[tuple[str, int, float, str, str], Summary],
) -> list[dict[str, object]]:
    """Collect every fitted exponent, on 100-500 vertices and on all sizes."""
    records: list[dict[str, object]] = []
    tables = (
        ("time", time_growth_rows()),
        ("memory", family_rows(index, MEMORY_METRIC)),
    )
    for table, rows in tables:
        for row in rows:
            terms = row.model.time_terms if table == "time" else row.model.memory_terms
            lower, upper = expected_range(terms)
            for density in PB1_DENSITIES:
                records.append({
                    "table": table, "row": row.label, "variants": " ".join(row.variants),
                    "metric": row.metric, "density": density,
                    "expected_lower": round(lower, 4), "expected_upper": round(upper, 4),
                    "exponent_100_500": round(
                        measured_exponent(index, row, density, GROWTH_VERTEX_COUNTS), 4),
                    "exponent_25_500": round(
                        measured_exponent(index, row, density, PB1_VERTEX_COUNTS), 4),
                })
    return records


def arc_count(vertex_count: int, density: float) -> int:
    """Return the number of arcs the Report 1 generator creates."""
    return math.ceil(density * vertex_count * (vertex_count - 1))


def density_exponent_records(
    index: dict[tuple[str, int, float, str, str], Summary],
) -> list[dict[str, object]]:
    """Fit k of time against |E| at a fixed number of vertices.

    Besides the whole density range, the lower and the upper half are fitted
    separately, because a single slope hides a rise followed by a fall.
    """
    ranges = {
        "exponent_all": DENSITY_GROWTH_DENSITIES,
        "exponent_lower": DENSITY_GROWTH_LOWER,
        "exponent_upper": DENSITY_GROWTH_UPPER,
    }
    records: list[dict[str, object]] = []
    for row in time_growth_rows():
        variant = row.variants[0]
        lower, upper = (min(row.model.time_arc_powers), max(row.model.time_arc_powers))
        record: dict[str, object] = {
            "row": row.label, "variant": variant,
            "expected_lower": lower, "expected_upper": upper,
        }
        for field, densities in ranges.items():
            arcs = tuple(arc_count(DENSITY_GROWTH_VERTEX_COUNT, density)
                         for density in densities)
            times = [index[(REPORT_THREE, DENSITY_GROWTH_VERTEX_COUNT, density, variant,
                            TIME_METRIC)].median for density in densities]
            record[field] = round(fitted_exponent(arcs, times), 4)
        records.append(record)
    return records


def density_exponent_table(records: list[dict[str, object]]) -> str:
    """Build the table of time exponents against the number of arcs."""
    lines = [
        "\\begin{table}[H]",
        "\\centering",
        "\\caption{Wykładnik $k$ wzrostu mediany czasu względem gęstości, czyli liczby "
        f"łuków, przy {DENSITY_GROWTH_VERTEX_COUNT} wierzchołkach, w~kampanii Raportu~3. "
        "Oczekiwane $k$ wynika ze złożoności czasowej z~Raportu~1 przy stałej liczbie "
        "wierzchołków. Czas dopasowano do~całego zakresu gęstości oraz osobno do~jego dolnej "
        "i~górnej połowy.}",
        "\\label{tab:r4-density-exponents}",
        "\\begingroup\\small\\setlength{\\tabcolsep}{4pt}",
        "\\begin{tabular}{@{}lrrrr@{}}",
        "\\toprule",
        "& & \\multicolumn{3}{c}{Zmierzone $k$ przy gęstości} \\\\",
        "\\cmidrule(l){3-5}",
        "Wariant & Oczekiwane $k$ & "
        + " & ".join(density_range_label(densities) for densities in (
            DENSITY_GROWTH_DENSITIES, DENSITY_GROWTH_LOWER, DENSITY_GROWTH_UPPER))
        + " \\\\",
        "\\midrule",
    ]
    previous_algorithm = ""
    for record in records:
        algorithm = str(record["row"]).split(",")[0]
        if previous_algorithm and algorithm != previous_algorithm:
            lines.append("\\addlinespace")
        previous_algorithm = algorithm
        expected = range_text((float(record["expected_lower"]),
                               float(record["expected_upper"])))
        lines.append(" & ".join([str(record["row"]), expected] + [
            polish_number(float(record[field]), EXPONENT_DECIMALS)
            for field in ("exponent_all", "exponent_lower", "exponent_upper")
        ]) + " \\\\")
    lines += ["\\bottomrule", "\\end{tabular}", "\\endgroup", "\\end{table}", ""]
    return "\n".join(lines)


def density_range_label(densities: tuple[float, ...]) -> str:
    """Write a density range as a column header, for example 5--100\\%."""
    return f"{densities[0] * 100:g}--{densities[-1] * 100:g}\\%"


def complexity_table(kind: str, caption: str, label: str) -> str:
    """Build the table of Report 1 complexities and the exponents they predict."""
    lines = [
        "\\begin{table}[H]",
        "\\centering",
        f"\\caption{{{caption}}}",
        f"\\label{{{label}}}",
        "\\begingroup\\small\\setlength{\\tabcolsep}{2.5pt}",
        "\\begin{tabular}{@{}llccr@{}}",
        "\\toprule",
        "Reprezentacja & Wybór wierzchołka & Złożoność & Po podstawieniu "
        "& Oczekiwane $k$ \\\\",
        "\\midrule",
    ]
    # The algorithm name heads its group of rows instead of taking a column.
    for algorithm, model in GROWTH_MODELS:
        if algorithm:
            if lines[-1] != "\\midrule":
                lines.append("\\addlinespace")
            lines.append(f"\\multicolumn{{5}}{{@{{}}l}}{{\\textit{{{algorithm}}}}} \\\\")
        if kind == "time":
            cells = [model.time_complexity, model.time_substituted, model.time_terms]
        else:
            cells = [model.memory_complexity, model.memory_substituted, model.memory_terms]
        lines.append(" & ".join([
            model.representation, model.selection, str(cells[0]), str(cells[1]),
            range_text(expected_range(cells[2])),
        ]) + " \\\\")
    lines += ["\\bottomrule", "\\end{tabular}", "\\endgroup", "\\end{table}", ""]
    return "\n".join(lines)


def growth_model_table() -> str:
    """Build the table of time complexities and the exponents they predict."""
    return complexity_table(
        "time",
        "Złożoność czasowa z~Raportu~1, jej postać po podstawieniu "
        "$|E| \\approx \\rho|V|^2$ i~oczekiwany wykładnik $k$ dla rozmiarów od~100 "
        "do~500 wierzchołków.",
        "tab:r4-growth-models",
    )


def memory_model_table() -> str:
    """Build the table of memory complexities and the exponents they predict."""
    return complexity_table(
        "memory",
        "Złożoność pamięciowa z~Raportu~1, jej postać po podstawieniu "
        "$|E| \\approx \\rho|V|^2$ i~oczekiwany wykładnik $k$.",
        "tab:r4-memory-models",
    )


def growth_example_table(index: dict[tuple[str, int, float, str, str], Summary]) -> str:
    """Show every step of one exponent fit, for Floyd-Warshall on complete graphs."""
    times = [
        index[(REPORT_THREE, vertex_count, GROWTH_EXAMPLE_DENSITY, GROWTH_EXAMPLE_VARIANT,
               TIME_METRIC)].median
        for vertex_count in GROWTH_VERTEX_COUNTS
    ]
    xs = [math.log(vertex_count) for vertex_count in GROWTH_VERTEX_COUNTS]
    ys = [math.log(time) for time in times]
    mean_x = sum(xs) / len(xs)
    mean_y = sum(ys) / len(ys)
    lines = [
        "\\begin{table}[H]",
        "\\centering",
        "\\caption{Obliczenie wykładnika $k$ dla algorytmu Floyda-Warshalla przy gęstości "
        "100\\%. Czas to mediana z~200 instancji w~kampanii Raportu~3. Wykładnik jest ilorazem "
        "sum z~dwóch ostatnich kolumn.}",
        "\\label{tab:r4-growth-example}",
        "\\begingroup\\small",
        "\\begin{tabular}{@{}rrrrrr@{}}",
        "\\toprule",
        "$|V|$ & Czas [$\\mu$s] & $x = \\ln|V|$ & $y = \\ln t$ & "
        "$(x-\\bar{x})(y-\\bar{y})$ & $(x-\\bar{x})^2$ \\\\",
        "\\midrule",
    ]
    covariance = variance = 0.0
    for vertex_count, time, x, y in zip(GROWTH_VERTEX_COUNTS, times, xs, ys):
        product = (x - mean_x) * (y - mean_y)
        square = (x - mean_x) ** 2
        covariance += product
        variance += square
        lines.append(" & ".join([
            str(vertex_count), polish_number(time / NANOSECONDS_PER_MICROSECOND, 1),
            polish_number(x, LOGARITHM_DECIMALS), polish_number(y, LOGARITHM_DECIMALS),
            polish_number(product, LOGARITHM_DECIMALS),
            polish_number(square, LOGARITHM_DECIMALS),
        ]) + " \\\\")
    lines += [
        "\\midrule",
        f"\\multicolumn{{4}}{{@{{}}l}}{{Suma, $k = {polish_number(covariance, LOGARITHM_DECIMALS)} / "
        f"{polish_number(variance, LOGARITHM_DECIMALS)} = "
        f"{polish_number(covariance / variance, EXPONENT_DECIMALS)}$}} & "
        f"{polish_number(covariance, LOGARITHM_DECIMALS)} & "
        f"{polish_number(variance, LOGARITHM_DECIMALS)} \\\\",
        "\\bottomrule", "\\end{tabular}", "\\endgroup", "\\end{table}", "",
    ]
    return "\n".join(lines)


def growth_exponent_table(
    records: list[dict[str, object]],
    table: str,
    caption: str,
    label: str,
) -> str:
    """Build one table of measured exponents, rows by variant and columns by density."""
    lines = [
        "\\begin{table}[H]",
        "\\centering",
        f"\\caption{{{caption}}}",
        f"\\label{{{label}}}",
        "\\begingroup\\small\\setlength{\\tabcolsep}{4pt}",
    ]
    selected = [record for record in records if record["table"] == table]
    lines += [
        "\\begin{tabular}{@{}lr" + "r" * len(PB1_DENSITIES) + "@{}}",
        "\\toprule",
        "& & \\multicolumn{" + str(len(PB1_DENSITIES))
        + "}{c}{Zmierzone $k$ przy gęstości} \\\\",
        "\\cmidrule(l){3-" + str(len(PB1_DENSITIES) + 2) + "}",
        "Wariant & Oczekiwane $k$ & "
        + " & ".join(f"{density * 100:g}\\%" for density in PB1_DENSITIES) + " \\\\",
        "\\midrule",
    ]
    previous_algorithm = ""
    for start in range(0, len(selected), len(PB1_DENSITIES)):
        group = selected[start:start + len(PB1_DENSITIES)]
        row_label = str(group[0]["row"])
        algorithm = row_label.split(",")[0]
        if previous_algorithm and algorithm != previous_algorithm:
            lines.append("\\addlinespace")
        previous_algorithm = algorithm
        cells = [row_label, range_text((float(group[0]["expected_lower"]),
                                        float(group[0]["expected_upper"])))] + [
            polish_number(float(record["exponent_100_500"]), EXPONENT_DECIMALS)
            for record in group
        ]
        lines.append(" & ".join(cells) + " \\\\")
    lines += ["\\bottomrule", "\\end{tabular}", "\\endgroup", "\\end{table}", ""]
    return "\n".join(lines)


def growth_time_table(records: list[dict[str, object]]) -> str:
    """Build the table of measured time exponents of every Report 3 variant."""
    return growth_exponent_table(
        records, "time",
        "Wykładnik $k$ wzrostu mediany czasu względem liczby wierzchołków, dopasowany do "
        "rozmiarów 100, 250 i~500 przy stałej gęstości, w~kampanii Raportu~3. Dla A* "
        "uwzględniono zadania z~osiągalnym celem, a~oczekiwane $k$ jest ograniczeniem górnym.",
        "tab:r4-growth-time",
    )


def growth_memory_table(records: list[dict[str, object]]) -> str:
    """Build the table of measured memory exponents."""
    return growth_exponent_table(
        records, "memory",
        "Wykładnik $k$ wzrostu mediany szczytowej pamięci pomocniczej i~wynikowej względem "
        "liczby wierzchołków, dopasowany jak w~tabeli~\\ref{tab:r4-growth-time}. Jeden "
        "wiersz obejmuje listę i~macierz tam, gdzie ich mediany są równe.",
        "tab:r4-growth-memory",
    )


def main() -> None:
    """Recompute the spread, check it against Report 3 and write the derived files."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT,
                        help="destination for derived CSV and LaTeX files")
    arguments = parser.parse_args()
    summaries, spread = load_summaries()
    check_against_report_three(summaries)
    arguments.output.mkdir(parents=True, exist_ok=True)
    write_csv(arguments.output / "quartiles.csv", QUARTILE_FIELDS,
              [summary.__dict__ for summary in summaries])
    write_csv(arguments.output / "timing-repetition-spread.csv", REPETITION_FIELDS, spread)
    index = {
        (summary.source, summary.vertex_count, summary.density, summary.variant,
         summary.metric): summary
        for summary in summaries
    }
    (arguments.output / "summary-table.tex").write_text(summary_table(index), encoding="utf-8")
    (arguments.output / "counter-table.tex").write_text(counter_table(index), encoding="utf-8")
    (arguments.output / "rq1-bfs-pass-ratio-table.tex").write_text(
        bfs_pass_ratio_table(), encoding="utf-8",
    )
    growth_records = growth_exponent_records(index)
    write_csv(arguments.output / "growth-exponents.csv", GROWTH_FIELDS, growth_records)
    (arguments.output / "growth-model-table.tex").write_text(
        growth_model_table(), encoding="utf-8",
    )
    density_records = density_exponent_records(index)
    write_csv(arguments.output / "density-exponents.csv", DENSITY_FIELDS, density_records)
    (arguments.output / "density-exponent-table.tex").write_text(
        density_exponent_table(density_records), encoding="utf-8",
    )
    (arguments.output / "growth-memory-model-table.tex").write_text(
        memory_model_table(), encoding="utf-8",
    )
    (arguments.output / "growth-memory-table.tex").write_text(
        growth_memory_table(growth_records), encoding="utf-8",
    )
    (arguments.output / "growth-example-table.tex").write_text(
        growth_example_table(index), encoding="utf-8",
    )
    (arguments.output / "growth-time-table.tex").write_text(
        growth_time_table(growth_records), encoding="utf-8",
    )
    print(f"Summary files saved in {arguments.output}")


if __name__ == "__main__":
    main()
