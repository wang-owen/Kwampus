"""Secret Santa logic."""

from collections.abc import Sequence
from random import sample
from typing import TypeVar
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

T = TypeVar("T")

MESSAGE_LIMIT = 2000  # Discord's maximum message length

# DST-aware, so "ET" is EST or EDT depending on the date
TIMEZONE_ALIASES = {
    "ET": "America/New_York",
    "EST": "America/New_York",
    "EDT": "America/New_York",
    "CT": "America/Chicago",
    "CST": "America/Chicago",
    "CDT": "America/Chicago",
    "MT": "America/Denver",
    "MST": "America/Denver",
    "MDT": "America/Denver",
    "PT": "America/Los_Angeles",
    "PST": "America/Los_Angeles",
    "PDT": "America/Los_Angeles",
    "AKT": "America/Anchorage",
    "HT": "Pacific/Honolulu",
    "UTC": "UTC",
    "GMT": "UTC",
}


def parse_timezone(name: str) -> ZoneInfo:
    """Return the zone for an abbreviation like "ET" or an IANA name."""

    key = TIMEZONE_ALIASES.get(name.upper(), name)
    try:
        return ZoneInfo(key)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        raise ValueError(f"Unknown timezone: {name}") from None


def assign_pairs(santas: Sequence[T]) -> list[tuple[T, T]]:
    """Pair santas in one random cycle, so everyone gives and receives once."""

    shuffled = sample(santas, len(santas))
    return [
        (giver, shuffled[(i + 1) % len(shuffled)]) for i, giver in enumerate(shuffled)
    ]


def split_message(lines: Sequence[str], limit: int = MESSAGE_LIMIT) -> list[str]:
    """Join lines into messages of at most `limit` chars without splitting lines."""

    messages = []
    current = ""
    for line in lines:
        candidate = f"{current}\n{line}" if current else line
        if current and len(candidate) > limit:
            messages.append(current)
            current = line
        else:
            current = candidate
    if current:
        messages.append(current)
    return messages
