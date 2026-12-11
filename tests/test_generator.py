"""Protect the byte layout, zero-table shortcuts, and output-file behavior."""

import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from encoder_efw.__main__ import main
from encoder_efw.codec import CalibrationRecord, decode_efw, encode_efw
from encoder_efw.generator import write_efw
from encoder_efw.input_data import parse_pasted_compensation, read_compensation_table

CODE = "B00000000000"


class GeneratorTest(unittest.TestCase):
    def test_signed_points_and_version_byte_order(self):
        record = CalibrationRecord(0x1234, (-32768, 32767), 7500, (2600, 1400, 2700, 1500), CODE)
        data = encode_efw(record)
        self.assertEqual(data[:12], bytes.fromhex("12 34 1A 00 00 00 00 80 FF 7F 4C 1D"))
        self.assertEqual(decode_efw(data), record)

    def test_crc_rejects_a_changed_compensation_value(self):
        data = bytearray(encode_efw(CalibrationRecord(1, (0,), 0, None, CODE)))
        data[6] ^= 1
        with self.assertRaisesRegex(ValueError, "CRC16 mismatch"):
            decode_efw(bytes(data))

    def test_documented_zero_shortcuts_keep_the_p302_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            for count, size in ((1024, 2078), (2048, 4126)):
                with self.subTest(count=count):
                    out = Path(tmp) / f"zero-{count}.efw"
                    args = [
                        "--version", "1", "--zeros", f"{count // 1024}K", "--p302", "7500",
                        "--code", CODE, "--output", str(out),
                    ]
                    with redirect_stdout(io.StringIO()) as output:
                        self.assertEqual(main(args), 0)
                    self.assertIn(f"{count} short values", output.getvalue())
                    data = out.read_bytes()
                    self.assertEqual(len(data), size)
                    self.assertEqual(data[6:6 + count * 2 + 10], bytes(count * 2) + b"\x4c\x1d" + bytes(8))
                    self.assertEqual(decode_efw(data).p302, 7500)

    def test_table_with_bom_and_trailing_comma_preserves_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "table.txt"
            path.write_text("-12, 2,-7,\n", encoding="utf-8-sig")
            self.assertEqual(read_compensation_table(path), (-12, 2, -7))
            path.write_text("0,,1", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "point 1"):
                read_compensation_table(path)

    def test_pasted_table_preserves_row_and_column_order(self):
        for text in ("-32768,32767,\n-1,0,", "-32768\t32767\r\n-1\t0\r\n", "-32768\n32767\n-1\n0"):
            with self.subTest(text=text):
                self.assertEqual(parse_pasted_compensation(text), (-32768, 32767, -1, 0))

    def test_pasted_table_rejects_empty_cells_and_out_of_range_values(self):
        for text in ("0\t\t1", "0\t", "0,,1", "0\n32768"):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "point 1"):
                parse_pasted_compensation(text)

    def test_existing_output_is_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "existing.efw"
            out.write_bytes(b"existing data")
            args = ["--version", "1", "--zeros", "1", "--p302", "0", "--code", CODE, "--output", str(out)]
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                main(args)
            self.assertEqual(error.exception.code, 1)
            self.assertEqual(out.read_bytes(), b"existing data")

    def test_overwrite_replaces_the_entire_larger_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "axis.efw"
            original = CalibrationRecord(1, (123,) * 2048, 7500, None, CODE)
            updated = CalibrationRecord(1, (-8,) * 1024, 0, None, "\0" * 12)
            self.assertEqual(write_efw(out, original), 4126)
            self.assertEqual(write_efw(out, updated, overwrite=True), 2078)
            self.assertEqual(out.read_bytes(), encode_efw(updated))
            self.assertEqual(list(Path(tmp).iterdir()), [out])

    def test_overwrite_preserves_original_when_verification_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "axis.efw"
            record = CalibrationRecord(1, (0,), 0, None, CODE)
            out.write_bytes(b"existing data")
            with patch("encoder_efw.generator.decode_efw", side_effect=ValueError("readback failed")):
                with self.assertRaisesRegex(ValueError, "readback failed"):
                    write_efw(out, record, overwrite=True)
            self.assertEqual(out.read_bytes(), b"existing data")
            self.assertEqual(list(Path(tmp).iterdir()), [out])


if __name__ == "__main__":
    unittest.main()
