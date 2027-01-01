"""Match caller-qualified receptor responses to period-specific requests."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Request:
    """One basin's requested period and declared physical receptor type."""

    identity: str
    basin: str
    environment: str
    start: Fraction
    end: Fraction


@dataclass(frozen=True, slots=True)
class Response:
    """A source-owned response explicitly qualified on one basin and interval."""

    identity: str
    basin: str
    environment: str
    start: Fraction
    end: Fraction
    source: str


def _name(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip()) and value == value.strip()


def classify(
    requests: tuple[Request, ...], responses: tuple[Response, ...]
) -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    """Return every request with supported, ambiguous or unsupported status."""
    if not requests or any(
        not isinstance(r, Request)
        or not all(_name(x) for x in (r.identity, r.basin, r.environment))
        or type(r.start) is not Fraction
        or type(r.end) is not Fraction
        or r.start >= r.end
        for r in requests
    ):
        raise ValueError("named requests require ordered exact intervals")
    if any(
        not isinstance(r, Response)
        or not all(_name(x) for x in (r.identity, r.basin, r.environment, r.source))
        or type(r.start) is not Fraction
        or type(r.end) is not Fraction
        or r.start >= r.end
        for r in responses
    ):
        raise ValueError("named responses require source and ordered exact intervals")
    if len({r.identity for r in requests}) != len(requests) or len(
        {r.identity for r in responses}
    ) != len(responses):
        raise ValueError("request and response identities must be distinct")
    result = []
    for request in requests:
        matched = tuple(
            sorted(
                r.identity
                for r in responses
                if r.basin == request.basin
                and r.environment == request.environment
                and r.start <= request.start
                and request.end <= r.end
            )
        )
        status = (
            "unsupported"
            if not matched
            else "supported"
            if len(matched) == 1
            else "ambiguous"
        )
        result.append((request.identity, status, matched))
    return tuple(result)
