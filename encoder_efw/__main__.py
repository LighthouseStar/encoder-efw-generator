"""Run the EFW generator from Python or the standalone Windows executable."""

import argparse
from pathlib import Path
from typing import Optional

from encoder_efw.codec import SHORT_BYTES, CalibrationRecord, check_point_count
from encoder_efw.generator import write_efw
from encoder_efw.input_data import parse_version, parse_zero_count, read_compensation_table


def _parse_zero_count(value: str) -> int:
    """Expand the common shortcuts, then check capacity before allocating."""
    count = parse_zero_count(value)
    try:
        check_point_count(count)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc
    return count


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="encoder-efw",
        description="Generate and verify one encoder calibration EFW file.",
    )
    parser.add_argument("--version", required=True, type=parse_version, help="U16 version in decimal or 0x hexadecimal")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--table", type=Path, metavar="FILE", help="UTF-8 comma-separated signed short values")
    source.add_argument("--zeros", type=_parse_zero_count, metavar="COUNT", help="all-zero table, e.g. 1K, 2K or 1024")
    parser.add_argument("--p302", required=True, type=int, help="P3-02 calibration zero, 0 to 65535")
    parser.add_argument(
        "--hall",
        type=int,
        nargs=4,
        metavar=("A_MAX", "A_MIN", "B_MAX", "B_MIN"),
        help="optional Hall extrema in ADC counts",
    )
    parser.add_argument("--code", required=True, help="calibration identifier, exactly 12 ASCII bytes")
    parser.add_argument("--output", required=True, type=Path, metavar="FILE", help="new .efw file path")
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    """Return success after readback, or a nonzero status on invalid input or I/O."""
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        compensation = (
            read_compensation_table(args.table) if args.table is not None else (0,) * args.zeros
        )
        record = CalibrationRecord(
            version=args.version,
            compensation=compensation,
            p302=args.p302,
            hall=tuple(args.hall) if args.hall is not None else None,
            code=args.code,
        )
        size = write_efw(args.output, record)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{parser.prog}: {exc}\n")
    except MemoryError:
        parser.exit(1, f"{parser.prog}: not enough memory for the requested compensation table\n")

    point_count = len(compensation)
    print(
        f"Wrote {args.output} | {point_count} short values ({point_count * SHORT_BYTES} bytes)"
        f" | EFW {size} bytes"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
