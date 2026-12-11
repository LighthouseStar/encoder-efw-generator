"""Windows desktop interface for the EFW generator."""

import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText
from typing import Callable

from encoder_efw.codec import SHORT_BYTES, CalibrationRecord, check_point_count
from encoder_efw.generator import write_efw
from encoder_efw.input_data import (
    parse_pasted_compensation,
    parse_version,
    parse_zero_count,
    read_compensation_table,
)


def _number(label: str, text: str, parse: Callable[[str], int] = int) -> int:
    try:
        return parse(text.strip())
    except ValueError as exc:
        raise ValueError(f"请填写有效的{label}。") from exc


class GeneratorWindow(ttk.Frame):
    def __init__(self, root: tk.Tk) -> None:
        super().__init__(root, padding=18)
        root.title("编码器 EFW 生成器")
        self.pack(fill="both", expand=True)
        self.columnconfigure(0, weight=1)
        self.source = tk.StringVar(self, "table")
        self.table_path = tk.StringVar(self)
        self.zero_count = tk.StringVar(self, "2K")
        self.version = tk.StringVar(self, "1")
        self.p302 = tk.StringVar(self, "0")
        self.code = tk.StringVar(self)
        self.use_hall = tk.BooleanVar(self)
        self.hall = [tk.StringVar(self) for _ in range(4)]
        self.output_directory = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path.cwd()
        self.output_path = tk.StringVar(self, str(self.output_directory / "output.efw"))
        self.status = tk.StringVar(self)

        self._add_source()
        self._add_calibration()
        self._add_output()
        ttk.Label(self, textvariable=self.status, wraplength=440).grid(
            row=3, column=0, sticky="w", pady=(6, 0)
        )
        ttk.Button(self, text="生成 EFW", command=self.generate).grid(
            row=3, column=1, sticky="e", padx=(12, 0), pady=(6, 0)
        )
        self._select_source()
        self._toggle_hall()
        self.table_entry.focus_set()

    def _panel(self, title: str, row: int) -> ttk.LabelFrame:
        panel = ttk.LabelFrame(self, text=title, padding=12)
        panel.grid(row=row, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        return panel

    def _add_source(self) -> None:
        panel = self._panel("补偿数据", 0)
        panel.columnconfigure(1, weight=1)
        ttk.Radiobutton(
            panel, text="补偿表文件", variable=self.source, value="table", command=self._select_source
        ).grid(row=0, column=0, sticky="w", padx=(0, 12))
        self.table_entry = ttk.Entry(panel, textvariable=self.table_path, width=44)
        self.table_entry.grid(row=0, column=1, sticky="ew")
        self.table_button = ttk.Button(panel, text="浏览…", command=self._browse_table)
        self.table_button.grid(row=0, column=2, padx=(8, 0))
        ttk.Radiobutton(
            panel, text="粘贴补偿表", variable=self.source, value="paste", command=self._select_source
        ).grid(row=1, column=0, sticky="w", pady=(8, 0))
        ttk.Label(panel, text="Ctrl+V 粘贴，以逗号、Tab 或换行分隔").grid(
            row=1, column=1, columnspan=2, sticky="w", pady=(8, 0)
        )
        self.paste_text = ScrolledText(panel, width=45, height=6, wrap="word", undo=True)
        self.paste_text.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(6, 0))
        ttk.Radiobutton(
            panel, text="全零表点数", variable=self.source, value="zeros", command=self._select_source
        ).grid(row=3, column=0, sticky="w", pady=(8, 0))
        self.count_entry = ttk.Combobox(panel, textvariable=self.zero_count, values=("1K", "2K"), width=12)
        self.count_entry.grid(row=3, column=1, sticky="w", pady=(8, 0))

    def _add_calibration(self) -> None:
        panel = self._panel("轴校准参数", 1)
        for column in range(4):
            panel.columnconfigure(column, weight=1)
        fields = (
            ("版本号", self.version, 14),
            ("P3-02 校准零位", self.p302, 14),
            ("校准编号（可选，12 个 ASCII 字符）", self.code, 23),
        )
        for column, (label, value, width) in enumerate(fields):
            ttk.Label(panel, text=label).grid(row=0, column=column, sticky="w", padx=(0, 10))
            ttk.Entry(panel, textvariable=value, width=width).grid(
                row=1, column=column, sticky="ew", padx=(0, 10), pady=(4, 0)
            )
        ttk.Checkbutton(panel, text="填写 Hall 极值", variable=self.use_hall, command=self._toggle_hall).grid(
            row=2, column=0, columnspan=4, sticky="w", pady=(12, 6)
        )
        self.hall_entries = []
        for column, (label, value) in enumerate(zip(("A_MAX", "A_MIN", "B_MAX", "B_MIN"), self.hall)):
            ttk.Label(panel, text=label).grid(row=3, column=column, sticky="w")
            entry = ttk.Entry(panel, textvariable=value, width=10)
            entry.grid(row=4, column=column, sticky="ew", padx=(0, 10), pady=(4, 0))
            self.hall_entries.append(entry)

    def _add_output(self) -> None:
        panel = self._panel("输出文件", 2)
        panel.columnconfigure(0, weight=1)
        ttk.Entry(panel, textvariable=self.output_path).grid(row=0, column=0, sticky="ew")
        ttk.Button(panel, text="另存为…", command=self._browse_output).grid(
            row=0, column=1, padx=(8, 0)
        )

    def _select_source(self) -> None:
        source = self.source.get()
        table_state = "!disabled" if source == "table" else "disabled"
        self.table_entry.state([table_state])
        self.table_button.state([table_state])
        self.count_entry.state(["!disabled" if source == "zeros" else "disabled"])
        if source == "paste":
            self.paste_text.grid()
            self.paste_text.focus_set()
        else:
            self.paste_text.grid_remove()

    def _toggle_hall(self) -> None:
        state = "!disabled" if self.use_hall.get() else "disabled"
        for entry in self.hall_entries:
            entry.state([state])

    def _browse_table(self) -> None:
        filename = filedialog.askopenfilename(
            parent=self, title="选择补偿表", filetypes=[("补偿表", "*.txt *.csv"), ("所有文件", "*.*")]
        )
        if filename:
            self.table_path.set(filename)

    def _browse_output(self) -> None:
        output = self.output_directory / (self.output_path.get().strip() or "output.efw")
        filename = filedialog.asksaveasfilename(
            parent=self, title="选择 EFW 保存路径", defaultextension=".efw",
            initialdir=str(output.parent), initialfile=output.name,
            filetypes=[("EFW 文件", "*.efw")], confirmoverwrite=False
        )
        if filename:
            self.output_path.set(filename)

    def _compensation(self) -> tuple[int, ...]:
        source = self.source.get()
        if source == "paste":
            text = self.paste_text.get("1.0", "end-1c")
            if not text.strip():
                raise ValueError("请粘贴补偿表数值。")
            return parse_pasted_compensation(text)
        if source == "table":
            filename = self.table_path.get().strip()
            if not filename:
                raise ValueError("请选择补偿表文件。")
            return read_compensation_table(Path(filename))
        count = _number("全零表点数", self.zero_count.get(), parse_zero_count)
        check_point_count(count)
        return (0,) * count

    def generate(self) -> None:
        self.status.set("")
        try:
            filename = self.output_path.get().strip()
            if not filename:
                raise ValueError("请填写或选择 EFW 输出路径。")
            version = _number("版本号", self.version.get(), parse_version)
            p302 = _number(" P3-02 校准零位", self.p302.get())
            hall = None
            if self.use_hall.get():
                a_max, a_min, b_max, b_min = (
                    _number(f" {label}", value.get())
                    for label, value in zip(("A_MAX", "A_MIN", "B_MAX", "B_MIN"), self.hall)
                )
                hall = (a_max, a_min, b_max, b_min)
            compensation = self._compensation()
            code = self.code.get() or "\0" * 12
            record = CalibrationRecord(version, compensation, p302, hall, code)
            output = self.output_directory / filename
            try:
                size = write_efw(output, record)
            except FileExistsError:
                confirmed = messagebox.askyesno(
                    "覆盖 EFW 文件", f"以下文件已存在。\n{output}\n\n是否覆盖？",
                    default=messagebox.NO, parent=self
                )
                if not confirmed:
                    self.status.set("已取消覆盖")
                    return
                size = write_efw(output, record, overwrite=True)
        except UnicodeDecodeError:
            self._show_error("无法以 UTF-8 读取补偿表。若文件受公司加密保护，请用获准的 Python 启动界面。")
        except (OSError, ValueError) as exc:
            self._show_error(str(exc))
        except MemoryError:
            self._show_error("内存不足，请检查全零表点数。")
        else:
            count = len(compensation)
            self.status.set(
                f"已生成 · {count:,} 点 · 补偿表 {count * SHORT_BYTES:,} 字节 · "
                f"EFW {size:,} 字节 · CRC16 校验通过"
            )

    def _show_error(self, detail: str) -> None:
        self.status.set("生成失败")
        messagebox.showerror("EFW 生成失败", detail, parent=self)


def main() -> None:
    root = tk.Tk()
    GeneratorWindow(root)
    root.mainloop()


if __name__ == "__main__":
    main()
