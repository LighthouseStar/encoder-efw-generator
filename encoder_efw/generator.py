"""Generate an EFW file and verify the data read back from disk."""

from pathlib import Path
from tempfile import NamedTemporaryFile

from encoder_efw.codec import CalibrationRecord, decode_efw, encode_efw


def write_efw(path: Path, record: CalibrationRecord, *, overwrite: bool = False) -> int:
    """Write and verify a complete record before replacing any existing EFW."""
    encoded = encode_efw(record)
    if path.suffix.lower() != ".efw":
        raise ValueError("the output filename must end in .efw")

    if overwrite:
        stream = NamedTemporaryFile(mode="w+b", prefix=".efw-", suffix=".tmp", dir=path.parent, delete=False)
        candidate = Path(stream.name)
    else:
        stream = path.open("x+b")
        candidate = path
    try:
        with stream:
            if stream.write(encoded) != len(encoded):
                raise OSError("incomplete EFW write")
            stream.seek(0)
            if decode_efw(stream.read()) != record:
                raise ValueError("EFW readback fields do not match the input")
        if overwrite:
            candidate.replace(path)
    except (OSError, ValueError, KeyboardInterrupt):
        candidate.unlink(missing_ok=True)
        raise
    return len(encoded)
