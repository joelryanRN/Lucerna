"""Offline Tkinter view for the archived warning comparison."""

from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Thread
import tkinter as tk
from tkinter import filedialog, ttk

from .archive import dataset_info, run_comparison


METRICS = (
    ("observed", "Recorded coverage"),
    ("reconstructed", "Widened coverage"),
    ("absolute_difference", "Coverage difference"),
    ("reduction_percent", "Difference as share of widened coverage"),
)


class StudyWindow(ttk.Frame):
    def __init__(self, root):
        super().__init__(root, padding=20)
        self.profile_path = None
        self.dataset = tk.StringVar(self, value="Open a dataset profile to begin.")
        self.provenance = tk.StringVar(self)
        self.snapshot = tk.StringVar(self)
        self.start = tk.StringVar(self)
        self.end = tk.StringVar(self)
        self.method = tk.StringVar(self, value="Hromada")
        self.result_scope = tk.StringVar(self)
        self.status = tk.StringVar(self, value="Choose a local dataset JSON file.")
        self.results = {key: tk.StringVar(self, value="—") for key, _ in METRICS}

        root.title("Lucerna")
        root.minsize(660, 405)
        root.columnconfigure(0, weight=1)
        root.rowconfigure(0, weight=1)
        self.grid(sticky="nsew")
        self.columnconfigure(0, weight=1)

        dataset = ttk.LabelFrame(self, text="Dataset", padding=12)
        dataset.grid(row=0, column=0, sticky="ew")
        dataset.columnconfigure(0, weight=1)
        ttk.Label(dataset, textvariable=self.dataset, wraplength=460).grid(
            row=0, column=0, sticky="w",
        )
        self.open_button = ttk.Button(dataset, text="Open dataset…", command=self.choose_profile)
        self.open_button.grid(row=0, column=1, sticky="e", padx=(12, 0))
        ttk.Label(dataset, textvariable=self.provenance, wraplength=580).grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(5, 0),
        )
        ttk.Label(dataset, textvariable=self.snapshot, wraplength=580).grid(
            row=2, column=0, columnspan=2, sticky="w",
        )

        controls = ttk.Frame(self)
        controls.grid(row=1, column=0, sticky="ew", pady=(16, 4))
        controls.columnconfigure((0, 1), weight=1)
        self.start_entry = self._date_entry(controls, 0, "Window start", self.start)
        self.end_entry = self._date_entry(controls, 1, "Window end (exclusive)", self.end)
        ttk.Label(controls, text="Method").grid(row=0, column=2, sticky="w")
        self.method_box = ttk.Combobox(
            controls, textvariable=self.method, values=("Hromada", "Legacy"), width=11,
        )
        self.method_box.grid(row=1, column=2, sticky="ew", pady=(3, 0))
        self.run_button = ttk.Button(controls, text="Run comparison", command=self.compare)
        self.run_button.grid(row=1, column=3, sticky="e", padx=(12, 0), pady=(3, 0))
        ttk.Label(self, text="Use ISO dates or timestamps with a UTC offset.").grid(
            row=2, column=0, sticky="w",
        )

        results = ttk.LabelFrame(self, text="Warning exposure", padding=12)
        results.grid(row=3, column=0, sticky="ew", pady=(16, 0))
        results.columnconfigure(0, weight=1)
        ttk.Label(results, textvariable=self.result_scope, wraplength=580).grid(
            row=0, column=0, columnspan=2, sticky="w",
        )
        for row, (key, label) in enumerate(METRICS, 1):
            ttk.Label(results, text=label).grid(row=row, column=0, sticky="w", pady=3)
            ttk.Label(results, textvariable=self.results[key]).grid(
                row=row, column=1, sticky="e", padx=(12, 0),
            )

        ttk.Label(self, textvariable=self.status, wraplength=580).grid(
            row=4, column=0, sticky="w", pady=(12, 0),
        )
        self._set_busy(False)

    @staticmethod
    def _date_entry(controls, column, label, value):
        ttk.Label(controls, text=label).grid(row=0, column=column, sticky="w")
        entry = ttk.Entry(controls, textvariable=value, width=23)
        entry.grid(row=1, column=column, sticky="ew", padx=(0, 10), pady=(3, 0))
        return entry

    def _set_busy(self, busy):
        self.open_button.configure(state="disabled" if busy else "normal")
        enabled = self.profile_path is not None and not busy
        state = "normal" if enabled else "disabled"
        for widget in (self.start_entry, self.end_entry, self.run_button):
            widget.configure(state=state)
        self.method_box.configure(state="readonly" if enabled else "disabled")

    def _clear_results(self):
        self.result_scope.set("")
        for value in self.results.values():
            value.set("—")

    def _background(self, task, finished, failure):
        # Tk values and widgets are only read or updated on the UI thread.
        completed = SimpleQueue()

        def work():
            try:
                completed.put((task(), None))
            except Exception as error:
                completed.put((None, error))

        def poll():
            try:
                value, error = completed.get_nowait()
            except Empty:
                self.after(50, poll)
                return

            try:
                if error is not None:
                    raise error
                finished(value)
            except Exception as error:
                self.status.set(f"{failure} {error}")
            finally:
                self._set_busy(False)

        self._set_busy(True)
        worker = Thread(target=work, daemon=True)
        try:
            worker.start()
        except RuntimeError as error:
            self._set_busy(False)
            self.status.set(f"{failure} {error}")
            return
        self.after(50, poll)

    def choose_profile(self):
        selected = filedialog.askopenfilename(
            parent=self.winfo_toplevel(),
            title="Open a dataset profile",
            filetypes=(("Dataset JSON", "*.json"),),
        )
        if selected:
            self.open_profile(Path(selected))

    def open_profile(self, path):
        self.status.set("Reading dataset…")
        self._background(
            lambda: dataset_info(path),
            lambda info: self._show_profile(path, info),
            "Could not open the dataset.",
        )

    def _show_profile(self, path, info):
        start, end = info["window"]
        self.dataset.set(info["name"])
        self.provenance.set(info["provenance"] or "Source URL unavailable")
        self.snapshot.set(f'CSV SHA-256  {info["csv_sha256"]}')
        self.start.set(start)
        self.end.set(end)
        self.profile_path = path
        self._clear_results()
        self.status.set("Dataset ready.")

    def compare(self):
        path = self.profile_path
        if path is None:
            return
        method = self.method.get().lower()
        start = self.start.get().strip() or None
        end = self.end.get().strip() or None
        self._clear_results()
        self.status.set("Calculating warning coverage…")
        self._background(
            lambda: run_comparison(path, method=method, start=start, end=end),
            self._show_result,
            "Could not calculate coverage.",
        )

    def _show_result(self, result):
        start, end = result["window"]
        self.result_scope.set(f'{result["dataset"]} · {result["method"].capitalize()} · {start} to {end}')
        coverage = result["area_official"]
        for key, value in self.results.items():
            amount = coverage[key]
            if key == "reduction_percent":
                text = f"{amount:.2f}%" if amount is not None else "Undefined"
            else:
                text = f"{amount:,.2f} registry-area hours"
            value.set(text)
        self.status.set("Comparison complete.")


def launch(profile_path=None, *, smoke=False) -> int:
    """Open the desktop window or check its initial state without running a study."""
    root = tk.Tk()
    if smoke:
        root.withdraw()
    path = Path(profile_path) if profile_path is not None else None
    if smoke:
        try:
            window = StudyWindow(root)
            if path is not None:
                info = dataset_info(path)
                window._show_profile(path, info)
                window._set_busy(False)
                dates = (window.start.get(), window.end.get())
                if (window.dataset.get() != info["name"] or dates != tuple(info["window"])
                        or info["csv_sha256"] not in window.snapshot.get()):
                    raise RuntimeError("The window did not load the dataset defaults")
            root.update_idletasks()
            if (window.method.get() != "Hromada"
                    or window.run_button.instate(("!disabled",)) != (path is not None)):
                raise RuntimeError("The window did not initialize its controls")
            return 0
        finally:
            root.destroy()

    window = StudyWindow(root)
    if path is not None:
        window.open_profile(path)
    root.mainloop()
    return 0
