"""Check that the kernel comparison refuses changed support or arithmetic."""

from __future__ import annotations

from fractions import Fraction
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from types import ModuleType
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
INPUT_ROOT = Path(os.environ.get("BIJUX_KERNEL_INPUT_ROOT", HERE.parents[3]))


@pytest.fixture
def historical_source_root() -> Path:
    selected = os.environ.get("BIJUX_ABB_HISTORICAL_SOURCE_ROOT")
    if selected is None:
        pytest.skip("Historical source root was not selected")
    return Path(selected)


@pytest.fixture
def copied_reader(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    packet = tmp_path / "packet"
    shutil.copytree(HERE, packet, ignore=shutil.ignore_patterns("__pycache__"))
    spec = importlib.util.spec_from_file_location(
        "abb_kernel_replay", HERE / "replay.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "HERE", packet)
    return module


def test_changed_receiver_protocol_is_refused(copied_reader: ModuleType) -> None:
    path = copied_reader.HERE / "protocol.json"
    protocol = json.loads(path.read_bytes())
    protocol["receiver_radius_m"] = 49
    path.write_text(json.dumps(protocol))
    with pytest.raises(ValueError, match="evidence changed"):
        copied_reader.verify(INPUT_ROOT)


def test_changed_direct_gpm_is_refused(
    copied_reader: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = copied_reader._survival

    def wrong_speed(distance: Any, speed: float) -> Any:
        return original(distance, speed * 1.1)

    monkeypatch.setattr(copied_reader, "_survival", wrong_speed)
    with pytest.raises(ValueError, match="Kernel factor or overlap check differs"):
        copied_reader.verify(INPUT_ROOT)


def test_source_style_enclosure_is_consumed(
    copied_reader: ModuleType, historical_source_root: Path
) -> None:
    result = copied_reader.verify(
        INPUT_ROOT, historical_source_root=historical_source_root
    )
    assert result["source_style_quadrature"]["taxa"] == ["Betula", "Pinus sylvestris"]
    assert (
        result["source_style_quadrature"]["geometry"]
        == "source receiver annuli, normalized at 96 m"
    )
    enclosure = result["source_style_quadrature"]
    factors = enclosure["factor_bounds"]
    cover = enclosure["ideal_cover_percent_bounds"]
    k1 = [Fraction(factors["Betula"][key]) for key in ("lower", "upper")]
    k2 = [Fraction(factors["Pinus sylvestris"][key]) for key in ("lower", "upper")]
    p1, p2 = map(Fraction.from_float, (5.106, 6.058))
    corners = [
        100 * 578 * p2 * y / (578 * p2 * y + 1131 * p1 * x) for x in k1 for y in k2
    ]
    low = Fraction(cover["Betula"]["lower"])
    high = Fraction(cover["Betula"]["upper"])
    assert low == min(corners) and high == max(corners)
    assert Fraction("33.2422898400") <= low <= high <= Fraction("33.2714329432")
    assert Fraction(cover["Pinus sylvestris"]["lower"]) == 100 - high
    assert Fraction(cover["Pinus sylvestris"]["upper"]) == 100 - low
    assert (
        Fraction("66.7285670568")
        <= 100 - high
        <= 100 - low
        <= Fraction("66.7577101600")
    )


def test_ideal_cover_refuses_invalid_factor_bounds(copied_reader: ModuleType) -> None:
    with pytest.raises(ValueError, match="factor"):
        copied_reader._annulus_cover_bounds(
            ["a", "b"],
            [1, 2],
            [1.0, 2.0],
            {"a": {"lower": "0", "upper": "1"}, "b": {"lower": "1", "upper": "2"}},
        )


def test_explicit_historical_source_root_is_authenticated(
    copied_reader: ModuleType, tmp_path: Path, historical_source_root: Path
) -> None:
    original = historical_source_root
    result = copied_reader.verify(INPUT_ROOT, historical_source_root=original)
    assert result["loess_b1_correspondence"]["taxa"] == ["Betula", "Pinus sylvestris"]
    assert (
        result["loess_b1_correspondence"]["source_scope"]
        == "explicit historical source"
    )
    damaged = tmp_path / "historical"
    shutil.copytree(original, damaged)
    protocol = copied_reader._read_bound("protocol.json", copied_reader.PROTOCOL_SHA)
    saved = copied_reader._read_bound("result.json", copied_reader.RESULT_SHA)
    frozen = copied_reader._read_bound(
        "loess-b1-protocol.json", copied_reader.LOESS_B1_PROTOCOL_SHA
    )["frozen_files"]
    for name in frozen:
        source = damaged / name
        original_bytes = source.read_bytes()
        source.write_bytes(original_bytes + b"\n# changed\n")
        with pytest.raises(
            ValueError, match="Curve substitution source identity differs"
        ):
            copied_reader._loess_b1_correspondence(
                protocol, saved["rows"], INPUT_ROOT, damaged
            )
        with pytest.raises(
            ValueError, match="Curve substitution source identity differs"
        ):
            copied_reader._loess_b1_correspondence(protocol, saved["rows"], damaged)
        source.write_bytes(original_bytes)
    with pytest.raises(FileNotFoundError):
        copied_reader.verify(INPUT_ROOT, historical_source_root=tmp_path / "absent")


@pytest.mark.parametrize("mutation", ["wide", "swapped_taxa", "non_nested"])
def test_rehashed_source_enclosure_mutation_is_refused(
    copied_reader: ModuleType, monkeypatch: pytest.MonkeyPatch, mutation: str
) -> None:
    path = copied_reader.HERE / "annulus-enclosure-result.json"
    result = json.loads(path.read_bytes())
    cases = result["cases"]
    if mutation == "wide":
        cases["Betula"]["16"]["lower_ball"] = "[0.28586694399182666 +/- 0.001]"
        cases["Betula"]["16"]["width_upper_ball"] = (
            "[0.00116879561094438 +/- 0.00000000000000001]"
        )
    elif mutation == "swapped_taxa":
        cases["Betula"], cases["Pinus sylvestris"] = (
            cases["Pinus sylvestris"],
            cases["Betula"],
        )
    else:
        cases["Betula"]["16"] = dict(cases["Betula"]["4"])
    raw = json.dumps(result).encode()
    path.write_bytes(raw)
    monkeypatch.setattr(
        copied_reader, "ENCLOSURE_RESULT_SHA", hashlib.sha256(raw).hexdigest()
    )
    with pytest.raises(ValueError, match="Source-style"):
        copied_reader.verify(INPUT_ROOT)


@pytest.mark.parametrize("producer", ["annulus_enclosure.py", "disk_enclosure.py"])
def test_optional_producer_refuses_wrong_wheel_before_output(
    tmp_path: Path, producer: str
) -> None:
    root = tmp_path / "input"
    artifacts = root / "artifacts"
    artifacts.mkdir(parents=True)
    wheel = tmp_path / "wrong.whl"
    wheel.write_bytes(b"not the pinned wheel")
    output = artifacts / "result.json"
    command = [
        sys.executable,
        "-I",
        "-S",
        "-B",
        str(HERE / producer),
        "--input-root",
        str(root),
        "--wheel",
        str(wheel),
        "--flint-root",
        str(tmp_path),
        "--output",
        str(output),
    ]
    result = subprocess.run(
        command, capture_output=True, text=True, timeout=30, check=False
    )
    assert result.returncode != 0
    if platform.machine() == "arm64":
        assert (
            'hashlib.sha256(wheel.read_bytes()).hexdigest() == protocol["wheel_sha256"]'
            in result.stderr
        )
    else:
        assert 'platform.machine() == "arm64"' in result.stderr
    assert not output.exists()


def _assert_simulated_machine_refusal(
    tmp_path: Path, producer: str, machine: str, expected: str
) -> None:
    root = tmp_path / "input"
    artifacts = root / "artifacts"
    artifacts.mkdir(parents=True)
    wheel = tmp_path / "wrong.whl"
    wheel.write_bytes(b"not the pinned wheel")
    output = artifacts / "result.json"
    harness = (
        "import platform,runpy,sys; "
        "machine=sys.argv.pop(1); platform.machine=lambda:machine; "
        "script=sys.argv.pop(1); sys.argv[0]=script; "
        "runpy.run_path(script,run_name='__main__')"
    )
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-S",
            "-B",
            "-c",
            harness,
            machine,
            str(HERE / producer),
            "--input-root",
            str(root),
            "--wheel",
            str(wheel),
            "--flint-root",
            str(tmp_path),
            "--output",
            str(output),
        ],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode != 0
    assert expected in result.stderr
    assert not output.exists()


@pytest.mark.parametrize("producer", ["annulus_enclosure.py", "disk_enclosure.py"])
def test_optional_producer_refuses_a_simulated_unsupported_machine(
    tmp_path: Path, producer: str
) -> None:
    _assert_simulated_machine_refusal(
        tmp_path, producer, "x86_64", 'platform.machine() == "arm64"'
    )


@pytest.mark.parametrize("producer", ["annulus_enclosure.py", "disk_enclosure.py"])
def test_optional_producer_rejects_wrong_wheel_on_simulated_arm64(
    tmp_path: Path, producer: str
) -> None:
    _assert_simulated_machine_refusal(
        tmp_path,
        producer,
        "arm64",
        'hashlib.sha256(wheel.read_bytes()).hexdigest() == protocol["wheel_sha256"]',
    )


@pytest.mark.parametrize("producer", ["annulus_enclosure.py", "disk_enclosure.py"])
def test_optional_producer_refuses_symlink_output_parent(
    tmp_path: Path, producer: str
) -> None:
    root = tmp_path / "input"
    artifacts = root / "artifacts"
    artifacts.mkdir(parents=True)
    external = tmp_path / "external"
    external.mkdir()
    alias = artifacts / "alias"
    alias.symlink_to(external, target_is_directory=True)
    output = alias / "result.json"
    command = [
        sys.executable,
        "-I",
        "-S",
        "-B",
        str(HERE / producer),
        "--input-root",
        str(root),
        "--wheel",
        str(tmp_path / "unused.whl"),
        "--flint-root",
        str(tmp_path),
        "--output",
        str(output),
    ]
    result = subprocess.run(
        command, capture_output=True, text=True, timeout=30, check=False
    )
    assert result.returncode != 0
    assert "parent.is_dir() and not parent.is_symlink()" in result.stderr
    assert not (external / "result.json").exists()


def test_centered_disk_enclosure_is_consumed(
    copied_reader: ModuleType, historical_source_root: Path
) -> None:
    result = copied_reader.verify(
        INPUT_ROOT, historical_source_root=historical_source_root
    )
    assert result["centered_disk_quadrature"]["taxa"] == ["Betula", "Pinus sylvestris"]
    assert (
        result["centered_disk_quadrature"]["geometry"]
        == "98 m receiver, centered 98–100000 m land annulus"
    )
    annulus = result["source_style_quadrature"]["ideal_cover_percent_bounds"]
    disk = result["centered_disk_quadrature"]["ideal_cover_percent_bounds"]
    factors = result["centered_disk_quadrature"]["factor_bounds"]
    k1 = [Fraction(factors["Betula"][key]) for key in ("lower", "upper")]
    k2 = [Fraction(factors["Pinus sylvestris"][key]) for key in ("lower", "upper")]
    p1, p2 = map(Fraction.from_float, (5.106, 6.058))
    corners = [
        100 * 578 * p2 * y / (578 * p2 * y + 1131 * p1 * x) for x in k1 for y in k2
    ]
    low = Fraction(disk["Betula"]["lower"])
    high = Fraction(disk["Betula"]["upper"])
    assert low == min(corners) and high == max(corners)
    assert Fraction("33.2462075902") <= low <= high <= Fraction("33.3466510334")
    assert Fraction(disk["Pinus sylvestris"]["lower"]) == 100 - high
    assert Fraction(disk["Pinus sylvestris"]["upper"]) == 100 - low
    delta = result["ideal_disk_minus_annulus_percent_bounds"]
    delta_low = Fraction(delta["Betula"]["lower"])
    delta_high = Fraction(delta["Betula"]["upper"])
    assert delta_low == low - Fraction(annulus["Betula"]["upper"])
    assert delta_high == high - Fraction(annulus["Betula"]["lower"])
    assert (
        Fraction("-0.0252253529")
        <= delta_low
        < 0
        < delta_high
        <= Fraction("0.1043611933")
    )
    assert Fraction(delta["Pinus sylvestris"]["lower"]) == -delta_high
    assert Fraction(delta["Pinus sylvestris"]["upper"]) == -delta_low


@pytest.mark.parametrize("mutation", ["wide", "swapped_taxa", "non_nested"])
def test_rehashed_disk_enclosure_mutation_is_refused(
    copied_reader: ModuleType, monkeypatch: pytest.MonkeyPatch, mutation: str
) -> None:
    path = copied_reader.HERE / "disk-enclosure-result.json"
    result = json.loads(path.read_bytes())
    cases = result["cases"]
    if mutation == "wide":
        cases["Betula"]["16"]["lower_ball"] = "[0.28746370685471653 +/- 0.001]"
        cases["Betula"]["16"]["width_upper_ball"] = (
            "[0.00154714764403884 +/- 0.00000000000000001]"
        )
    elif mutation == "swapped_taxa":
        cases["Betula"], cases["Pinus sylvestris"] = (
            cases["Pinus sylvestris"],
            cases["Betula"],
        )
    else:
        cases["Betula"]["16"] = dict(cases["Betula"]["4"])
    raw = json.dumps(result).encode()
    path.write_bytes(raw)
    monkeypatch.setattr(
        copied_reader, "DISK_ENCLOSURE_RESULT_SHA", hashlib.sha256(raw).hexdigest()
    )
    with pytest.raises(ValueError, match="Centered-disk"):
        copied_reader.verify(INPUT_ROOT)


def test_loess_b1_correspondence_is_consumed(
    copied_reader: ModuleType, historical_source_root: Path
) -> None:
    result = copied_reader.verify(
        INPUT_ROOT, historical_source_root=historical_source_root
    )
    assert result["loess_b1_correspondence"]["taxa"] == ["Betula", "Pinus sylvestris"]
    assert result["loess_b1_correspondence"]["predict_calls"] == 144


@pytest.mark.parametrize("mutation", ["factor", "axis", "trace", "rounding"])
def test_rehashed_loess_b1_mutation_is_refused(
    copied_reader: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    mutation: str,
    historical_source_root: Path,
) -> None:
    path = copied_reader.HERE / "loess-b1-result.json"
    result = json.loads(path.read_bytes())
    if mutation == "factor":
        result["rows"][0]["loess_factor_hex"] = (0.5).hex()
    elif mutation == "axis":
        result["rows"].reverse()
    elif mutation == "trace":
        result["rows"][0]["predict_calls"] = 143
    else:
        result["b1"]["loess"]["rounded_percent"][0] += 0.001
    raw = json.dumps(result).encode()
    path.write_bytes(raw)
    monkeypatch.setattr(
        copied_reader, "LOESS_B1_RESULT_SHA", hashlib.sha256(raw).hexdigest()
    )
    message = (
        "Scalar cover"
        if mutation == "rounding"
        else "Curve substitution factor or trace"
    )
    with pytest.raises(ValueError, match=message):
        copied_reader.verify(INPUT_ROOT, historical_source_root=historical_source_root)


def test_loess_producer_refuses_symlink_output_parent(tmp_path: Path) -> None:
    root = tmp_path / "input"
    artifacts = root / "artifacts"
    artifacts.mkdir(parents=True)
    external = tmp_path / "external"
    external.mkdir()
    (artifacts / "alias").symlink_to(external, target_is_directory=True)
    result = subprocess.run(
        [
            sys.executable,
            "-B",
            str(HERE / "loess_b1_control.py"),
            "--input-root",
            str(root),
            "--output",
            str(artifacts / "alias" / "result.json"),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "parent.is_dir() and not parent.is_symlink()" in result.stderr
    assert not (external / "result.json").exists()
