import tkinter as tk
from tkinter import ttk
from pathlib import Path
from tkinter import filedialog, messagebox

import ismrmd_to_bart
import bart_config


class IsmrmrdToBartGui:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("ISMRMRD -> BART")

        self.infile_var = tk.StringVar(value=str(bart_config.INPUT_ROOT))
        self.outroot_var = tk.StringVar(value=str(bart_config.OUTPUT_ROOT))
        self.preserve_var = tk.BooleanVar(value=bart_config.PRESERVE_TREE)
        self.status_var = tk.StringVar(value="Select an input file.")

        self._build_ui()

    def _build_ui(self) -> None:
        frm = tk.Frame(self.root, padx=8, pady=8)
        frm.pack(fill=tk.BOTH, expand=True)

        tk.Label(frm, text="Input file (.h5):").grid(row=0, column=0, sticky="w")
        tk.Entry(frm, textvariable=self.infile_var, width=60).grid(row=0, column=1, sticky="we", padx=6)
        tk.Button(frm, text="Browse", command=self._browse_infile).grid(row=0, column=2)

        tk.Label(frm, text="Output root:").grid(row=1, column=0, sticky="w", pady=(6, 0))
        tk.Entry(frm, textvariable=self.outroot_var, width=60).grid(row=1, column=1, sticky="we", padx=6, pady=(6, 0))
        tk.Button(frm, text="Browse", command=self._browse_outroot).grid(row=1, column=2, pady=(6, 0))

        tk.Checkbutton(frm, text="Preserve input directory tree", variable=self.preserve_var).grid(
            row=2, column=1, sticky="w", pady=(6, 0)
        )

        tk.Button(frm, text="Convert", command=self._convert).grid(row=3, column=1, sticky="e", pady=(10, 0))

        self.progress = ttk.Progressbar(frm, orient="horizontal", mode="determinate")
        self.progress.grid(row=4, column=0, columnspan=3, sticky="we", pady=(8, 0))

        tk.Label(frm, textvariable=self.status_var, anchor="w").grid(row=5, column=0, columnspan=3, sticky="we", pady=(6, 0))

        frm.columnconfigure(1, weight=1)

    def _browse_infile(self) -> None:
        initial = bart_config.INPUT_ROOT if bart_config.INPUT_ROOT.exists() else Path.cwd()
        path = filedialog.askopenfilename(
            title="Select ISMRMRD HDF5 file",
            initialdir=str(initial),
            filetypes=[("ISMRMRD HDF5", "*.h5"), ("All files", "*.*")],
        )
        if path:
            self.infile_var.set(path)

    def _browse_outroot(self) -> None:
        initial = bart_config.OUTPUT_ROOT if bart_config.OUTPUT_ROOT.exists() else Path.cwd()
        path = filedialog.askdirectory(title="Select output root", initialdir=str(initial))
        if path:
            self.outroot_var.set(path)

    def _convert(self) -> None:
        infile = Path(self.infile_var.get()).expanduser()
        outroot = Path(self.outroot_var.get()).expanduser()
        preserve = self.preserve_var.get()

        if not infile.exists():
            messagebox.showerror("Missing file", f"Input file not found:\n{infile}")
            return

        self.progress["value"] = 0
        self.progress["maximum"] = 1
        self.status_var.set("Converting...")
        self.root.update_idletasks()

        def _progress(current: int, total: int) -> None:
            self.progress["maximum"] = max(1, total)
            self.progress["value"] = current
            self.root.update_idletasks()

        try:
            outfile_base = ismrmd_to_bart.convert(
                infile,
                outroot,
                preserve_tree=preserve,
                progress_cb=_progress,
            )
        except Exception as exc:
            messagebox.showerror("Conversion failed", str(exc))
            self.status_var.set("Conversion failed.")
            return

        self.status_var.set(
            f"Wrote: {outfile_base.with_suffix('.cfl')} and {outfile_base.with_suffix('.hdr')}"
        )


def main() -> None:
    root = tk.Tk()
    IsmrmrdToBartGui(root)
    root.mainloop()


if __name__ == "__main__":
    main()
