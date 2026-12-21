"""Run and archive the PB1 and PB2 timing campaigns under the Report 3 conditions.

The Report 3 timing campaign was run by a provenance script that pinned the
measurement process to one logical CPU, sent the program log to a file,
recorded the CPU frequency governor and system state, froze the binaries and
archived the results. The original PB1 and PB2 timing campaigns were started
with a plain ``cargo run`` instead. This script repeats only those two timing
campaigns with the same conditions. Logical counters and memory are
deterministic and are not measured again.

Run from any directory with ``python3 project/scripts/run_pb_timing_campaigns.py``.
The script copies itself into the campaign provenance directory. Additional
archive copies are written outside the repository, in ``SESSION``.
"""

import csv
import datetime
import hashlib
import json
import os
import platform
import shutil
import subprocess
import tarfile
import time
from pathlib import Path
from typing import Final

REPOSITORY: Final = Path("/home/kaito/code/vizja/graph-algorithms-zzaip-uv")
PROJECT: Final = REPOSITORY / "project"
# Secondary archive copies outside the repository; durable copies stay in PROVENANCE.
SESSION: Final = Path("/tmp/opencode/pb-timing-campaign-20261221")
PROVENANCE: Final = PROJECT / "results" / "pb_timing_campaign_20261221"
CPU: Final = 14
REQUIRED_GOVERNOR: Final = "performance"
WARMUP_COUNT: Final = 3
TIMING_REPETITIONS: Final = 5
SAMPLE_SIZE: Final = 200
METRIC: Final = "performance"
PROGRAM: Final = "performance-experiments"
# Scenario and variant counts of each suite, as planned in experiment-shared.
SUITES: Final = {
    "rq1": {"scenarios": 30, "variants": 9},
    "rq2": {"scenarios": 55, "variants": 2},
}


def timestamp() -> str:
    """Return a timezone-qualified local timestamp."""
    return datetime.datetime.now().astimezone().isoformat()


def command_output(arguments: list[str]) -> str:
    """Capture a diagnostic command without changing repository state."""
    return subprocess.check_output(arguments, cwd=REPOSITORY, text=True).strip()


def sha256(path: Path) -> str:
    """Hash a file incrementally, avoiding large memory allocations."""
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def pin_cpu() -> None:
    """Keep the measurement process on the same permitted logical CPU."""
    os.sched_setaffinity(0, {CPU})


def read_governor() -> str:
    """Read the frequency governor of the CPU used for the measurements."""
    return Path(f"/sys/devices/system/cpu/cpu{CPU}/cpufreq/scaling_governor").read_text().strip()


def validate_campaign(directory: Path, suite: str) -> dict[str, int]:
    """Check all scenario counts and execution status before preserving a run."""
    expected = SUITES[suite]
    scenarios = sorted(directory.glob("scenario_*"))
    assert len(scenarios) == expected["scenarios"], (directory, len(scenarios))
    count = 0
    for scenario in scenarios:
        files = list(scenario.glob("*/measurements.csv"))
        assert len(files) == 1, scenario
        scenario_count = 0
        with files[0].open(newline="", encoding="utf-8") as source:
            for row in csv.DictReader(source):
                assert row["success"] == "true", (scenario, row)
                assert row["metric"] == METRIC, (scenario, row)
                scenario_count += 1
        expected_rows = SAMPLE_SIZE * expected["variants"] * TIMING_REPETITIONS
        assert scenario_count == expected_rows, (scenario, scenario_count)
        count += scenario_count
    return {"scenario_count": len(scenarios), "measurement_count": count}


