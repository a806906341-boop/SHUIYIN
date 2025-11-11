import os
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from watermark_remover import process_folder, OCRUnavailableError


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("一键AI水印去除 - 桌面版")
        self.geometry("640x360")
        self.resizable(False, False)

        self.folder_path = tk.StringVar()
        self.status_text = tk.StringVar(value="请选择一个包含图片的文件夹")
        self.output_dir = None

        self._build_ui()

    def _build_ui(self):
        container = ttk.Frame(self, padding=16)
        container.pack(fill=tk.BOTH, expand=True)

        title = ttk.Label(container, text="一键AI水印去除", font=("Microsoft YaHei", 14, "bold"))
        title.pack(anchor=tk.W)

        hint = ttk.Label(
            container,
            text=(
                "按创建时间排序处理，仅移除图片中AI生成标识文字（如：豆包生成、SORA生成、即梦生成等）。\n"
                "处理结果将输出到同级目录下的“原文件夹名_AI去水印”，并重命名为 1, 2, 3 ..."
            ),
            wraplength=600,
        )
        hint.pack(anchor=tk.W, pady=(8, 12))

        path_row = ttk.Frame(container)
        path_row.pack(fill=tk.X)

        ttk.Label(path_row, text="目标文件夹：").pack(side=tk.LEFT)
        entry = ttk.Entry(path_row, textvariable=self.folder_path, width=60)
        entry.pack(side=tk.LEFT, padx=6)
        ttk.Button(path_row, text="选择文件夹", command=self.choose_folder).pack(side=tk.LEFT)

        btn_row = ttk.Frame(container)
        btn_row.pack(fill=tk.X, pady=(12, 6))
        self.run_btn = ttk.Button(btn_row, text="开始处理", command=self.start_process)
        self.run_btn.pack(side=tk.LEFT)
        self.open_btn = ttk.Button(btn_row, text="打开输出文件夹", command=self.open_output)
        self.open_btn.pack(side=tk.LEFT, padx=6)
        self.open_btn.state(["disabled"])  # 初始不可用

        status = ttk.Label(container, textvariable=self.status_text, foreground="#444")
        status.pack(fill=tk.X, pady=(8, 0))

        self.log = tk.Text(container, height=10)
        self.log.pack(fill=tk.BOTH, expand=True, pady=(8, 0))
        self.log.configure(state=tk.DISABLED)

    def append_log(self, line: str):
        self.log.configure(state=tk.NORMAL)
        self.log.insert(tk.END, line + "\n")
        self.log.see(tk.END)
        self.log.configure(state=tk.DISABLED)

    def choose_folder(self):
        path = filedialog.askdirectory(title="选择图片所在文件夹")
        if path:
            self.folder_path.set(path)
            self.status_text.set(f"已选择：{path}")

    def start_process(self):
        folder = self.folder_path.get().strip()
        if not folder:
            messagebox.showwarning("提示", "请先选择文件夹")
            return
        if not os.path.isdir(folder):
            messagebox.showerror("错误", "选择的路径不是有效的文件夹")
            return

        self.run_btn.state(["disabled"])  # 禁用按钮，避免重复点击
        self.open_btn.state(["disabled"])  # 处理前禁用打开输出
        self.status_text.set("正在处理，请稍候...")
        self.append_log("开始处理：" + folder)

        def worker():
            try:
                result = process_folder(folder)
                self.output_dir = result.get("output_dir")
                processed = result.get("processed", 0)
                errors = result.get("errors", [])

                self.status_text.set(
                    f"处理完成，已输出到：{self.output_dir}（共 {processed} 张）"
                )
                if errors:
                    self.append_log("出现以下处理警告/错误：")
                    for e in errors:
                        self.append_log("- " + e)
                else:
                    self.append_log("全部处理成功！")
                self.open_btn.state(["!disabled"])  # 允许打开输出
            except OCRUnavailableError as e:
                self.status_text.set("OCR未安装或不可用，请检查依赖")
                messagebox.showerror("错误", str(e))
            except Exception as e:
                self.status_text.set("未知错误，请查看日志")
                self.append_log("错误：" + str(e))
            finally:
                self.run_btn.state(["!disabled"])  # 恢复按钮

        threading.Thread(target=worker, daemon=True).start()

    def open_output(self):
        if not self.output_dir:
            messagebox.showinfo("提示", "尚未生成输出文件夹")
            return
        try:
            # Windows 打开资源管理器
            os.startfile(self.output_dir)
        except Exception as e:
            messagebox.showerror("错误", f"无法打开输出文件夹：{e}")


if __name__ == "__main__":
    app = App()
    app.mainloop()