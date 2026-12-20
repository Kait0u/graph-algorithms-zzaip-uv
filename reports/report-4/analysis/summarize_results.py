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
three LaTeX tables included by the final comparison chapter. Raw files are not
modified.
"""

from __future__ import annotations

import argparse
import csv
import json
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
    """Format a number with a decimal comma and thin spaces between thousands."""
    text = f"{value:,.{decimals}f}"
    return text.replace(",", "\\,").replace(".", "{,}")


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
    print(f"Summary files saved in {arguments.output}")


if __name__ == "__main__":
    main()