def count_logged_warmups(log_path: Path, suite: str) -> dict[str, object]:
    """Confirm from the program log that every series ran all of its warm-ups."""
    expected = SUITES[suite]
    series_count = expected["scenarios"] * SAMPLE_SIZE * expected["variants"]
    warmups_by_ordinal = {ordinal: 0 for ordinal in range(1, WARMUP_COUNT + 1)}
    with log_path.open() as source:
        for line in source:
            if "Running series warm-up " in line:
                ordinal_text = line.split("Running series warm-up ", 1)[1].split()[0]
                ordinal, total = map(int, ordinal_text.split("/"))
                assert total == WARMUP_COUNT
                warmups_by_ordinal[ordinal] += 1
    assert all(count == series_count for count in warmups_by_ordinal.values()), warmups_by_ordinal
    return {
        "logged_warmups": sum(warmups_by_ordinal.values()),
        "warmups_by_ordinal": warmups_by_ordinal,
    }


def archive_campaign(directory: Path) -> dict[str, str]:
    """Create an independent local archive and verify its readable members."""
    archive_path = SESSION / f"{directory.name}.tar.gz"
    with tarfile.open(archive_path, "w:gz") as archive:
        archive.add(directory, arcname=directory.name)
    with tarfile.open(archive_path, "r:gz") as archive:
        archived_files = {member.name for member in archive if member.isfile()}
    expected_files = {
        f"{directory.name}/{path.relative_to(directory)}"
        for path in directory.rglob("*")
        if path.is_file()
    }
    assert archived_files == expected_files
    return {"path": str(archive_path), "sha256": sha256(archive_path)}


