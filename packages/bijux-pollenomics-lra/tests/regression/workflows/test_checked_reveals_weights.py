"""Exercise the exact two-taxon weight relation with the compiled checker."""

from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
from typing import Any

import pytest


def test_weighted_checker_accepts_only_the_declared_ratio() -> None:
    selected = os.environ.get("BIJUX_LRA_WEIGHTED_CHECKER")
    if selected is None:
        pytest.skip("Compiled weighted checker was not selected")
    checker = Path(selected)
    request: dict[str, Any] = {
        "first": 9,
        "second": 2,
        "total": 11,
        "left": {"count": 9, "ppe_num": 2, "ppe_den": 1, "dep_num": 1, "dep_den": 1},
        "right": {"count": 1, "ppe_num": 1, "ppe_den": 1, "dep_num": 1, "dep_den": 1},
    }

    def invoke(value: object) -> subprocess.CompletedProcess[bytes]:
        return subprocess.run(
            [str(checker)],
            input=json.dumps(value).encode(),
            capture_output=True,
            timeout=15,
            check=False,
        )

    accepted = invoke(request)
    assert accepted.returncode == 0 and accepted.stdout == b"weighted-accepted\n"
    swapped = {
        **request,
        "first": 2,
        "second": 9,
        "left": request["right"],
        "right": request["left"],
    }
    assert invoke(swapped).stdout == b"weighted-accepted\n"
    wrong_axis = {**request, "left": request["right"], "right": request["left"]}
    assert invoke(wrong_axis).returncode != 0
    zero = deepcopy(request)
    zero["left"]["count"] = 0
    zero["first"] = 0
    zero["total"] = 2
    assert invoke(zero).stdout == b"weighted-accepted\n"
    zero["right"]["count"] = 0
    assert invoke(zero).returncode != 0
    for side, field in (
        ("left", "count"),
        ("left", "ppe_num"),
        ("left", "ppe_den"),
        ("right", "dep_num"),
        ("right", "dep_den"),
    ):
        changed = deepcopy(request)
        changed[side][field] += 1
        rejected = invoke(changed)
        assert rejected.returncode != 0
    for field in ("first", "second", "total"):
        changed = deepcopy(request)
        changed[field] += 1
        assert invoke(changed).returncode != 0
    changed = deepcopy(request)
    changed["left"]["ppe_num"] = 0
    assert invoke(changed).returncode != 0
    del changed["left"]["ppe_num"]
    assert invoke(changed).returncode != 0
    assert invoke({**request, "first": True}).returncode != 0
