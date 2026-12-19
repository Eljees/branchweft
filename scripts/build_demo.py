"""Rebuild the public demo and measured repository timings from pinned commits."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import platform
import statistics
import subprocess
import tempfile
import time

from branchweft.cli import write_report
from branchweft.engine import analyze

ROOT = Path(__file__).resolve().parents[1]


def measure(repo, sample, count):
    base, head = sample["base"], sample["head"]
    report = analyze(repo, base=base, head=head)
    names = sample["refs"]
    report["repo"] = sample["name"]
    report["base"]["label"], report["head"]["label"] = names
    with tempfile.TemporaryDirectory() as tmp:
        durations = []
        for index in range(count):
            target = Path(tmp) / f"{index}.html"
            start = time.perf_counter()
            write_report(target, [analyze(repo, base=base, head=head)])
            durations.append(time.perf_counter() - start)
    return report, {
        "repo": sample["name"], "base": base, "head": head, "refs": names,
        "samples_ms": [round(x * 1000) for x in durations],
        "median_ms": round(statistics.median(durations) * 1000),
        "summary": report["summary"], "warnings": report["warnings"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repositories", type=Path, help="directory holding the three local clones")
    parser.add_argument("--samples", type=int, default=5)
    args = parser.parse_args()
    if not 1 <= args.samples <= 30:
        parser.error("--samples must be 1–30")
    sources = json.loads((ROOT / "docs" / "demo-sources.json").read_text(encoding="utf-8"))
    reports = []
    timings = []
    for sample in sources:
        report, timing = measure(args.repositories / sample["directory"], sample, args.samples)
        reports.append(report)
        timings.append(timing)
    write_report(ROOT / "docs" / "index.html", reports)
    git = subprocess.run(["git", "--version"], check=True, capture_output=True, text=True).stdout.strip()
    measured = {
        "method": "Warm local checkouts, wall time for analysis plus writing a self-contained HTML report, no clone time.",
        "platform": f"{platform.system()} {platform.machine()}",
        "python": platform.python_version(), "git": git, "repos": timings,
    }
    (ROOT / "docs" / "benchmarks.json").write_text(json.dumps(measured, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(measured, indent=2))


if __name__ == "__main__":
    main()
