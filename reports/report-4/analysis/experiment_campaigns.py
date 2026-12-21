"""Validated input for the Report 4 research-question campaigns.

The campaign format is shared with Report 3. This reader deliberately checks
structural facts and campaign alignment, but does not reproduce the graphs or
validate the algorithms' distances. Correctness tests belong to graph-core.
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Final

VERTEX_COUNTS: Final = (25, 50, 100, 250, 500)
COMMON_DENSITIES: Final = (0.01, 0.05, 0.20, 0.50, 0.90, 1.0)
ADDITIONAL_RQ2_DENSITIES: Final = (0.30, 0.40, 0.60, 0.70, 0.80)
DENSITIES: Final = {
    "rq1": COMMON_DENSITIES,
    "rq2": tuple(
        sorted(COMMON_DENSITIES + ADDITIONAL_RQ2_DENSITIES)
    ),
}
VARIANTS: Final = {
    "rq1": (
        "RQ1-BF-LST",
        "RQ1-BF-SRC",
        "RQ1-BF-REV",
        "RQ1-BF-RND",
        "RQ1-BF-SRCDEG-DESC",
        "RQ1-BF-SRCDEG-ASC",
        "RQ1-BF-DSTDEG-DESC",
        "RQ1-BF-DSTDEG-ASC",
        "RQ1-BF-BFS",
    ),
    "rq2": ("RQ2-APSPDIJK-LST-HEAP", "RQ2-FW-MAT"),
}
COUNTERS: Final = (
    "comparison_count",
    "update_count",
    "datastructure_op_count",
    "iteration_count",
    "expanded_vertices_count",
)
CAMPAIGNS: Final = {
    ("rq1", "logic"): "rq1_logic_plan_20261217_231133",
    ("rq1", "memory"): "rq1_memory_plan_20261217_231228",
    # Timing was repeated under the Report 3 conditions (one pinned core, the
    # performance governor, three warm-ups per series), see the PB timing
    # campaign manifest. The first timing campaigns are kept but not analysed.
    ("rq1", "performance"): "rq1_performance_plan_20261221_010117",
    ("rq2", "logic"): "rq2_logic_plan_20261217_231550",
    ("rq2", "memory"): "rq2_memory_plan_20261217_232516",
    ("rq2", "performance"): "rq2_performance_plan_20261221_010236",
}
REFERENCE_ARC_ORDER: Final = "RQ1-BF-SRC"
BFS_ARC_ORDER: Final = "RQ1-BF-BFS"
ITERATION_COUNTER: Final = "iteration_count"
SAMPLE_SIZE: Final = 200
TIMING_REPETITIONS: Final = 5
SINGLE_REPETITION: Final = 1
RANDOM_SEED: Final = 42
MAX_WEIGHT_FACTOR: Final = 1.1

MetricValue = int | None


@dataclass(frozen=True)
class ScenarioKey:
    """One graph size and density in a suite."""

    vertex_count: int
    density: float


@dataclass(frozen=True)
class MeasurementRow:
    """A row that can be compared across campaigns by problem and variant."""

    problem_id: int
    variant: str
    repetition: int
    value: MetricValue
    counters: dict[str, MetricValue]


@dataclass(frozen=True)
class Scenario:
    """The raw, validated rows and input task metadata of one scenario."""

    suite: str
    kind: str
    key: ScenarioKey
    repetitions: int
    problems: tuple[dict[str, str], ...]
    rows: tuple[MeasurementRow, ...]


@dataclass(frozen=True)
class Campaign:
    """A complete campaign containing each required scenario once."""

    suite: str
    kind: str
    directory: Path
    scenarios: dict[ScenarioKey, Scenario]

    def row_count(self) -> int:
        """Return the number of raw measurements, not the number of aggregates."""
        return sum(len(scenario.rows) for scenario in self.scenarios.values())


@dataclass(frozen=True)
class LoadedCampaigns:
    """All campaigns and a separate record of the checks they passed."""

    campaigns: dict[tuple[str, str], Campaign]
    problems_checked: int
    logic_source_list_mismatches: int
    bfs_iteration_outcomes: Counter[str]


def read_csv(path: Path) -> list[dict[str, str]]:
    """Read a CSV without altering the strings written by the measurement code."""
    with path.open(newline="", encoding="utf-8") as source:
        return list(csv.DictReader(source))


def optional_integer(text: str) -> int | None:
    """Keep absent metrics absent instead of turning them into zero."""
    return int(text) if text else None


def repetitions_for(kind: str) -> int:
    """Use the repetition count fixed in the three measurement programs."""
    return TIMING_REPETITIONS if kind == "performance" else SINGLE_REPETITION


def read_scenario(
    suite: str,
    kind: str,
    scenario_directory: Path,
    scenario_keys: set[ScenarioKey],
) -> Scenario:
    """Read one run directory and check its metadata, tasks and raw rows."""
    run_directories = [path for path in scenario_directory.iterdir() if path.is_dir()]
    if len(run_directories) != 1:
        raise ValueError(f"{scenario_directory}: expected exactly one run directory")
    run_directory = run_directories[0]

    metadata = read_csv(run_directory / "metadata.csv")
    if len(metadata) != 1:
        raise ValueError(f"{scenario_directory}: expected one metadata row")
    settings = metadata[0]
    key = ScenarioKey(int(settings["vertex_count"]), float(settings["density"]))
    if key not in scenario_keys:
        raise ValueError(f"{scenario_directory}: unexpected or duplicate scenario {key}")
    repetitions = int(settings["repetition_count"])
    expected = {
        "run_type": kind,
        "sample_size": str(SAMPLE_SIZE),
        "repetition_count": str(repetitions_for(kind)),
        "graph_seed": str(RANDOM_SEED),
        "problem_seed": str(RANDOM_SEED),
        "success": "true",
    }
    for field, expected_value in expected.items():
        if settings[field] != expected_value:
            raise ValueError(f"{scenario_directory}: invalid {field}")
    if float(settings["max_weight_factor"]) != MAX_WEIGHT_FACTOR:
        raise ValueError(f"{scenario_directory}: invalid maximum weight factor")
    if repetitions != repetitions_for(kind):
        raise ValueError(f"{scenario_directory}: invalid repetition count")

    problems = read_csv(run_directory / "problems.csv")
    if [int(row["problem_id"]) for row in problems] != list(range(SAMPLE_SIZE)):
        raise ValueError(f"{scenario_directory}: problem identifiers are not 0..199")
    if any(row["success"] != "true" for row in problems):
        raise ValueError(f"{scenario_directory}: unsuccessful problem generation")

    raw_rows = read_csv(run_directory / "measurements.csv")
    expected_row_count = SAMPLE_SIZE * len(VARIANTS[suite]) * repetitions
    if len(raw_rows) != expected_row_count:
        raise ValueError(f"{scenario_directory}: expected {expected_row_count} measurements")
    rows: list[MeasurementRow] = []
    for row in raw_rows:
        if row["metric"] != kind or row["success"] != "true" or row["comments"]:
            raise ValueError(f"{scenario_directory}: unsuccessful or invalid measurement")
        variant = row["algorithm_id"]
        if variant not in VARIANTS[suite]:
            raise ValueError(f"{scenario_directory}: unexpected variant {variant}")
        problem_id = int(row["problem_id"])
        repetition = int(row["repetition"])
        if not 0 <= problem_id < SAMPLE_SIZE or not 1 <= repetition <= repetitions:
            raise ValueError(f"{scenario_directory}: invalid problem or repetition number")
        counters = {counter: optional_integer(row[counter]) for counter in COUNTERS}
        if kind == "logic":
            if row["value"] or row["unit"]:
                raise ValueError(f"{scenario_directory}: logical metrics have no scalar value")
        else:
            expected_unit = "ns" if kind == "performance" else "bytes"
            if row["unit"] != expected_unit or any(
                counter is not None for counter in counters.values()
            ):
                raise ValueError(f"{scenario_directory}: invalid scalar metric or counters")
        rows.append(MeasurementRow(
            problem_id=problem_id,
            variant=variant,
            repetition=repetition,
            value=optional_integer(row["value"]),
            counters=counters,
        ))
    row_ids = Counter((row.problem_id, row.variant, row.repetition) for row in rows)
    expected_ids = {
        (problem_id, variant, repetition)
        for problem_id in range(SAMPLE_SIZE)
        for variant in VARIANTS[suite]
        for repetition in range(1, repetitions + 1)
    }
    if set(row_ids) != expected_ids or any(count != 1 for count in row_ids.values()):
        raise ValueError(f"{scenario_directory}: missing or duplicate measurements")
    return Scenario(suite, kind, key, repetitions, tuple(problems), tuple(rows))


def read_campaign(
    results_directory: Path,
    suite: str,
    kind: str,
    directory_name: str,
    scenario_keys: set[ScenarioKey],
) -> Campaign:
    """Read a named, frozen campaign and ensure it covers its complete plan."""
    directory = results_directory / directory_name
    scenarios: dict[ScenarioKey, Scenario] = {}
    for scenario_directory in sorted(directory.glob("scenario_*")):
        if scenario_directory.is_dir():
            scenario = read_scenario(suite, kind, scenario_directory, scenario_keys)
            if scenario.key in scenarios:
                raise ValueError(f"{directory}: duplicate scenario {scenario.key}")
            scenarios[scenario.key] = scenario
    if set(scenarios) != scenario_keys:
        raise ValueError(f"{directory}: incomplete scenario plan")
    return Campaign(suite, kind, directory, scenarios)


def check_shared_problems(
    campaign: Campaign,
    reference_problems: dict[ScenarioKey, list[dict[str, str]]],
) -> int:
    """Check that all measurement programs received identical task metadata."""
    for key, scenario in campaign.scenarios.items():
        problems = list(scenario.problems)
        previous = reference_problems.setdefault(key, problems)
        if previous != problems:
            raise ValueError(f"{campaign.directory}: mismatched problem metadata for {key}")
    return SAMPLE_SIZE * len(campaign.scenarios)


def compare_problem_metadata_with_report_three(
    results_directory: Path,
    reference_problems: dict[ScenarioKey, list[dict[str, str]]],
) -> int:
    """Check the shared 30 task tables against the frozen Report 3 campaign."""
    manifest_path = results_directory / "report3_campaign_warmup3_20261208" / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    directory_name = Path(manifest["programs"]["performance"]["directory"]).name
    compared = 0
    for scenario_directory in (results_directory / directory_name).glob("scenario_*"):
        run_directory = next(path for path in scenario_directory.iterdir() if path.is_dir())
        metadata = read_csv(run_directory / "metadata.csv")[0]
        key = ScenarioKey(int(metadata["vertex_count"]), float(metadata["density"]))
        problems = read_csv(run_directory / "problems.csv")
        if key not in reference_problems or problems != reference_problems[key]:
            raise ValueError(f"Report 3 problem metadata differs for {key}")
        compared += 1
    if compared != len(VERTEX_COUNTS) * len(COMMON_DENSITIES):
        raise ValueError("Report 3 comparison did not cover all shared scenarios")
    return compared


def check_rq1_logic_relationships(
    campaign: Campaign,
) -> tuple[int, Counter[str]]:
    """Check known relationships without assuming identical measured times."""
    source_list_mismatches = 0
    outcomes: Counter[str] = Counter()
    for scenario in campaign.scenarios.values():
        by_problem: dict[int, dict[str, tuple[MetricValue, ...]]] = {}
        for row in scenario.rows:
            counters = tuple(row.counters[name] for name in COUNTERS)
            by_problem.setdefault(row.problem_id, {})[row.variant] = counters
        for values in by_problem.values():
            if values["RQ1-BF-LST"] != values["RQ1-BF-SRC"]:
                source_list_mismatches += 1
            iteration_index = COUNTERS.index(ITERATION_COUNTER)
            source_iterations = values[REFERENCE_ARC_ORDER][iteration_index]
            bfs_iterations = values[BFS_ARC_ORDER][iteration_index]
            assert source_iterations is not None and bfs_iterations is not None
            outcome = (
                "fewer" if bfs_iterations < source_iterations
                else "more" if bfs_iterations > source_iterations
                else "equal"
            )
            outcomes[outcome] += 1
    if source_list_mismatches:
        raise ValueError("RQ1 list and source-ordered logical counters differ")
    return source_list_mismatches, outcomes


def load_campaigns(repository: Path) -> LoadedCampaigns:
    """Read the six campaigns and perform their cross-campaign consistency checks."""
    results_directory = repository / "project" / "results"
    campaigns: dict[tuple[str, str], Campaign] = {}
    reference_problems: dict[ScenarioKey, list[dict[str, str]]] = {}
    problems_checked = 0
    for (suite, kind), directory_name in CAMPAIGNS.items():
        scenario_keys = {
            ScenarioKey(vertex_count, density)
            for vertex_count in VERTEX_COUNTS
            for density in DENSITIES[suite]
        }
        campaign = read_campaign(
            results_directory, suite, kind, directory_name, scenario_keys,
        )
        campaigns[(suite, kind)] = campaign
        problems_checked += check_shared_problems(campaign, reference_problems)
    compare_problem_metadata_with_report_three(results_directory, reference_problems)
    source_list_mismatches, outcomes = check_rq1_logic_relationships(campaigns[("rq1", "logic")])
    return LoadedCampaigns(campaigns, problems_checked, source_list_mismatches, outcomes)
