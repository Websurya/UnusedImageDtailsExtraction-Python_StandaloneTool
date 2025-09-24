# gui_epub_image_checker.py
import os
import sys
import threading
import subprocess
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

# Import your existing script
import check_unreferred_images_local_updated as checker  # <- your file

APP_TITLE = "EPUB Unused Image & Pixel Checker"

def expected_report_path(epub_path: str) -> str:
    root, _ = os.path.splitext(epub_path)
    return f"{root}_image_check.txt"

def open_in_file_manager(path: str):
    folder = os.path.dirname(path)
    try:
        if sys.platform.startswith("win"):
            os.startfile(folder)  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.run(["open", folder], check=False)
        else:
            subprocess.run(["xdg-open", folder], check=False)
    except Exception as e:
        messagebox.showerror(APP_TITLE, f"Could not open folder:\n{e}")

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("560x240")
        self.resizable(False, False)

        # File chooser row
        frm = ttk.Frame(self, padding=12)
        frm.pack(fill=tk.BOTH, expand=True)

        ttk.Label(frm, text="EPUB file:").grid(row=0, column=0, sticky="w")
        self.path_var = tk.StringVar()
        self.ent_path = ttk.Entry(frm, textvariable=self.path_var, width=60)
        self.ent_path.grid(row=0, column=1, sticky="we", padx=(6, 6))
        ttk.Button(frm, text="Browse…", command=self.choose_file).grid(row=0, column=2, sticky="e")

        # Run button
        self.btn_run = ttk.Button(frm, text="Run Check", command=self.run_check)
        self.btn_run.grid(row=1, column=2, sticky="e", pady=(10, 0))

        # Progress + status
        self.progress = ttk.Progressbar(frm, orient="horizontal", mode="indeterminate", length=420)
        self.progress.grid(row=2, column=0, columnspan=3, sticky="we", pady=(12, 4))
        self.status_var = tk.StringVar(value="Ready.")
        self.lbl_status = ttk.Label(frm, textvariable=self.status_var)
        self.lbl_status.grid(row=3, column=0, columnspan=3, sticky="w")

        # Output + open folder
        self.output_var = tk.StringVar(value="")
        self.lbl_output = ttk.Label(frm, textvariable=self.output_var, foreground="#006400", wraplength=520)
        self.lbl_output.grid(row=4, column=0, columnspan=2, sticky="w", pady=(8, 0))
        self.btn_open = ttk.Button(frm, text="Open Report Folder", command=self.open_output, state="disabled")
        self.btn_open.grid(row=4, column=2, sticky="e", pady=(8, 0))

        frm.columnconfigure(1, weight=1)

    def choose_file(self):
        path = filedialog.askopenfilename(
            title="Select an EPUB file",
            filetypes=[("EPUB files", "*.epub"), ("All files", "*.*")]
        )
        if path:
            self.path_var.set(path)
            self.output_var.set("")
            self.btn_open.configure(state="disabled")

    def run_check(self):
        epub_path = self.path_var.get().strip()
        if not epub_path:
            messagebox.showwarning(APP_TITLE, "Please choose an EPUB file.")
            return
        if not os.path.isfile(epub_path) or not epub_path.lower().endswith(".epub"):
            messagebox.showerror(APP_TITLE, "Selected file is not a valid .epub.")
            return

        # Disable UI and start progress
        self.btn_run.configure(state="disabled")
        self.progress.start(10)
        self.status_var.set("Processing… please wait.")
        self.output_var.set("")
        self.btn_open.configure(state="disabled")

        def worker():
            try:
                checker.check_epub_images(epub_path)
                report = expected_report_path(epub_path)
                msg = f"Done. Report: {report}"
                self.after(0, self.on_success, msg, report)
            except Exception as e:
                self.after(0, self.on_error, str(e))

        threading.Thread(target=worker, daemon=True).start()

    def on_success(self, msg: str, report_path: str):
        self.progress.stop()
        self.status_var.set("Completed successfully.")
        self.output_var.set(msg)
        self.btn_open.configure(state="normal")
        self.btn_run.configure(state="normal")

    def on_error(self, err: str):
        self.progress.stop()
        self.status_var.set("Failed.")
        messagebox.showerror(APP_TITLE, f"An error occurred:\n{err}")
        self.btn_run.configure(state="normal")

    def open_output(self):
        epub_path = self.path_var.get().strip()
        if epub_path:
            open_in_file_manager(expected_report_path(epub_path))

if __name__ == "__main__":
    App().mainloop()