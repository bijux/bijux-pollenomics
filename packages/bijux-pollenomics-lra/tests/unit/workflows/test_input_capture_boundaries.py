"""Method-specific input capture does not require its sibling workflow."""

import subprocess
import sys

import pytest


@pytest.mark.parametrize(
    ("module", "blocked"),
    [
        ("love_input_capture", "reveals_input_capture"),
        ("reveals_input_capture", "love_input_capture"),
    ],
)
def test_each_capture_imports_without_its_sibling(module: str, blocked: str) -> None:
    script = (
        "import importlib, sys; import bijux_pollenomics_lra; "
        f"sys.modules.pop('bijux_pollenomics_lra.workflows.{module}', None); "
        f"sys.modules['bijux_pollenomics_lra.workflows.{blocked}'] = None; "
        f"importlib.import_module('bijux_pollenomics_lra.workflows.{module}')"
    )
    result = subprocess.run(
        [sys.executable, "-B", "-c", script],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("method", ["love", "reveals"])
def test_capture_reads_separate_inputs_sequentially(
    method: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A change between frame copies is observable in the later frame."""
    import pandas as pd

    from bijux_pollenomics_lra.models.configuration import LoveConfig, RevealsConfig
    from bijux_pollenomics_lra.workflows import (
        love_input_capture,
        reveals_input_capture,
    )

    first = pd.DataFrame({"value": [1.0]})
    later = pd.DataFrame({"value": [2.0]})
    module = love_input_capture if method == "love" else reveals_input_capture
    original = module._frame

    def copy_then_change(frame: pd.DataFrame) -> pd.DataFrame:
        result = original(frame)
        if frame is first:
            first.iloc[0, 0] = 10.0
            later.iloc[0, 0] = 20.0
        return result

    monkeypatch.setattr(module, "_frame", copy_then_change)
    if method == "love":
        config = LoveConfig("analytical", "lake", 300, 12.9, 1)
        result = love_input_capture.capture_love_inputs(
            first,
            None,
            later,
            pd.DataFrame({"ring": [1]}),
            config,
            None,
            None,
            None,
            None,
            None,
        )
        captured_first, captured_later = result[0], result[2]
        assert result[1] is None
        assert result[5:] == (None, None, None, None)
    else:
        config = RevealsConfig("lake", 300)
        result = reveals_input_capture.capture_reveals_inputs(
            first, later, config, None, None
        )
        captured_first, captured_later = result[0], result[1]
        assert result[3:] == (None, None)
    assert captured_first.iloc[0, 0] == 1.0
    assert captured_later.iloc[0, 0] == 20.0


def test_method_specific_dataframe_metadata_handling_is_preserved() -> None:
    """The methods retain their pre-existing metadata admission behavior."""
    import pandas as pd

    from bijux_pollenomics_lra.models.configuration import LoveConfig, RevealsConfig
    from bijux_pollenomics_lra.models.errors import ValidationError
    from bijux_pollenomics_lra.workflows.love_input_capture import capture_love_inputs
    from bijux_pollenomics_lra.workflows.reveals_input_capture import (
        capture_reveals_inputs,
    )

    pollen = pd.DataFrame({"value": [1.0]})
    pollen.attrs["origin"] = "caller"
    params = pd.DataFrame({"value": [2.0]})
    reveals, _, _, _, _ = capture_reveals_inputs(
        pollen, params, RevealsConfig("lake", 300), None, None
    )
    assert reveals.attrs == {"origin": "caller"}
    with pytest.raises(ValidationError, match="snapshot.*metadata"):
        capture_love_inputs(
            pollen,
            None,
            params,
            params,
            LoveConfig("analytical", "lake", 300, 12.9, 1),
            None,
            None,
            None,
            None,
            None,
        )
