"""Build a comparison table from measured load tests.

Usage: python3 load-testing/compare_results.py RESULT_DIR [RESULT_DIR ...]

Reads only the files written by scripts/load-test.sh. Anything that was not
measured is shown as "not measured".
"""
import csv
import sys
from pathlib import Path

MISSING = "not measured"


def locust_totals(folder: Path) -> dict:
    with open(folder / "locust_stats.csv", newline="") as file:
        row = next(r for r in csv.DictReader(file) if r["Name"] == "Aggregated")
    total, failed = int(row["Request Count"]), int(row["Failure Count"])
    return {
        "Total requests": f"{total}",
        "Requests per second": f"{float(row['Requests/s']):.1f}",
        "Average response time (ms)": f"{float(row['Average Response Time']):.0f}",
        "95th percentile response time (ms)": row["95%"],
        "Failure rate (%)": f"{100 * failed / total:.2f}" if total else MISSING,
    }


def cluster_totals(folder: Path) -> dict:
    path = folder / "cluster.csv"
    rows = list(csv.DictReader(open(path, newline=""))) if path.exists() else []

    def summary(column, pick=max):
        values = [float(r[column]) for r in rows if r[column]]
        return f"{pick(values):g}" if values else MISSING

    def first_last(column):
        values = [r[column] for r in rows if r[column]]
        return f"{values[0]} to {max(map(int, values))}" if values else MISSING

    return {
        "Peak Task Service CPU, all pods (millicores)": summary("cpu_millicores"),
        "Peak Task Service memory, all pods (MiB)": summary("memory_mib"),
        "Ready replicas (start to highest)": first_last("ready_replicas"),
    }


folders = [Path(argument) for argument in sys.argv[1:]]
if not folders:
    sys.exit(__doc__)
columns = [{**locust_totals(f), **cluster_totals(f)} for f in folders]
print("| Measurement | " + " | ".join(f.name for f in folders) + " |")
print("|---|" + "---|" * len(folders))
for name in columns[0]:
    print(f"| {name} | " + " | ".join(c[name] for c in columns) + " |")
