"""Render the eight source-window peak comparison as a categorical curve."""

from __future__ import annotations

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


def main() -> None:
    """Render the saved source-window table without interpolation."""
    folder = Path(__file__).resolve().parent
    with (folder / "source-windows.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    rows.reverse()
    matplotlib.rcParams.update(
        {"svg.fonttype": "none", "svg.hashsalt": "bijux-landclim-peak-openness"}
    )
    fig, ax = plt.subplots(figsize=(9.2, 4.5), layout="constrained")
    x = list(range(len(rows)))
    ax.plot(
        x,
        [float(row["regional_mean_pp"]) for row in rows],
        marker="o",
        color="#2363a3",
        label="Regional modeled open land",
    )
    ax.plot(
        x,
        [100 * float(row["peak_cell_area_fraction"]) for row in rows],
        marker="s",
        color="#a64227",
        label="Area of cells at their own peak",
    )
    ax.set_xticks(
        x,
        [f"{row['younger_bp']}–{row['older_bp']}" for row in rows],
        rotation=35,
        ha="right",
    )
    ax.set_ylim(0, 100)
    ax.set_ylabel("Percent of modeled cover or fixed cell area")
    ax.set_xlabel("Native source window, years BP (1950 datum)")
    ax.set_title("61–64°N: regional openness and individual-cell peaks")
    ax.grid(axis="y", alpha=0.25)
    ax.legend(loc="upper left")
    svg = folder / "peak-openness.svg"
    fig.savefig(svg, metadata={"Date": None})
    plt.close(fig)
    svg.write_text(
        "\n".join(line.rstrip() for line in svg.read_text().splitlines()) + "\n"
    )


if __name__ == "__main__":
    main()
