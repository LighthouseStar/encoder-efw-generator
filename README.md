# Encoder Calibration EFW Generator

Generate and verify one encoder calibration EFW from a compensation table and axis calibration values.

## Windows desktop

Double-click `windows-x64\encoder-efw-gui.exe` to open the desktop form. Select a compensation table file, paste compensation values, or enter a zero-table point count. To paste, select **粘贴补偿表** and press Ctrl+V in the text area. It accepts commas, tabs, and line breaks as separators and reads Excel cells from left to right within each row.

P3-02 defaults to zero. The optional calibration identifier uses exactly 12 ASCII bytes when entered and 12 zero bytes when blank. Enable Hall extrema if you have all four values.

The desktop EXE defaults to `output.efw` in its own folder. Choose the output path and click **生成 EFW**. If the file exists, confirm the overwrite to replace it with the complete, verified EFW. The form displays the point count, file size, and CRC16 verification result.

## Windows CMD

Open Command Prompt in the project folder. Use the EXE or the CMD entry point with the same arguments. Keep the CMD file and EXE together.

```cmd
windows-x64\encoder-efw.exe --help
windows-x64\encoder-efw.cmd --version 1 --zeros 2K --p302 7500 --code B00000000000 --output "axis1-zero.efw"
windows-x64\encoder-efw.exe --version 1 --table "compensation.txt" --p302 7500 --hall 2600 1400 2700 1500 --code B00000000000 --output "axis1.efw"
```

The example values are placeholders. Supply the calibration data for your axis. The standalone Windows x64 EXE includes its Python runtime.

| Argument | Input |
| --- | --- |
| `--version` | U16 in decimal or `0x` hexadecimal. Version `1` is written as `00 01`. |
| `--table FILE` | UTF-8 comma-separated signed short values. A final comma is accepted. The input determines point count and order. |
| `--zeros COUNT` | Creates an all-zero compensation table. Use `1K` for 1,024 points, `2K` for 2,048 points or supply a positive integer count. |
| `--p302` | Required unsigned P3-02 calibration zero from 0 to 65,535. Enter it for either compensation input mode. |
| `--hall` | Optional four ADC counts in `A_MAX A_MIN B_MAX B_MIN` order. Each channel must satisfy `300 <= min < max <= 3600`. When omitted, eight zero bytes occupy the Hall fields. |
| `--code` | Exactly 12 ASCII bytes for the calibration identifier. |
| `--output` | Path to a new `.efw` file in an existing directory. |

Choose exactly one compensation input mode. The tool reports the input short count, compensation bytes and total EFW size after readback and mandatory CRC16 verification. A successful run returns exit code `0`. An input or write failure returns a nonzero exit code and prints a message to standard error.

| Input shorts | Compensation bytes | Total EFW bytes |
| ---: | ---: | ---: |
| 1,024 | 2,048 | 2,078 |
| 2,048 | 4,096 | 4,126 |

## Python source

From the project folder, run with Python 3.9 or later. The program uses the Python standard library.

```cmd
python -m encoder_efw.gui
python -m encoder_efw --help
python -m encoder_efw --version 1 --table "compensation.txt" --p302 7500 --code B00000000000 --output "axis1.efw"
python -m unittest discover -s tests
```

To rebuild the executables, run these commands with 64-bit Windows Python and PyInstaller installed. The desktop build uses the Python installation's Tcl/Tk components.

```cmd
python -m PyInstaller --onefile --console --noupx --name encoder-efw --paths "%CD%" --distpath windows-x64 --workpath "%TEMP%\encoder-efw-generator\build" --specpath "%TEMP%\encoder-efw-generator" "%CD%\encoder_efw\__main__.py"
python -m PyInstaller --onefile --windowed --noupx --name encoder-efw-gui --paths "%CD%" --distpath windows-x64 --workpath "%TEMP%\encoder-efw-generator\build" --specpath "%TEMP%\encoder-efw-generator" "%CD%\encoder_efw\gui.py"
```

## Target compatibility

The current SMA-CNSL firmware expects 2,048 shorts per axis. Use 1K or another count with a target that supports the corresponding record length.

These Windows builds use Python 3.9.13 and PyInstaller 6.21.0. For project-managed encrypted tables on this workstation, use the approved local interpreter to run `python -m encoder_efw.gui` or `python -m encoder_efw` from the project folder.
