"""Collect Parquet-dependent controls when the source-register extra is present."""

from importlib.util import find_spec

collect_ignore_glob = ["test_*.py"] if find_spec("pyarrow") is None else []
