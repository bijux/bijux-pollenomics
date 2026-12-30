"""Project membership of admitted country evidence."""

from collections.abc import Iterable, Mapping


def locality_projects(row: Mapping[str, object]) -> set[str]:
    """Use admitted supporting accessions, with support for legacy primary-only rows."""
    declared = row.get("project_accessions", (row.get("project_accession"),))
    if not isinstance(declared, (tuple, list)):
        raise ValueError("country locality project membership is malformed")
    return {
        value.strip() for value in declared if isinstance(value, str) and value.strip()
    }


def supporting_projects(
    localities: Iterable[Mapping[str, object]], samples: Iterable[Mapping[str, object]]
) -> list[str]:
    """Count distinct project accessions from admitted localities and owned samples."""
    projects = {project for row in localities for project in locality_projects(row)}
    for row in samples:
        accession = row.get("project_accession")
        if isinstance(accession, str) and accession.strip():
            projects.add(accession.strip())
    return sorted(projects)
