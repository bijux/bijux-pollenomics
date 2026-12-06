"""The required REVEALS shard refuses stale and incomplete execution."""

from pathlib import Path
import subprocess
import sys

import pytest

from bijux_pollenomics_dev.ci.test_shards.required_reveals import (
    check_context,
    run_command,
)


@pytest.mark.parametrize("event", ["pull_request", "merge_group"])
def test_supported_ci_events_bind_checkout_revision(event: str) -> None:
    """PR and merge-queue plans use their checked-out revision."""
    sha = "a" * 40
    assert (
        check_context(
            sha,
            {"GITHUB_ACTIONS": "true", "GITHUB_EVENT_NAME": event, "GITHUB_SHA": sha},
        )
        == sha
    )


def test_stale_or_missing_ci_context_refuses() -> None:
    """A different revision or unexpected event cannot pass."""
    sha = "a" * 40
    with pytest.raises(ValueError, match="CI identity"):
        check_context(sha, {"CI": "true", "GITHUB_EVENT_NAME": "pull_request"})
    with pytest.raises(ValueError, match="revision"):
        check_context(
            sha,
            {
                "GITHUB_ACTIONS": "true",
                "GITHUB_EVENT_NAME": "pull_request",
                "GITHUB_SHA": "b" * 40,
            },
        )
    with pytest.raises(ValueError, match="revision"):
        check_context(
            sha, {"GITHUB_ACTIONS": "true", "GITHUB_EVENT_NAME": "merge_group"}
        )
    with pytest.raises(ValueError, match="event"):
        check_context(
            sha,
            {
                "GITHUB_ACTIONS": "true",
                "GITHUB_EVENT_NAME": "unexpected",
                "GITHUB_SHA": sha,
            },
        )


def test_failure_and_timeout_are_not_success(tmp_path: Path) -> None:
    """Process failure and elapsed limits remain failures."""
    with pytest.raises(subprocess.CalledProcessError):
        run_command([sys.executable, "-c", "raise SystemExit(4)"], tmp_path, {}, 2)
    with pytest.raises(subprocess.TimeoutExpired):
        run_command(
            [sys.executable, "-c", "import time; time.sleep(2)"], tmp_path, {}, 0.1
        )


def test_missing_or_wrong_editable_install_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An installed wheel or a different checkout cannot certify this checkout."""
    from types import SimpleNamespace

    from bijux_pollenomics_dev.ci.test_shards import required_reveals

    for folder in ("bijux-pollenomics-dev", "bijux-pollenomics-lra"):
        (tmp_path / "packages" / folder).mkdir(parents=True)
    monkeypatch.setattr(
        required_reveals,
        "distribution",
        lambda _: SimpleNamespace(read_text=lambda _: None),
    )
    with pytest.raises(ValueError, match="installation missing"):
        required_reveals.check_install(tmp_path)
    monkeypatch.setattr(
        required_reveals,
        "distribution",
        lambda _: SimpleNamespace(
            read_text=lambda _: (
                '{"url":"file:///wrong/checkout","dir_info":{"editable":true}}'
            )
        ),
    )
    with pytest.raises(ValueError, match="installation differs"):
        required_reveals.check_install(tmp_path)


def test_installed_engine_refuses_missing_extra_or_changed_module(
    tmp_path: Path,
) -> None:
    """An otherwise valid installation must contain the same Python modules."""
    from bijux_pollenomics_dev.ci.test_shards.required_reveals import (
        check_installed_sources,
    )

    source = tmp_path / "source"
    installed = tmp_path / "installed"
    source.mkdir()
    installed.mkdir()
    (source / "regional.py").write_text("value = 1\n")
    (installed / "regional.py").write_text("value = 1\n")
    check_installed_sources(source, installed)
    (installed / "regional.py").write_text("value = 2\n")
    with pytest.raises(ValueError, match="differs from checkout"):
        check_installed_sources(source, installed)
    (installed / "regional.py").unlink()
    with pytest.raises(ValueError, match="differs from checkout"):
        check_installed_sources(source, installed)
    (installed / "regional.py").write_text("value = 1\n")
    (installed / "extra.py").write_text("value = 1\n")
    with pytest.raises(ValueError, match="differs from checkout"):
        check_installed_sources(source, installed)


def test_collected_shard_refuses_a_different_regional_module(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The selected tests must import the installed engine, not another tree."""
    from types import SimpleNamespace

    from bijux_pollenomics_dev.ci.test_shards import required_reveals

    monkeypatch.setattr(
        required_reveals,
        "find_spec",
        lambda _: SimpleNamespace(origin=str(tmp_path / "engine/__init__.py")),
    )
    monkeypatch.setitem(
        sys.modules,
        "bijux_pollenomics_lra.reconstruction.regional",
        SimpleNamespace(__file__=str(tmp_path / "other/regional.py")),
    )
    with pytest.raises(ValueError, match="did not import"):
        required_reveals.pytest_collection_finish()


def test_wheel_from_another_checkout_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Matching installed bytes alone cannot substitute a different source root."""
    import json
    from types import SimpleNamespace

    from bijux_pollenomics_dev.ci.test_shards import required_reveals

    dev = tmp_path / "packages/bijux-pollenomics-dev"
    lra = tmp_path / "packages/bijux-pollenomics-lra"
    dev.mkdir(parents=True)
    lra.mkdir(parents=True)

    def fake_distribution(name: str) -> object:
        url = (
            dev.as_uri() if name == "bijux-pollenomics-dev" else "file:///wrong/source"
        )
        info = {"editable": True} if name == "bijux-pollenomics-dev" else {}
        return SimpleNamespace(
            read_text=lambda _: json.dumps({"url": url, "dir_info": info}), files=[]
        )

    def fake_spec(name: str) -> object:
        origin = (
            dev / "src/bijux_pollenomics_dev/__init__.py"
            if name == "bijux_pollenomics_dev"
            else tmp_path / "installed/bijux_pollenomics_lra/__init__.py"
        )
        return SimpleNamespace(origin=str(origin))

    monkeypatch.setattr(required_reveals, "distribution", fake_distribution)
    monkeypatch.setattr(required_reveals, "find_spec", fake_spec)
    with pytest.raises(ValueError, match="installation source differs"):
        required_reveals.check_install(tmp_path)
