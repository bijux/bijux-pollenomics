"""Source identifiers must be complete strings, not prefix matches."""

from pathlib import Path

import pytest

from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.inputs.validation import validate_request

from ..support import request_fixture


@pytest.mark.parametrize("suffix", ["\n", "\r\n"])
def test_paired_site_identity_refuses_terminal_line_break(
    tmp_path: Path, suffix: str
) -> None:
    request = request_fixture(tmp_path, "lra")
    request["local"]["samples"][0]["site_id"] = (
        request["regional"]["samples"][0]["site_id"] + suffix
    )
    with pytest.raises(LRARefusal):
        validate_request(request, input_root=tmp_path)


def test_distinct_valid_paired_sites_remain_admitted(tmp_path: Path) -> None:
    request = request_fixture(tmp_path, "lra")
    assert validate_request(request, input_root=tmp_path).payload() == request
