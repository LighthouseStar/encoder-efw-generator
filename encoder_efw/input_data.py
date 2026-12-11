"""Read calibration inputs without changing the compensation point order."""

import re
from pathlib import Path

from .codec import SHORT_MAX, SHORT_MIN, check_point_count

_DECIMAL = re.compile(r"[+-]?[0-9]+")


def parse_version(value: str) -> int:
    """Accept a decimal version or an explicit 0x hexadecimal version."""
    base = 16 if value.lower().startswith("0x") else 10
    return int(value, base)


def parse_zero_count(value: str) -> int:
    """Expand 1K and 2K or parse a decimal point count."""
    presets = {"1K": 1024, "2K": 2048}
    count = presets.get(value.upper())
    return int(value, 10) if count is None else count


def read_compensation_table(path: Path) -> tuple[int, ...]:
    """Read a UTF-8 comma-delimited short table with an optional final comma."""
    text = path.read_text(encoding="utf-8-sig").strip().removesuffix(",")
    return _parse_compensation_values(text)


def parse_pasted_compensation(text: str) -> tuple[int, ...]:
    """Read comma-separated text or spreadsheet cells in row order."""
    text = text.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n").strip(" \n")
    # A CSV row can already end in a comma. Keep one delimiter at that boundary.
    text = re.sub(r", *\n", ",", text).removesuffix(",")
    return _parse_compensation_values(text.replace("\t", ",").replace("\n", ","))


def _parse_compensation_values(text: str) -> tuple[int, ...]:
    if not text.strip():
        raise ValueError("compensation table is empty")

    fields = text.split(",")
    check_point_count(len(fields))
    values = []
    for index, field in enumerate(fields):
        token = field.strip()
        if not _DECIMAL.fullmatch(token):
            raise ValueError(f"compensation point {index} must be a decimal integer")
        value = int(token, 10)
        if not SHORT_MIN <= value <= SHORT_MAX:
            raise ValueError(f"compensation point {index} is outside the signed short range")
        values.append(value)
    return tuple(values)
