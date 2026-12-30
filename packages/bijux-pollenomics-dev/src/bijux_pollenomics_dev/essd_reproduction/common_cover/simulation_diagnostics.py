"""Reconcile the original within-site simulation and across-site decisions."""

from collections import Counter
import csv
from fractions import Fraction
import hashlib
import io
from pathlib import Path
from typing import Any

from . import cohort, sensitivity
from . import within_site_homogeneity as within

_SOURCE = (
    "reports/science/pollen-reconstruction/common-cover/within-site-homogeneity.csv"
)
_SHA256 = "7c0a55927b4bddb978fd64c0200c8bec3c47683bc1c3a2a6a5dbda3a16727dfe"
_THRESHOLD = Fraction(1, 20 * within.FAMILY_SIZE)


def replay(repository: Path) -> dict[str, Any]:
    """Bind source tables and scores to the recorded simulation and paired window."""
    content = (repository / _SOURCE).read_bytes()
    if hashlib.sha256(content).hexdigest() != _SHA256:
        raise ValueError("Retained within-site simulation report differs")
    published = list(csv.DictReader(io.StringIO(content.decode())))
    loaded = cohort.load_sample_count_groups(repository)
    tables = within.sample_tables(loaded)
    within_flags: dict[tuple[str, float, float], str] = {}
    crossing = []
    for index, ((site, counts), recorded) in enumerate(
        zip(tables, published, strict=True)
    ):
        key = (site["core"], *site["window_cal_bp"])
        table, rows, columns, denominator, weights = within.prepare(counts)
        total = sum(rows)
        score = within.integer_score(table, weights)
        pearson = Fraction(total * (score - denominator), denominator)
        if (
            key
            != (
                recorded["core"],
                float(recorded["window_younger_cal_bp"]),
                float(recorded["window_older_cal_bp"]),
            )
            or "|".join(site["original_axis"]) != recorded["taxa"]
            or len(rows) != int(recorded["sample_count"])
            or total != int(recorded["selected_panel_N"])
            or pearson != Fraction(recorded["pearson_exact"])
            or int(recorded["seed"]) != within.BASE_SEED + index
            or int(recorded["draws_requested"]) != within.DRAWS
        ):
            raise ValueError("Within-site simulation source, statistic or seed differs")
        if sum(x > 0 for x in rows) < 2 or sum(x > 0 for x in columns) < 2:
            if (
                recorded["status"] != "uninformative"
                or recorded["draws_completed"] != "0"
                or recorded["extreme_count"]
                or Fraction(recorded["p_mc_exact"]) != 1
            ):
                raise ValueError("Uninformative table acquired a simulated outcome")
            within_flags[key] = "uninformative"
            continue
        if (
            recorded["status"] != "computed"
            or int(recorded["draws_completed"]) != within.DRAWS
        ):
            raise ValueError("Incomplete retained simulation")
        extremes = int(recorded["extreme_count"])
        p_value = Fraction(extremes + 1, within.DRAWS + 1)
        interval = (
            Fraction(recorded["mc_tail_lower"]),
            Fraction(recorded["mc_tail_upper"]),
        )
        if (
            not 0 <= extremes <= within.DRAWS
            or Fraction(recorded["p_mc_exact"]) != p_value
            or recorded["p_le_0_05_div_32"] != str(p_value <= _THRESHOLD)
            or not 0 <= interval[0] <= interval[1] <= 1
        ):
            raise ValueError(
                "Within-site decision or reported Monte Carlo interval differs"
            )
        if interval[0] <= _THRESHOLD <= interval[1]:
            crossing.append((key, extremes, p_value, interval))
        within_flags[key] = "reject" if p_value <= _THRESHOLD else "retain"
    matched = sensitivity.replay(repository)
    paired = []
    for row in matched["rows"]:
        window = row["window"]
        boke, bus = (within_flags[core, *window] for core in cohort.CORES)
        paired.append((window, boke, bus, window in matched["bonferroni_rejects"]))
    classifications = Counter(
        (boke == "reject" or bus == "reject", across) for _, boke, bus, across in paired
    )
    return {
        "source_sha256": _SHA256,
        "simulation_roster": within_flags,
        "crossing": crossing,
        "paired": paired,
        "classifications": classifications,
        "unmatched_across": matched["unmatched"],
    }