def main() -> None:
    """Build and freeze the timing binary, run both suites once and save provenance."""
    governor = read_governor()
    if governor != REQUIRED_GOVERNOR:
        raise SystemExit(
            f"CPU {CPU} uses the '{governor}' governor; '{REQUIRED_GOVERNOR}' is required."
        )
    subprocess.run(
        ["cargo", "build", "--release", "-p", PROGRAM], cwd=PROJECT, check=True,
    )
    PROVENANCE.mkdir(parents=True, exist_ok=False)
    SESSION.mkdir(parents=True, exist_ok=True)
    binaries = PROVENANCE / "binaries"
    binaries.mkdir()
    manifest: dict[str, object] = {
        "started_at": timestamp(),
        "source_commit": command_output(["git", "rev-parse", "HEAD"]),
        "source_status_before": command_output(["git", "status", "--short"]),
        "rustc": command_output(["rustc", "--version"]),
        "cargo": command_output(["cargo", "--version"]),
        "platform": platform.platform(),
        "cpu": command_output(["lscpu"]),
        "affinity": [CPU],
        "governor": governor,
        "initial_load": os.getloadavg(),
        "profile": "release",
        "warmups_per_series": WARMUP_COUNT,
        "warmups_per_timed_repetition": 0,
        "repetitions": TIMING_REPETITIONS,
        "suites": list(SUITES),
        "execution": "One frozen timing binary run sequentially for rq1, then rq2, never in parallel.",
        "scope": "Timing only. Logical counters and memory of PB1 and PB2 are not measured again.",
        "limitations": "Interactive system, background applications not stopped; affinity is not CPU isolation.",
        "backup_location": str(SESSION),
        "programs": {},
    }
    (PROVENANCE / "meminfo-before.txt").write_text(Path("/proc/meminfo").read_text())
    (PROVENANCE / "processes-before.txt").write_text(
        command_output(["ps", "-eo", "pid,comm,pcpu", "--sort=-pcpu"]) + "\n"
    )
    with (PROVENANCE / "source.tar").open("wb") as source_archive:
        subprocess.run(
            [
                "git", "archive", "HEAD", "project/Cargo.toml", "project/Cargo.lock",
                "project/README.md", "project/crates",
            ],
            cwd=REPOSITORY,
            stdout=source_archive,
            check=True,
        )
    patch = subprocess.check_output(
        [
            "git", "diff", "--binary", "HEAD", "--",
            "project/Cargo.toml", "project/Cargo.lock", "project/README.md",
            "project/crates",
        ],
        cwd=REPOSITORY,
    )
    (PROVENANCE / "source.patch").write_bytes(patch)
    manifest["source_patch_sha256"] = sha256(PROVENANCE / "source.patch")
    manifest["source_archive_sha256"] = sha256(PROVENANCE / "source.tar")
    source_files = command_output([
        "git", "ls-files", "project/Cargo.toml", "project/Cargo.lock", "project/crates",
    ]).splitlines()
    source_hashes = {relative: sha256(REPOSITORY / relative) for relative in source_files}
    (PROVENANCE / "source-files-sha256.json").write_text(
        json.dumps(source_hashes, indent=2) + "\n"
    )
    binary = binaries / PROGRAM
    shutil.copy2(PROJECT / "target" / "release" / PROGRAM, binary)
    shutil.copy2(Path(__file__), PROVENANCE / Path(__file__).name)

    def save_manifest() -> None:
        """Persist the current state after each transition."""
        (PROVENANCE / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )

    save_manifest()
    runs: dict[str, object] = {}
    manifest["programs"] = runs
    for suite in SUITES:
        existing = set((PROJECT / "results").glob(f"{suite}_{METRIC}_plan_*"))
        run_info: dict[str, object] = {
            "started_at": timestamp(),
            "binary_sha256": sha256(binary),
            "state": "running",
            "repetitions": TIMING_REPETITIONS,
            "warmups_per_series": WARMUP_COUNT,
        }
        runs[suite] = run_info
        save_manifest()
        start = time.monotonic()
        log_path = PROVENANCE / f"{suite}-{METRIC}.log"
        with log_path.open("w") as log:
            environment = os.environ.copy()
            environment["RUST_LOG"] = "info"
            result = subprocess.run(
                [str(binary), suite], cwd=PROJECT, stdout=log, stderr=log,
                preexec_fn=pin_cpu, env=environment,
            )
        run_info.update(
            finished_at=timestamp(),
            duration_seconds=time.monotonic() - start,
            exit_code=result.returncode,
        )
        directories = set((PROJECT / "results").glob(f"{suite}_{METRIC}_plan_*")) - existing
        assert len(directories) == 1, directories
        directory = directories.pop()
        run_info["directory"] = str(directory)
        if result.returncode != 0:
            run_info["state"] = "failed"
            save_manifest()
            raise RuntimeError(f"{PROGRAM} {suite} failed with code {result.returncode}")
        run_info.update(validate_campaign(directory, suite))
        run_info.update(count_logged_warmups(log_path, suite))
        hashes = {
            str(path.relative_to(directory)): sha256(path)
            for path in sorted(directory.rglob("*.csv"))
        }
        (PROVENANCE / f"{suite}-{METRIC}-sha256.json").write_text(
            json.dumps(hashes, indent=2) + "\n"
        )
        run_info["backup"] = archive_campaign(directory)
        backups = PROVENANCE / "backups"
        backups.mkdir(exist_ok=True)
        local_archive = backups / Path(run_info["backup"]["path"]).name
        shutil.copy2(run_info["backup"]["path"], local_archive)
        assert sha256(local_archive) == run_info["backup"]["sha256"]
        run_info["backup"]["durable_copy"] = str(local_archive)
        for path in directory.rglob("*.csv"):
            path.chmod(0o444)
        run_info["state"] = "complete"
        save_manifest()
        print(f"Completed and archived {suite} {METRIC}: {directory}", flush=True)

    manifest["finished_at"] = timestamp()
    manifest["final_load"] = os.getloadavg()
    manifest["source_status_after"] = command_output(
        ["git", "status", "--short", "--", "project/crates", "project/Cargo.toml", "project/Cargo.lock"]
    )
    manifest["source_files_unchanged"] = all(
        sha256(REPOSITORY / relative) == expected
        for relative, expected in source_hashes.items()
    )
    (PROVENANCE / "meminfo-after.txt").write_text(Path("/proc/meminfo").read_text())
    save_manifest()
    backup = archive_campaign(PROVENANCE)
    print(json.dumps({"manifest": str(PROVENANCE / "manifest.json"), "backup": backup}, indent=2))


if __name__ == "__main__":
    main()
