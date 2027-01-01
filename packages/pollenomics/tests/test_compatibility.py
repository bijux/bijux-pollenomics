from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[2] / "bijux-pollenomics" / "src"),
)

from bijux_pollenomics.cli import build_parser as build_runtime_parser
from bijux_pollenomics.command_line import build_parser as build_runtime_command_parser
from bijux_pollenomics.reporting.models import MultiCountryMapReport as RuntimeMapReport
from pollenomics import __version__, collect_data
from pollenomics.cli import build_parser
from pollenomics.command_line import build_parser as build_alias_command_parser
from pollenomics.reporting.models import MultiCountryMapReport as AliasMapReport


class PollenomicsCompatibilityTests(unittest.TestCase):
    def test_reporting_import_defers_publication_service(self) -> None:
        repository = Path(__file__).resolve().parents[3]
        paths = [
            repository / "packages/pollenomics/src",
            repository / "packages/bijux-pollenomics/src",
        ]
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                "import sys; import pollenomics.reporting; assert 'bijux_pollenomics.reporting.service' not in sys.modules",
            ],
            cwd=repository,
            env={
                **os.environ,
                "PYTHONPATH": os.pathsep.join(map(str, paths)),
                "PYTHONDONTWRITEBYTECODE": "1",
            },
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_reporting_exports_preserve_canonical_identity(self) -> None:
        import pickle

        import bijux_pollenomics.reporting as runtime
        import bijux_pollenomics.reporting.models as runtime_models
        import pollenomics.reporting as alias
        import pollenomics.reporting.models as models

        self.assertEqual(alias.__all__, runtime.__all__)
        namespace: dict[str, object] = {}
        exec("from pollenomics.reporting import *", namespace)  # noqa: S102
        for name in runtime.__all__:
            self.assertIs(namespace[name], getattr(runtime, name))
            self.assertIn(name, dir(alias))
        for name in ("SampleRecord", "LocalitySummary", "dataclass", "Path"):
            self.assertIs(getattr(models, name), getattr(runtime_models, name))
        report = models.MultiCountryMapReport(
            "title", "slug", "v", "date", (), {}, 0, Path(".")
        )
        self.assertEqual(pickle.loads(pickle.dumps(report)), report)  # noqa: S301
        missing_name = "not_a_reporting_export"
        with self.assertRaises(AttributeError):
            getattr(alias, missing_name)

    def test_import_surface_re_exports_runtime_api(self) -> None:
        import bijux_pollenomics as runtime
        import pollenomics as alias

        self.assertEqual(alias.__all__, runtime.__all__)
        for name in runtime.__all__:
            if name != "__version__":
                self.assertIs(getattr(alias, name), getattr(runtime, name), name)
        self.assertTrue(callable(collect_data))
        self.assertIsInstance(__version__, str)

    def test_cli_parser_supports_runtime_commands(self) -> None:
        parser = build_parser()

        self.assertEqual(parser.prog, "pollenomics")
        collect_args = parser.parse_args(["collect-data", "aadr"])

        self.assertEqual(collect_args.command, "collect-data")

    def test_nested_help_and_errors_preserve_alias_program_name(self) -> None:
        parser = build_parser()
        action = next(
            action
            for action in parser._actions
            if isinstance(action, argparse._SubParsersAction)
        )
        for name, child in action.choices.items():
            self.assertTrue(
                child.format_usage().startswith(f"usage: pollenomics {name}")
            )

    def test_version_reports_alias_and_runtime_versions(self) -> None:
        from contextlib import redirect_stdout
        from io import StringIO
        from unittest.mock import patch

        import bijux_pollenomics

        output = StringIO()
        with (
            patch("pollenomics.__version__", "9.9.9"),
            redirect_stdout(output),
            self.assertRaises(SystemExit) as exit_status,
        ):
            build_parser().parse_args(["--version"])
        self.assertEqual(exit_status.exception.code, 0)
        self.assertEqual(
            output.getvalue().strip(),
            f"pollenomics 9.9.9 (bijux-pollenomics {bijux_pollenomics.__version__})",
        )

    def test_cli_parser_command_set_matches_runtime_parser(self) -> None:
        alias_parser = build_parser()
        runtime_parser = build_runtime_parser()

        alias_commands = _extract_command_choices(alias_parser)
        runtime_commands = _extract_command_choices(runtime_parser)

        self.assertEqual(alias_commands, runtime_commands)

    def test_command_line_module_aliases_runtime_module_identity(self) -> None:
        self.assertIs(build_alias_command_parser, build_runtime_command_parser)

    def test_nested_runtime_types_keep_identity_under_alias_imports(self) -> None:
        self.assertIs(AliasMapReport, RuntimeMapReport)

    def test_local_facades_keep_their_module_identity(self) -> None:
        import pollenomics.command_line as commands
        import pollenomics.reporting as reporting
        import pollenomics.reporting.models as models

        self.assertEqual(commands.__name__, "pollenomics.command_line")
        self.assertEqual(reporting.__name__, "pollenomics.reporting")
        self.assertEqual(models.__name__, "pollenomics.reporting.models")
        self.assertIs(models.MultiCountryMapReport, RuntimeMapReport)


def _extract_command_choices(parser: argparse.ArgumentParser) -> set[str]:
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):  # noqa: SLF001
            return {str(name) for name in action.choices}
    return set()


if __name__ == "__main__":
    unittest.main()
