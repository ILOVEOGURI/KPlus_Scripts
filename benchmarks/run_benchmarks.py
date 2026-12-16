from __future__ import annotations

import argparse
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / "Kraft_Plus_Runtime" / "kraft_plus.py"
WORKLOADS = ROOT / "benchmarks" / "workloads"
SAMPLE_INTERVAL_SECONDS = 0.02


def load_psutil():
    try:
        import psutil
    except ImportError as error:
        raise SystemExit(
            "Process metrics need psutil. Install the optional benchmark dependency with "
            "'python -m pip install -r requirements-benchmark.txt'."
        ) from error
    return psutil


def measure_process_tree(command, psutil):
    started = time.perf_counter()
    process = subprocess.Popen(
        command,
        cwd=ROOT,
        env={**os.environ, "KRAFT_NO_PAUSE": "1"},
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    root_process = psutil.Process(process.pid)
    max_tree_rss = 0
    cpu_seconds_by_pid = {}

    while process.poll() is None:
        current_processes = [root_process]
        try:
            current_processes.extend(root_process.children(recursive=True))
        except psutil.NoSuchProcess:
            pass

        rss_total = 0
        for child in current_processes:
            try:
                rss_total += child.memory_info().rss
                cpu = child.cpu_times()
                cpu_seconds_by_pid[child.pid] = max(
                    cpu_seconds_by_pid.get(child.pid, 0.0),
                    cpu.user + cpu.system,
                )
            except psutil.NoSuchProcess:
                continue
        max_tree_rss = max(max_tree_rss, rss_total)
        time.sleep(SAMPLE_INTERVAL_SECONDS)

    stdout, stderr = process.communicate()
    elapsed = time.perf_counter() - started
    if process.returncode:
        raise RuntimeError(
            f"Command failed ({process.returncode}): {' '.join(command)}\n{stdout}{stderr}"
        )
    return {
        "seconds": elapsed,
        "peak_mib": max_tree_rss / (1024 * 1024),
        "cpu_percent_one_core": sum(cpu_seconds_by_pid.values()) / elapsed * 100 if elapsed else 0,
        "output": stdout,
    }


def runtime_command(runtime, workload):
    return [sys.executable, str(RUNTIME), "--runtime", runtime, str(workload)]


def run_benchmarks(repetitions):
    psutil = load_psutil()
    scenarios = sorted(WORKLOADS.glob("*.kraft"))
    if not scenarios:
        raise SystemExit(f"No benchmark programs found in {WORKLOADS}")

    results = {}
    for scenario in scenarios:
        results[scenario.stem] = {}
        outputs = {}
        for runtime in ("python", "java"):
            command = runtime_command(runtime, scenario)
            warmup = measure_process_tree(command, psutil)
            samples = [measure_process_tree(command, psutil) for _ in range(repetitions)]
            expected_output = warmup["output"]
            if any(sample["output"] != expected_output for sample in samples):
                raise RuntimeError(f"{scenario.stem} produced inconsistent {runtime} output between runs.")
            outputs[runtime] = expected_output
            results[scenario.stem][runtime] = {
                "seconds": statistics.median(sample["seconds"] for sample in samples),
                "peak_mib": max(sample["peak_mib"] for sample in samples),
                "cpu_percent_one_core": statistics.median(
                    sample["cpu_percent_one_core"] for sample in samples
                ),
            }
        if outputs["python"] != outputs["java"]:
            raise RuntimeError(
                f"{scenario.stem} differs across backends:\n"
                f"Python: {outputs['python']!r}\nJava: {outputs['java']!r}"
            )
    return results


def main():
    parser = argparse.ArgumentParser(
        description="Compare Kraft+ runtime wall time, sampled process-tree memory, and CPU time."
    )
    parser.add_argument("--repetitions", type=int, default=3, help="Measured runs per runtime and workload.")
    args = parser.parse_args()
    if args.repetitions < 1:
        parser.error("--repetitions must be at least 1")

    results = run_benchmarks(args.repetitions)
    print("Workload,Python seconds,Java seconds,Python peak MiB,Java peak MiB,Python CPU %,Java CPU %")
    for workload, runtimes in results.items():
        python = runtimes["python"]
        java = runtimes["java"]
        print(
            f"{workload},{python['seconds']:.4f},{java['seconds']:.4f},"
            f"{python['peak_mib']:.2f},{java['peak_mib']:.2f},"
            f"{python['cpu_percent_one_core']:.1f},{java['cpu_percent_one_core']:.1f}"
        )
    print("CPU percentages are process-tree CPU time as a percentage of one logical core; values may exceed 100%.")
    print("Java source compilation happens during the unmeasured warmup; JVM and interpreter startup are measured.")


if __name__ == "__main__":
    main()
