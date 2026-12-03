"""Browser-compatible coordinate admission for static selection metadata."""

from collections.abc import Mapping
import math
import re


_JS_WHITESPACE = "\u0009\u000a\u000b\u000c\u000d\u0020\u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"
_DECIMAL = re.compile(
    r"[+-]?(?:(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?)\Z"
)
_RADIX = re.compile(r"0(?:[xX][0-9a-fA-F]+|[bB][01]+|[oO][0-7]+)\Z")


def browser_coordinate(
    value: object, *, minimum: float, maximum: float
) -> float | None:
    """Mirror the map's numeric-string conversion for conservative chunk bounds."""
    if value is None or isinstance(value, bool):
        return None
    try:
        if isinstance(value, str):
            text = value.strip(_JS_WHITESPACE)
            if _DECIMAL.fullmatch(text):
                number = float(text)
            elif _RADIX.fullmatch(text):
                number = float(int(text, 0))
            else:
                return None
        else:
            number = float(value) if isinstance(value, (int, float)) else math.nan
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) and minimum <= number <= maximum else None


def browser_coordinate_pair(
    feature: Mapping[str, object],
) -> tuple[float, float] | None:
    """Return the point the browser will draw, if both axes are admitted."""
    latitude = browser_coordinate(feature.get("latitude"), minimum=-90, maximum=90)
    longitude = browser_coordinate(feature.get("longitude"), minimum=-180, maximum=180)
    return None if latitude is None or longitude is None else (latitude, longitude)
