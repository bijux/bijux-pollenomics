"""Package the authoritative workspace metadata with host distributions."""

from pathlib import Path
import runpy
from typing import cast

from hatchling.builders.config import BuilderConfig
from hatchling.builders.hooks.plugin.interface import BuildHookInterface


class WorkspaceMetadataHook(BuildHookInterface[BuilderConfig]):
    """Carry a validated workspace snapshot through wheel and source builds."""

    def initialize(self, version: str, build_data: dict[str, object]) -> None:
        """Bind the build to one validated workspace metadata snapshot."""
        package = Path(self.root)
        loader = runpy.run_path(
            str(package / "src/bijux_pollenomics/architecture/workspace_metadata.py")
        )
        root, checkout = loader["source_workspace"](package)
        read = loader["_physical"]
        root_file = root / "pyproject.toml"
        members = loader["project_members"](read(root_file))
        if checkout:
            loader["validate_source_members"](root, members)
        files = {"pyproject.toml": root_file}
        for name in members:
            files[f"packages/{name}/pyproject.toml"] = (
                package / "pyproject.toml"
                if name == "bijux-pollenomics"
                else root / "packages" / name / "pyproject.toml"
            )
        loader["ownerships"](
            read(root_file), lambda name: read(files[f"packages/{name}/pyproject.toml"])
        )
        if self.target_name == "sdist":
            target = cast(dict[str, str], build_data["force_include"])
            prefix = "_workspace/"
        else:
            target = cast(dict[str, str], build_data["extra_metadata"])
            prefix = "workspace/"
        for name, source in files.items():
            if self.target_name == "sdist" and source == package / "pyproject.toml":
                continue
            target[str(source)] = prefix + name
