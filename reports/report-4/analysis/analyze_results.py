"""Validate and aggregate the Report 4 PB1 and PB2 measurement campaigns.

The timing aggregate is a median over five repetitions of one instance,
followed by a median over 200 instances. Logical and memory measurements have
one value per instance. Timing comparisons, and PB1 pass-count comparisons
with the source order, use paired per-instance ratios:
the median of A/B is not replaced by the ratio of the two group medians.

The generated files are data, not prose. They separate observed values from
interpretation and leave all raw campaign files untouched.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import sys
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from statistics import median, quantiles
from typing import Final

from experiment_campaigns import (
    CAMPAIGNS,
    COUNTERS,
    DENSITIES,
    SAMPLE_SIZE,
    VARIANTS,
    VERTEX_COUNTS,
    LoadedCampaigns,
    Scenario,
    ScenarioKey,
    load_campaigns,
)

DIJKSTRA: Final = "RQ2-APSPDIJK-LST-HEAP"
FLOYD_WARSHALL: Final = "RQ2-FW-MAT"
REFERENCE_ARC_ORDER: Final = "RQ1-BF-SRC"
BFS_ARC_ORDER: Final = "RQ1-BF-BFS"
CSV_LINE_TERMINATOR: Final = "\n"
OUTPUT_FIELDS: Final = {
    "aggregates.csv": (
        "suite", "vertex_count", "density", "variant", "metric", "unit",
        "instance_count", "median", "minimum", "maximum",
    ),
    "paired-comparisons.csv": (
        "suite", "vertex_count", "density", "metric", "numerator_variant",
        "denominator_variant", "instance_count", "median_ratio", "lower_quartile",
        "upper_quartile", "numerator_wins", "ties", "denominator_wins",
    ),
    "rq1-iteration-outcomes.csv": (
        "vertex_count", "density", "candidate_variant", "fewer_than_source",
        "equal_to_source", "more_than_source",
    ),
}


@dataclass(frozen=True)
class Aggregate:
    """One median over the already-reduced values of a scenario cohort."""

    suite: str
    vertex_count: int
    density: float
    variant: str
    metric: str
    unit: str
    instance_count: int
    median: float
    minimum: float
    maximum: float


@dataclass(frozen=True)
class PairedComparison:
    """A comparison of measurements belonging to the same graph instances."""

    suite: str
    vertex_count: int
    density: float
    metric: str
    numerator_variant: str
    denominator_variant: str
    instance_count: int
    median_ratio: float
    lower_quartile: float
    upper_quartile: float
    numerator_wins: int
    ties: int
    denominator_wins: int


def median_timing(scenario: Scenario) -> dict[tuple[int, str], float]:
    """Reduce each problem-variant timing series before any cross-instance summary."""
    grouped: dict[tuple[int, str], list[int]] = defaultdict(list)
    for row in scenario.rows:
        assert row.value is not None
        grouped[(row.problem_id, row.variant)].append(row.value)
    return {
        identifier: median(repetitions)
        for identifier, repetitions in grouped.items()
    }


def single_measurements(scenario: Scenario) -> dict[tuple[int, str], float]:
    """Read the one logical or memory value collected for each problem and variant."""
    if scenario.repetitions != 1:
        raise ValueError("This reduction requires single-repetition measurements")
    result: dict[tuple[int, str], float] = {}
    for row in scenario.rows:
        if row.value is None:
            raise ValueError("A scalar measurement is missing")
        result[(row.problem_id, row.variant)] = row.value
    return result


def reduced_scenarios(
    loaded: LoadedCampaigns,
) -> dict[tuple[str, str, ScenarioKey], dict[tuple[int, str], float]]:
    """Retain the instance identifiers needed for valid paired comparisons."""
    reduced = {}
    for campaign in loaded.campaigns.values():
        for key, scenario in campaign.scenarios.items():
            if campaign.kind == "performance":
                values = median_timing(scenario)
            elif campaign.kind == "memory":
                values = single_measurements(scenario)
            else:
                continue
            reduced[(campaign.suite, campaign.kind, key)] = values
    return reduced


def aggregate_values(
    suite: str,
    key: ScenarioKey,
    values: dict[tuple[int, str], float],
    metric: str,
    unit: str,
) -> list[Aggregate]:
    """Summarize every variant without treating different instances as independent repetitions."""
    grouped: dict[str, list[float]] = defaultdict(list)
    for (problem_id, variant), value in values.items():
        assert 0 <= problem_id < SAMPLE_SIZE
        grouped[variant].append(value)
    return [
        Aggregate(
            suite, key.vertex_count, key.density, variant, metric, unit,
            len(variant_values), median(variant_values), min(variant_values),
            max(variant_values),
        )
        for variant, variant_values in sorted(grouped.items())
    ]


def aggregate_logic(loaded: LoadedCampaigns) -> list[Aggregate]:
    """Aggregate every present counter, leaving inapplicable counters out."""
    aggregates: list[Aggregate] = []
    for (suite, kind), campaign in loaded.campaigns.items():
        if kind != "logic":
            continue
        for key, scenario in campaign.scenarios.items():
            values: dict[tuple[int, str], dict[str, int]] = {}
            for row in scenario.rows:
                values[(row.problem_id, row.variant)] = {
                    counter: row.counters[counter]
                    for counter in COUNTERS
                    if row.counters[counter] is not None
                }
            for counter in COUNTERS:
                present = {
                    identifier: counters[counter]
                    for identifier, counters in values.items()
                    if counter in counters
                }
                if present:
                    aggregates.extend(aggregate_values(suite, key, present, counter, "count"))
    return aggregates


def compare_pair(
    suite: str,
    key: ScenarioKey,
    metric: str,
    values: dict[tuple[int, str], float],
    numerator: str,
    denominator: str,
) -> PairedComparison:
    """Compare paired instances and report both ratio spread and win counts."""
    ratios = []
    wins = ties = losses = 0
    for problem_id in range(SAMPLE_SIZE):
        numerator_value = values[(problem_id, numerator)]
        denominator_value = values[(problem_id, denominator)]
        if denominator_value == 0:
            raise ValueError("A paired ratio has a zero denominator")
        ratios.append(numerator_value / denominator_value)
        if numerator_value < denominator_value:
            wins += 1
        elif numerator_value == denominator_value:
            ties += 1
        else:
            losses += 1
    lower, _, upper = quantiles(ratios, n=4)
    return PairedComparison(
        suite, key.vertex_count, key.density, metric, numerator, denominator,
        len(ratios), median(ratios), lower, upper, wins, ties, losses,
    )


def paired_comparisons(
    reduced: dict[tuple[str, str, ScenarioKey], dict[tuple[int, str], float]],
) -> list[PairedComparison]:
    """Compare PB2 time and memory and PB1 time against the source order."""
    comparisons: list[PairedComparison] = []
    for (suite, kind, key), values in sorted(
        reduced.items(), key=lambda item: (item[0][0], item[0][2].vertex_count, item[0][2].density)
    ):
        metric = "time_ns" if kind == "performance" else "auxiliary_memory_bytes"
        if suite == "rq2":
            comparisons.append(compare_pair(suite, key, metric, values, DIJKSTRA, FLOYD_WARSHALL))
        elif kind == "performance":
            for variant in VARIANTS[suite]:
                if variant != REFERENCE_ARC_ORDER:
                    comparisons.append(compare_pair(
                        suite, key, metric, values, variant, REFERENCE_ARC_ORDER,
                    ))
        else:
            comparisons.append(compare_pair(
                suite, key, metric, values, REFERENCE_ARC_ORDER, BFS_ARC_ORDER,
            ))
    return comparisons


def iteration_comparisons(loaded: LoadedCampaigns) -> list[PairedComparison]:
    """Compare PB1 pass counts of every candidate with the source order on the same graphs.

    A pass count is at least one, so the ratio candidate/source order is always defined.
    """
    comparisons: list[PairedComparison] = []
    scenarios = loaded.campaigns[("rq1", "logic")].scenarios
    for key in sorted(scenarios, key=lambda item: (item.vertex_count, item.density)):
        values: dict[tuple[int, str], float] = {}
        for row in scenarios[key].rows:
            iterations = row.counters["iteration_count"]
            assert iterations is not None
            values[(row.problem_id, row.variant)] = iterations
        for variant in VARIANTS["rq1"]:
            if variant != REFERENCE_ARC_ORDER:
                comparisons.append(compare_pair(
                    "rq1", key, "iteration_count", values, variant, REFERENCE_ARC_ORDER,
                ))
    return comparisons


def iteration_outcomes(loaded: LoadedCampaigns) -> list[dict[str, int | float | str]]:
    """Count per-instance iteration changes for every candidate against source order."""
    rows: list[dict[str, int | float | str]] = []
    for key, scenario in loaded.campaigns[("rq1", "logic")].scenarios.items():
        by_problem: dict[int, dict[str, int]] = {}
        for row in scenario.rows:
            iterations = row.counters["iteration_count"]
            assert iterations is not None
            by_problem.setdefault(row.problem_id, {})[row.variant] = iterations
        for candidate in sorted(by_problem[0]):
            if candidate == REFERENCE_ARC_ORDER:
                continue
            counts = {"fewer_than_source": 0, "equal_to_source": 0, "more_than_source": 0}
            for values in by_problem.values():
                if values[candidate] < values[REFERENCE_ARC_ORDER]:
                    counts["fewer_than_source"] += 1
                elif values[candidate] > values[REFERENCE_ARC_ORDER]:
                    counts["more_than_source"] += 1
                else:
                    counts["equal_to_source"] += 1
            rows.append({
                "vertex_count": key.vertex_count,
                "density": key.density,
                "candidate_variant": candidate,
                **counts,
            })
    return rows


def write_csv(
    path: Path,
    rows: list[Aggregate] | list[PairedComparison],
    fields: tuple[str, ...],
) -> None:
    """Write aggregate or comparison dataclasses with a stable column order."""
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=fields, lineterminator=CSV_LINE_TERMINATOR)
        writer.writeheader()
        for row in rows:
            writer.writerow(asdict(row))


def write_iteration_outcomes(
    path: Path,
    rows: list[dict[str, int | float | str]],
) -> None:
    """Write iteration win/tie/loss counts without mixing in empty counter fields."""
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(
            output,
            fieldnames=OUTPUT_FIELDS["rq1-iteration-outcomes.csv"],
            lineterminator=CSV_LINE_TERMINATOR,
        )
        writer.writeheader()
        writer.writerows(rows)


def file_sha256(path: Path) -> str:
    """Identify an input file so later edits cannot silently change the analysis."""
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def inventory_inputs(repository: Path) -> dict[str, str]:
    """Hash all raw files and analysis sources, not unrelated working-tree files."""
    inventory: dict[str, str] = {}
    analysis_directory = Path(__file__).resolve().parent
    analysis_sources = (Path(__file__).resolve(), analysis_directory / "experiment_campaigns.py")
    for source in analysis_sources:
        inventory[str(source.relative_to(repository))] = file_sha256(source)
    for directory_name in CAMPAIGNS.values():
        for path in sorted((repository / "project" / "results" / directory_name).rglob("*.csv")):
            inventory[str(path.relative_to(repository))] = file_sha256(path)
    return inventory


def write_outputs(repository: Path, output_directory: Path, loaded: LoadedCampaigns) -> None:
    """Generate all derived outputs only after the complete input has passed validation."""
    reduced = reduced_scenarios(loaded)
    aggregates: list[Aggregate] = []
    for (suite, kind, key), values in sorted(
        reduced.items(), key=lambda item: (item[0][0], item[0][2].vertex_count, item[0][2].density)
    ):
        metric, unit = (
            ("time_ns", "ns") if kind == "performance" else ("auxiliary_memory_bytes", "bytes")
        )
        aggregates.extend(aggregate_values(suite, key, values, metric, unit))
    aggregates.extend(aggregate_logic(loaded))
    comparisons = paired_comparisons(reduced) + iteration_comparisons(loaded)
    outcomes = iteration_outcomes(loaded)

    output_directory.mkdir(parents=True, exist_ok=True)
    write_csv(output_directory / "aggregates.csv", aggregates, OUTPUT_FIELDS["aggregates.csv"])
    write_csv(
        output_directory / "paired-comparisons.csv", comparisons,
        OUTPUT_FIELDS["paired-comparisons.csv"],
    )
    write_iteration_outcomes(output_directory / "rq1-iteration-outcomes.csv", outcomes)
    validation = {
        "method": {
            "timing": "median of five repetitions per instance, then median of 200 instances",
            "logic_and_memory": "one measurement per instance, then median of 200 instances",
            "paired_comparison": "median, lower and upper quartiles of per-instance numerator/denominator ratios",
            "paired_metrics": "time and memory for PB1 and PB2, PB1 pass counts against the source order",
            "win_definition": "numerator_wins counts lower numerator values",
            "scope": "all 200 tasks; destination accessibility cohorts are not used for PB1 or PB2",
            "memory_boundary": "tracked auxiliary allocation including the result, excluding the input graph",
            "data_caveat": "problem metadata and settings match, not independently compared graph definitions",
        },
        "campaigns": {
            f"{suite}/{kind}": {
                "directory": str(campaign.directory.relative_to(repository)),
                "scenario_count": len(campaign.scenarios),
                "rows": campaign.row_count(),
                "failures": 0,
            }
            for (suite, kind), campaign in loaded.campaigns.items()
        },
        "problem_metadata_rows_checked": loaded.problems_checked,
        "report_three_shared_scenarios_checked": len(VERTEX_COUNTS) * len(DENSITIES["rq1"]),
        "rq1_source_list_logical_mismatches": loaded.logic_source_list_mismatches,
        "rq1_bfs_iteration_outcomes": dict(loaded.bfs_iteration_outcomes),
        "generated_counts": {
            "aggregates": len(aggregates),
            "paired_comparisons": len(comparisons),
            "iteration_outcomes": len(outcomes),
        },
        "analysis_environment": {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "external_dependencies": [],
        },
        "input_sha256": inventory_inputs(repository),
    }
    (output_directory / "validation.json").write_text(
        json.dumps(validation, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
    )
    print(f"Validated {sum(c.row_count() for c in loaded.campaigns.values())} raw measurements.")
    print(f"Wrote {len(aggregates)} aggregates and {len(comparisons)} paired comparisons.")
    print(f"Output: {output_directory}")


def parse_arguments() -> argparse.Namespace:
    """Use paths independent of the caller's current working directory."""
    parser = argparse.ArgumentParser(description=__doc__)
    default_repository = Path(__file__).resolve().parents[3]
    parser.add_argument(
        "--repository",
        type=Path,
        default=default_repository,
        help="Repository root (default: three levels above this script).",
    )
    parser.add_argument(
        "--output", type=Path, default=Path(__file__).resolve().parent.parent / "data" / "rq",
        help="Destination for derived CSV and validation JSON (default: data/rq).",
    )
    return parser.parse_args()


def main() -> None:
    """Validate everything before replacing any derived outputs."""
    arguments = parse_arguments()
    repository = arguments.repository.resolve()
    output_directory = arguments.output
    if not output_directory.is_absolute():
        output_directory = repository / output_directory
    loaded = load_campaigns(repository)
    write_outputs(repository, output_directory, loaded)


if __name__ == "__main__":
    main()
