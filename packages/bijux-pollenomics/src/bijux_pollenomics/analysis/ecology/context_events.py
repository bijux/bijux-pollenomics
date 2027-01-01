"""Bound represented events over a complete finite joint context assignment family."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Context:
    """A named observation with explicitly admissible event identities."""

    identity: str
    events: tuple[str, ...]

    def __post_init__(self) -> None:
        if (
            not isinstance(self.identity, str)
            or not self.identity.strip()
            or not self.events
            or any(
                not isinstance(event, str) or not event.strip() for event in self.events
            )
            or len(set(self.events)) != len(self.events)
        ):
            raise ValueError(
                "named context and distinct admissible events are required"
            )


@dataclass(frozen=True, slots=True)
class EventBounds:
    """Attained extrema and joint context-to-event witnesses."""

    minimum: int
    maximum: int
    minimum_witness: tuple[str, ...]
    maximum_witness: tuple[str, ...]


def event_bounds(
    contexts: tuple[Context, ...],
    assignments: tuple[tuple[str, ...], ...],
) -> EventBounds:
    """Enumerate a caller-certified complete family of joint assignments."""
    if (
        not contexts
        or not assignments
        or len({context.identity for context in contexts}) != len(contexts)
        or any(len(assignment) != len(contexts) for assignment in assignments)
        or any(
            event not in context.events
            for assignment in assignments
            for context, event in zip(contexts, assignment, strict=True)
        )
    ):
        raise ValueError(
            "nonempty distinct contexts and compatible joint assignments required"
        )
    ordered = sorted((len(set(assignment)), assignment) for assignment in assignments)
    return EventBounds(ordered[0][0], ordered[-1][0], ordered[0][1], ordered[-1][1])
