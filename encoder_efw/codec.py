"""Encode and verify the on-disk EFW record shared by the 1K and 2K samples."""

from binascii import crc_hqx
from dataclasses import dataclass
from struct import Struct
from typing import Optional

SHORT_BYTES = 2
SHORT_MIN = -32768
SHORT_MAX = 32767
U16_MAX = 0xFFFF

# LabVIEW writes the version high byte first. Other integers are little-endian.
_VERSION = Struct(">H")
_LENGTH = Struct("<I")
_TRAILER = Struct("<5H12s")  # P3-02, four Hall values, and the calibration ID.
_CRC = Struct("<H")
_HEADER_BYTES = _VERSION.size + _LENGTH.size
_MAX_POINTS = (0xFFFFFFFF - _TRAILER.size) // SHORT_BYTES
_CRC_INITIAL = 0xFFFF  # CRC-16/IBM-3740 (CCITT-FALSE).

HallExtrema = tuple[int, int, int, int]


@dataclass(frozen=True)
class CalibrationRecord:
    """One axis, with Hall extrema in A max/min, B max/min ADC-count order."""

    version: int
    compensation: tuple[int, ...]
    p302: int
    hall: Optional[HallExtrema]
    code: str


def check_point_count(point_count: int) -> None:
    """Check that a nonempty table fits the EFW U32 payload length field."""
    if not 1 <= point_count <= _MAX_POINTS:
        raise ValueError(f"compensation point count must be between 1 and {_MAX_POINTS}")


def _validate_record(record: CalibrationRecord) -> None:
    check_point_count(len(record.compensation))
    for field, number in (("version", record.version), ("P3-02", record.p302)):
        if not 0 <= number <= U16_MAX:
            raise ValueError(f"{field} must be between 0 and {U16_MAX}")

    for index, number in enumerate(record.compensation):
        if not SHORT_MIN <= number <= SHORT_MAX:
            raise ValueError(f"compensation point {index} is outside the signed short range")

    if len(record.code) != 12 or not record.code.isascii():
        raise ValueError("calibration code must contain exactly 12 ASCII bytes")

    if record.hall is not None:
        max_a, min_a, max_b, min_b = record.hall
        if not (300 <= min_a < max_a <= 3600 and 300 <= min_b < max_b <= 3600):
            raise ValueError("each Hall channel must satisfy 300 <= min < max <= 3600")


def encode_efw(record: CalibrationRecord) -> bytes:
    """Validate the calibration inputs and return a complete EFW with CRC16."""
    _validate_record(record)
    point_count = len(record.compensation)

    # Keep eight bytes in the record when Hall is omitted. The firmware
    # rejects the zero extrema and uses its configured values for that axis.
    hall = record.hall if record.hall is not None else (0, 0, 0, 0)
    payload_length = point_count * SHORT_BYTES + _TRAILER.size
    body = (
        _VERSION.pack(record.version)
        + _LENGTH.pack(payload_length)
        + Struct(f"<{point_count}h").pack(*record.compensation)
        + _TRAILER.pack(record.p302, *hall, record.code.encode("ascii"))
    )

    # The CRC covers the version, length and all payload bytes.
    return body + _CRC.pack(crc_hqx(body, _CRC_INITIAL))


def decode_efw(data: bytes) -> CalibrationRecord:
    """Check the record layout and CRC16, then recover the calibration inputs."""
    if len(data) < _HEADER_BYTES + _TRAILER.size + SHORT_BYTES + _CRC.size:
        raise ValueError("EFW is too short to contain a compensation value")

    version = _VERSION.unpack_from(data)[0]
    payload_length = _LENGTH.unpack_from(data, _VERSION.size)[0]
    if len(data) != _HEADER_BYTES + payload_length + _CRC.size:
        raise ValueError("EFW payload length does not match the file size")

    table_bytes = payload_length - _TRAILER.size
    if table_bytes <= 0 or table_bytes % SHORT_BYTES:
        raise ValueError("EFW payload does not contain a whole number of short values")

    crc_offset = len(data) - _CRC.size
    actual_crc = _CRC.unpack_from(data, crc_offset)[0]
    expected_crc = crc_hqx(memoryview(data)[:crc_offset], _CRC_INITIAL)
    if actual_crc != expected_crc:
        raise ValueError(f"EFW CRC16 mismatch: expected 0x{expected_crc:04X}, got 0x{actual_crc:04X}")

    point_count = table_bytes // SHORT_BYTES
    compensation = Struct(f"<{point_count}h").unpack_from(data, _HEADER_BYTES)
    p302, max_a, min_a, max_b, min_b, code = _TRAILER.unpack_from(
        data, _HEADER_BYTES + table_bytes
    )
    hall = (max_a, min_a, max_b, min_b)
    record = CalibrationRecord(
        version=version,
        compensation=compensation,
        p302=p302,
        hall=None if hall == (0, 0, 0, 0) else hall,
        code=code.decode("ascii"),
    )
    _validate_record(record)
    return record
