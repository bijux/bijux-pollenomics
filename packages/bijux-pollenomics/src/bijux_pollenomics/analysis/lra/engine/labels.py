"""Shared interpretation of enum labels used by the LRA engine."""


def normalized_engine_enum(value: object) -> object:
    """Match the engine's string enum admission without changing source bytes."""
    return value.strip().lower() if isinstance(value, str) else value
