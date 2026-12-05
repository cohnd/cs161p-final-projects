# Example project: third-party packages and a chart.
# numpy and matplotlib come from Pyodide's package set; tabulate (listed in
# requirements.txt) is installed from PyPI with micropip.
import csv

import matplotlib.pyplot as plt
import numpy as np
from tabulate import tabulate


def main():
    with open("grades.csv", newline="") as f:
        rows = list(csv.DictReader(f))
    scores = np.array([float(r["score"]) for r in rows])

    print(tabulate([[r["student"], r["score"]] for r in rows], headers=["Student", "Score"]))
    print(f"\nmean {scores.mean():.1f}   median {np.median(scores):.1f}   std {scores.std():.1f}")

    cutoff = float(input("\nShow students scoring at least: ") or 0)
    print(", ".join(r["student"] for r in rows if float(r["score"]) >= cutoff) or "(nobody)")

    plt.bar([r["student"] for r in rows], scores, color="#46c08a")
    plt.axhline(cutoff, color="#e4b54f", linestyle="--")
    plt.title("Scores")
    plt.savefig("scores.png")
    plt.show()


if __name__ == "__main__":
    main()
