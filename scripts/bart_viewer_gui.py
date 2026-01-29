import numpy as np
import tkinter as tk
from tkinter import filedialog, messagebox
from pathlib import Path
from dataclasses import dataclass, field

import matplotlib
matplotlib.use("TkAgg")

from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.widgets import RectangleSelector, EllipseSelector, LassoSelector
from matplotlib.path import Path as MplPath
import matplotlib.patches as mpatches


# -------------------- BART I/O --------------------

def read_bart_hdr(hdr_path: Path) -> np.ndarray:
    lines = hdr_path.read_text(encoding="ascii", errors="replace").splitlines()
    if len(lines) < 2 or "Dimensions" not in lines[0]:
        raise ValueError(f"Not a BART hdr file: {hdr_path}")
    dims = np.array([int(x) for x in lines[1].split()], dtype=int)
    if dims.size != 16:
        raise ValueError(f"Expected 16 dims in BART hdr, got {dims.size}: {hdr_path}")
    return dims


def read_bart_cfl(base: Path) -> tuple[np.ndarray, np.ndarray]:
    base = Path(base)
    hdr = base.with_suffix(".hdr")
    cfl = base.with_suffix(".cfl")
    if not hdr.exists():
        raise FileNotFoundError(f"Missing hdr: {hdr}")
    if not cfl.exists():
        raise FileNotFoundError(f"Missing cfl: {cfl}")

    dims16 = read_bart_hdr(hdr)
    n_complex = int(np.prod(dims16, dtype=np.int64))
    raw = np.fromfile(cfl, dtype=np.float32)

    need = n_complex * 2
    if raw.size < need:
        raise ValueError(f"CFL too small: expected {need} float32 values, got {raw.size}")

    raw = raw[:need]
    z = raw[0::2] + 1j * raw[1::2]
    data = z.reshape(tuple(dims16.tolist()), order="F")  # BART convention
    return data, dims16


# -------------------- Geometry / masks --------------------

def make_mask_from_path(path: MplPath, shape_hw: tuple[int, int]) -> np.ndarray:
    """Return boolean mask for a given Path in image coordinates (x=col, y=row)."""
    H, W = shape_hw
    yy, xx = np.mgrid[0:H, 0:W]
    pts = np.column_stack((xx.ravel(), yy.ravel()))
    mask = path.contains_points(pts).reshape(H, W)
    return mask


def rect_path(x0, y0, x1, y1) -> MplPath:
    verts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
    codes = [MplPath.MOVETO] + [MplPath.LINETO]*3 + [MplPath.CLOSEPOLY]
    return MplPath(verts, codes)


def ellipse_path(cx, cy, rx, ry, n=200) -> MplPath:
    t = np.linspace(0, 2*np.pi, n, endpoint=True)
    x = cx + rx * np.cos(t)
    y = cy + ry * np.sin(t)
    verts = np.column_stack([x, y]).tolist()
    verts.append(verts[0])
    codes = [MplPath.MOVETO] + [MplPath.LINETO]*(len(verts)-2) + [MplPath.CLOSEPOLY]
    return MplPath(verts, codes)


# -------------------- ROI model --------------------

@dataclass
class ROI:
    kind: str                   # "rect" | "ellipse" | "lasso"
    path: MplPath               # in display-image pixel coords (x=col, y=row)
    artist: object              # matplotlib patch/line handle
    stats: dict = field(default_factory=dict)


@dataclass
class LoadedBart:
    base: Path
    data: np.ndarray      # complex, 16D
    dims16: np.ndarray


# -------------------- App --------------------

class BartViewerApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("BART CFL Viewer (WL, Rotate/Flip, ROIs, Multi-View)")

        self.loaded: LoadedBart | None = None

        # BART axis conventions
        self.axis_x = 0
        self.axis_y = 1
        self.axis_slice = 2
        self.axis_coil = 3
        self.axis_time = 4

        self.slice_idx = tk.IntVar(value=1)
        self.coil_idx = tk.IntVar(value=0)
        self.time_idx = tk.IntVar(value=0)

        # Display selections
        self.display_mode = tk.StringVar(value="Magnitude")  # Magnitude/Real/Imag/Phase
        self.view_layout = tk.StringVar(value="Single")      # Single / 2x2 (Mag+Real+Imag+Phase)
        self.use_log = tk.BooleanVar(value=False)            # log for magnitude only (optional)

        # Pixel spacing for ROI area (mm)
        self.dx_mm = tk.DoubleVar(value=1.0)
        self.dy_mm = tk.DoubleVar(value=1.0)

        # Orientation controls
        self.rot_k = 0
        self.flip_lr = False
        self.flip_ud = False

        # Window/Level
        self.auto_wl = True
        self.window = None
        self.level = None

        # ROI management
        self.rois: list[ROI] = []
        self.roi_mode = tk.StringVar(value="none")  # none/rect/ellipse/lasso
        self._rect_selector = None
        self._ellipse_selector = None
        self._lasso_selector = None

        # WL drag state
        self._wl_dragging = False
        self._wl_start = None  # (x, y, window, level)

        # Matplotlib state
        self.fig = None
        self.axes = []          # list of axes in current layout
        self.images = []        # list of imshow artists
        self.cbars = []         # list of colorbars

        self._build_ui()
        self._build_figure(layout="Single")

    # ---------------- UI ----------------

    def _build_ui(self):
        top = tk.Frame(self.root)
        top.pack(side=tk.TOP, fill=tk.X, padx=8, pady=6)

        tk.Button(top, text="Load .cfl/.hdr", command=self.on_load).pack(side=tk.LEFT)
        tk.Button(top, text="Save PNG", command=self.on_save_png).pack(side=tk.LEFT, padx=(6, 0))

        tk.Button(top, text="Rotate 90°", command=self.on_rotate90).pack(side=tk.LEFT, padx=(12, 0))
        tk.Button(top, text="Flip L↔R", command=self.on_flip_lr).pack(side=tk.LEFT, padx=(6, 0))
        tk.Button(top, text="Flip U↕D", command=self.on_flip_ud).pack(side=tk.LEFT, padx=(6, 0))
        tk.Button(top, text="Reset view", command=self.on_reset_view).pack(side=tk.LEFT, padx=(6, 0))

        # Display mode + layout
        mode_bar = tk.Frame(self.root)
        mode_bar.pack(side=tk.TOP, fill=tk.X, padx=8, pady=(0, 4))

        tk.Label(mode_bar, text="Display:").pack(side=tk.LEFT)
        tk.OptionMenu(mode_bar, self.display_mode, "Magnitude", "Real", "Imag", "Phase",
                      command=lambda *_: self.redraw()).pack(side=tk.LEFT, padx=(6, 0))

        tk.Label(mode_bar, text="Layout:").pack(side=tk.LEFT, padx=(12, 0))
        tk.OptionMenu(mode_bar, self.view_layout, "Single", "2x2 (Mag+Real+Imag+Phase)",
                      command=self.on_layout_changed).pack(side=tk.LEFT, padx=(6, 0))

        tk.Checkbutton(mode_bar, text="Log (mag only)", variable=self.use_log,
                       command=self.redraw).pack(side=tk.LEFT, padx=(12, 0))

        # Pixel spacing
        sp = tk.Frame(self.root)
        sp.pack(side=tk.TOP, fill=tk.X, padx=8)
        tk.Label(sp, text="Pixel spacing (mm): dx=").pack(side=tk.LEFT)
        tk.Entry(sp, textvariable=self.dx_mm, width=7).pack(side=tk.LEFT)
        tk.Label(sp, text=" dy=").pack(side=tk.LEFT)
        tk.Entry(sp, textvariable=self.dy_mm, width=7).pack(side=tk.LEFT)
        tk.Label(sp, text="  (ROI area)").pack(side=tk.LEFT, padx=(8, 0))

        self.info_lbl = tk.Label(self.root, text="No file loaded.")
        self.info_lbl.pack(side=tk.TOP, fill=tk.X, padx=8, pady=(6, 6))

        controls = tk.Frame(self.root)
        controls.pack(side=tk.TOP, fill=tk.X, padx=8, pady=4)

        self.slice_scale = tk.Scale(controls, from_=1, to=1, orient=tk.HORIZONTAL,
                                    label="Slice index", variable=self.slice_idx,
                                    command=lambda _=None: self.redraw())
        self.slice_scale.pack(side=tk.TOP, fill=tk.X)

        self.coil_scale = tk.Scale(controls, from_=0, to=0, orient=tk.HORIZONTAL,
                                   label="Coil index (dim 3)", variable=self.coil_idx,
                                   command=lambda _=None: self.redraw())
        self.coil_scale.pack(side=tk.TOP, fill=tk.X)

        self.time_scale = tk.Scale(controls, from_=0, to=0, orient=tk.HORIZONTAL,
                                   label="Time/frame index (dim 4)", variable=self.time_idx,
                                   command=lambda _=None: self.redraw())
        self.time_scale.pack(side=tk.TOP, fill=tk.X)

        # ROI toolbar
        roi_bar = tk.Frame(self.root)
        roi_bar.pack(side=tk.TOP, fill=tk.X, padx=8, pady=(6, 2))

        tk.Label(roi_bar, text="ROI tool:").pack(side=tk.LEFT)
        for label, mode in [("None", "none"), ("Rectangle", "rect"), ("Ellipse", "ellipse"), ("Freehand", "lasso")]:
            tk.Radiobutton(roi_bar, text=label, variable=self.roi_mode, value=mode,
                           command=self.on_roi_mode_changed).pack(side=tk.LEFT, padx=(6, 0))

        tk.Button(roi_bar, text="Clear ROIs", command=self.clear_rois).pack(side=tk.LEFT, padx=(12, 0))

        # ROI stats output
        self.roi_text = tk.Text(self.root, height=8, width=120)
        self.roi_text.pack(side=tk.TOP, fill=tk.X, padx=8, pady=(2, 6))
        self.roi_text.insert("end", "ROI stats will appear here.\n")
        self.roi_text.config(state="disabled")

    def _build_figure(self, layout: str):
        """Create matplotlib figure + axes for layout."""
        if self.fig is not None:
            # destroy old canvas widget if exists
            try:
                self.canvas.get_tk_widget().destroy()
                self.toolbar.destroy()
            except Exception:
                pass

        self.fig = Figure(figsize=(8.5, 8.0), dpi=100)
        self.axes = []
        self.images = []
        self.cbars = []

        if layout == "Single":
            ax = self.fig.add_subplot(111)
            ax.set_axis_off()
            self.axes = [ax]
        else:
            # 2x2 grid
            axs = [
                self.fig.add_subplot(221),
                self.fig.add_subplot(222),
                self.fig.add_subplot(223),
                self.fig.add_subplot(224),
            ]
            for ax in axs:
                ax.set_axis_off()
            self.axes = axs

        self.canvas = FigureCanvasTkAgg(self.fig, master=self.root)
        self.canvas.get_tk_widget().pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        self.toolbar = NavigationToolbar2Tk(self.canvas, self.root)
        self.toolbar.update()

        # Mouse bindings for WL drag (only when ROI mode == none)
        self.canvas.mpl_connect("button_press_event", self.on_mouse_press)
        self.canvas.mpl_connect("button_release_event", self.on_mouse_release)
        self.canvas.mpl_connect("motion_notify_event", self.on_mouse_move)

        self.canvas.draw_idle()

    # ---------------- Load / save ----------------

    def on_load(self):
        path = filedialog.askopenfilename(
            title="Select BART .cfl or .hdr",
            filetypes=[("BART files", "*.cfl *.hdr"), ("All files", "*.*")]
        )
        if not path:
            return

        p = Path(path)
        base = p.with_suffix("")
        try:
            data, dims16 = read_bart_cfl(base)
        except Exception as e:
            messagebox.showerror("Load error", str(e))
            return

        self.loaded = LoadedBart(base=base, data=data, dims16=dims16)
        self._auto_choose_slice_axis()
        self._sync_sliders()

        # Reset display state
        self.on_reset_view()
        self.clear_rois()
        self.redraw()

    def on_save_png(self):
        if not self.loaded:
            messagebox.showinfo("Save", "Load a file first.")
            return

        out = filedialog.asksaveasfilename(
            title="Save current view as PNG",
            defaultextension=".png",
            filetypes=[("PNG", "*.png")]
        )
        if not out:
            return

        try:
            # Render current figure to file
            self.fig.savefig(out, bbox_inches="tight", pad_inches=0)
            messagebox.showinfo("Saved", f"Saved PNG:\n{out}")
        except Exception as e:
            messagebox.showerror("Save error", str(e))

    def on_layout_changed(self, *_):
        layout = self.view_layout.get()
        if layout == "Single":
            self._build_figure("Single")
        else:
            self._build_figure("2x2")
        # Re-attach ROI selectors on new axes
        self.on_roi_mode_changed()
        self.redraw()

    # ---------------- Orientation ----------------

    def on_rotate90(self):
        self.rot_k = (self.rot_k + 1) % 4
        self.redraw()

    def on_flip_lr(self):
        self.flip_lr = not self.flip_lr
        self.redraw()

    def on_flip_ud(self):
        self.flip_ud = not self.flip_ud
        self.redraw()

    def on_reset_view(self):
        self.rot_k = 0
        self.flip_lr = False
        self.flip_ud = False
        self.auto_wl = True
        self.window = None
        self.level = None
        self.redraw()

    # ---------------- ROI ----------------

    def on_roi_mode_changed(self):
        self._deactivate_selectors()
        mode = self.roi_mode.get()
        # Attach selectors to the first axes only (single-viewport ROI behaviour)
        # ROIs are computed on whichever image is currently shown in the first panel.
        ax = self.axes[0] if self.axes else None
        if ax is None:
            return

        if mode == "rect":
            self._rect_selector = RectangleSelector(
                ax, self._on_rect_select, useblit=True, button=[1], interactive=True
            )
        elif mode == "ellipse":
            self._ellipse_selector = EllipseSelector(
                ax, self._on_ellipse_select, useblit=True, button=[1], interactive=True
            )
        elif mode == "lasso":
            self._lasso_selector = LassoSelector(ax, onselect=self._on_lasso_select)

        self.canvas.draw_idle()

    def _deactivate_selectors(self):
        for sel in (self._rect_selector, self._ellipse_selector, self._lasso_selector):
            if sel is not None:
                try:
                    sel.set_active(False)
                except Exception:
                    pass
        self._rect_selector = None
        self._ellipse_selector = None
        self._lasso_selector = None

    def clear_rois(self):
        for roi in self.rois:
            try:
                roi.artist.remove()
            except Exception:
                pass
        self.rois.clear()
        self._update_roi_text()
        self.canvas.draw_idle()

    def _on_rect_select(self, eclick, erelease):
        x0, y0 = eclick.xdata, eclick.ydata
        x1, y1 = erelease.xdata, erelease.ydata
        if None in (x0, y0, x1, y1):
            return
        x0, x1 = sorted([x0, x1])
        y0, y1 = sorted([y0, y1])
        path = rect_path(x0, y0, x1, y1)

        patch = self.axes[0].add_patch(mpatches.Rectangle((x0, y0), x1-x0, y1-y0, fill=False, linewidth=2))
        self.rois.append(ROI(kind="rect", path=path, artist=patch))
        self._compute_all_roi_stats()
        self.canvas.draw_idle()

    def _on_ellipse_select(self, eclick, erelease):
        x0, y0 = eclick.xdata, eclick.ydata
        x1, y1 = erelease.xdata, erelease.ydata
        if None in (x0, y0, x1, y1):
            return

        cx = (x0 + x1) / 2.0
        cy = (y0 + y1) / 2.0
        rx = abs(x1 - x0) / 2.0
        ry = abs(y1 - y0) / 2.0
        if rx <= 0 or ry <= 0:
            return

        path = ellipse_path(cx, cy, rx, ry)
        patch = self.axes[0].add_patch(mpatches.Ellipse((cx, cy), width=2*rx, height=2*ry, fill=False, linewidth=2))
        self.rois.append(ROI(kind="ellipse", path=path, artist=patch))
        self._compute_all_roi_stats()
        self.canvas.draw_idle()

    def _on_lasso_select(self, verts):
        if len(verts) < 3:
            return
        path = MplPath(verts)
        xs, ys = zip(*(verts + [verts[0]]))
        line, = self.axes[0].plot(xs, ys, linewidth=2)
        self.rois.append(ROI(kind="lasso", path=path, artist=line))
        self._compute_all_roi_stats()
        self.canvas.draw_idle()

    def _compute_all_roi_stats(self):
        img = self._get_scalar_2d_for_stats()  # underlying scalar image for ROI stats (not windowed)
        H, W = img.shape
        dx = float(self.dx_mm.get())
        dy = float(self.dy_mm.get())

        for roi in self.rois:
            mask = make_mask_from_path(roi.path, (H, W))
            vals = img[mask]
            if vals.size == 0:
                roi.stats = {"n": 0}
                continue
            area_px = int(mask.sum())
            roi.stats = {
                "n": int(vals.size),
                "min": float(np.min(vals)),
                "max": float(np.max(vals)),
                "mean": float(np.mean(vals)),
                "std": float(np.std(vals, ddof=0)),
                "area_mm2": float(area_px * dx * dy),
            }

        self._update_roi_text()

    def _update_roi_text(self):
        self.roi_text.config(state="normal")
        self.roi_text.delete("1.0", "end")
        if not self.rois:
            self.roi_text.insert("end", "ROI stats will appear here.\n")
        else:
            self.roi_text.insert("end", f"ROIs: {len(self.rois)}   (stats on: {self._stats_mode_label()})\n")
            for i, roi in enumerate(self.rois, start=1):
                st = roi.stats
                if not st or st.get("n", 0) == 0:
                    self.roi_text.insert("end", f"  {i}. {roi.kind}: (empty)\n")
                else:
                    self.roi_text.insert(
                        "end",
                        f"  {i}. {roi.kind}: n={st['n']}  "
                        f"min={st['min']:.6g}  max={st['max']:.6g}  "
                        f"mean={st['mean']:.6g}  std={st['std']:.6g}  "
                        f"area={st['area_mm2']:.6g} mm^2\n"
                    )
        self.roi_text.config(state="disabled")

    def _stats_mode_label(self):
        # In 2x2 layout we keep ROI stats tied to current single-mode selection for simplicity
        return self.display_mode.get()

    # ---------------- Window/Level drag ----------------

    def on_mouse_press(self, event):
        if event.inaxes is None:
            return
        if event.button == 1 and self.roi_mode.get() == "none":
            self._wl_dragging = True

            # Initialise WL from the currently-selected scalar
            img = self._get_scalar_2d_for_display(mode=self.display_mode.get())
            if self.window is None or self.level is None or self.auto_wl:
                mn, mx = float(np.min(img)), float(np.max(img))
                self.level = 0.5 * (mn + mx)
                self.window = max(1e-12, mx - mn)
                self.auto_wl = False

            self._wl_start = (event.x, event.y, float(self.window), float(self.level))

    def on_mouse_release(self, event):
        self._wl_dragging = False
        self._wl_start = None

    def on_mouse_move(self, event):
        if not self._wl_dragging or self._wl_start is None:
            return
        if event.inaxes is None:
            return

        x0, y0, w0, l0 = self._wl_start
        dx = (event.x - x0)
        dy = (event.y - y0)

        new_level = l0 + dx * (w0 / 500.0)
        new_window = w0 * (1.0 + (-dy / 300.0))
        new_window = max(1e-12, new_window)

        self.level = new_level
        self.window = new_window
        self.redraw()

    # ---------------- Core extraction ----------------

    def _sync_sliders(self):
        if not self.loaded:
            return
        dims = self.loaded.dims16

        slice_count = max(1, int(dims[self.axis_slice]))
        self.slice_scale.config(to=slice_count)
        self.coil_scale.config(to=max(0, int(dims[self.axis_coil]) - 1))
        self.time_scale.config(to=max(0, int(dims[self.axis_time]) - 1))

        self.slice_idx.set(min(max(self.slice_idx.get(), 1), slice_count))
        self.coil_idx.set(min(self.coil_idx.get(), max(0, int(dims[self.axis_coil]) - 1)))
        self.time_idx.set(min(self.time_idx.get(), max(0, int(dims[self.axis_time]) - 1)))

    def _auto_choose_slice_axis(self):
        if not self.loaded:
            return
        dims = self.loaded.dims16
        if dims[2] > 1:
            self.axis_slice = 2
            return
        for ax in range(16):
            if dims[ax] > 1 and ax not in (0, 1, self.axis_coil, self.axis_time):
                self.axis_slice = ax
                return

    def _extract_2d_complex(self) -> np.ndarray:
        assert self.loaded is not None
        data = self.loaded.data
        dims = self.loaded.dims16

        idx = [0] * 16
        idx[self.axis_coil] = self.coil_idx.get() if dims[self.axis_coil] > 1 else 0
        idx[self.axis_time] = self.time_idx.get() if dims[self.axis_time] > 1 else 0
        idx[self.axis_slice] = (self.slice_idx.get() - 1) if dims[self.axis_slice] > 1 else 0

        slicer = []
        for ax in range(16):
            if ax in (self.axis_x, self.axis_y):
                slicer.append(slice(None))
            else:
                slicer.append(idx[ax])

        img = np.asarray(data[tuple(slicer)])
        img = np.squeeze(img)
        if img.ndim != 2:
            raise RuntimeError(f"Expected 2D complex image, got shape {img.shape}")
        return img

    def _apply_orient(self, img2d: np.ndarray) -> np.ndarray:
        out = img2d
        if self.rot_k:
            out = np.rot90(out, k=self.rot_k)
        if self.flip_lr:
            out = np.fliplr(out)
        if self.flip_ud:
            out = np.flipud(out)
        return out

    def _scalar_from_complex(self, cpx: np.ndarray, mode: str) -> np.ndarray:
        if mode == "Magnitude":
            mag = np.abs(cpx).astype(np.float32)
            if self.use_log.get():
                mag = np.log10(np.maximum(mag, 1e-6))
            return mag
        if mode == "Real":
            return np.real(cpx).astype(np.float32)
        if mode == "Imag":
            return np.imag(cpx).astype(np.float32)
        if mode == "Phase":
            return np.angle(cpx).astype(np.float32)
        raise ValueError(f"Unknown mode: {mode}")

    def _get_scalar_2d_for_display(self, mode: str) -> np.ndarray:
        cpx = self._extract_2d_complex()
        img = self._scalar_from_complex(cpx, mode)
        img = self._apply_orient(img)
        return img

    def _get_scalar_2d_for_stats(self) -> np.ndarray:
        # Stats correspond to current single-mode selection
        return self._get_scalar_2d_for_display(self.display_mode.get())

    def _apply_window_level(self, img: np.ndarray, mode: str) -> np.ndarray:
        """Return float32 in [0,1] using current WL. Phase uses fixed [-pi,pi] unless WL set."""
        if self.window is None or self.level is None or self.auto_wl:
            # initialise from this image
            if mode == "Phase":
                mn, mx = -np.pi, np.pi
            else:
                mn, mx = float(np.min(img)), float(np.max(img))
            self.level = 0.5 * (mn + mx)
            self.window = max(1e-12, mx - mn)
            self.auto_wl = False

        lo = self.level - self.window / 2.0
        hi = self.level + self.window / 2.0
        disp = (img - lo) / max(1e-12, (hi - lo))
        disp = np.clip(disp, 0.0, 1.0).astype(np.float32)
        return disp

    # ---------------- Redraw ----------------

    def redraw(self):
        if not self.loaded:
            return

        layout = self.view_layout.get()
        single_mode = self.display_mode.get()

        # Determine which panels/modes to render
        if layout == "Single":
            modes = [single_mode]
            titles = [single_mode]
        else:
            modes = ["Magnitude", "Real", "Imag", "Phase"]
            titles = ["Magnitude", "Real", "Imag", "Phase"]

        # Ensure figure matches layout
        want_layout = "Single" if layout == "Single" else "2x2"
        have_single = (len(self.axes) == 1)
        if (want_layout == "Single" and not have_single) or (want_layout != "Single" and have_single):
            self._build_figure(want_layout)
            self.on_roi_mode_changed()

        # Clear axes + remove old colorbars
        for cb in self.cbars:
            try:
                cb.remove()
            except Exception:
                pass
        self.cbars = []

        for ax in self.axes:
            ax.clear()
            ax.set_axis_off()

        # Render each panel
        panels = min(len(self.axes), len(modes))
        imgs_scalar = []
        imgs_disp = []
        for i in range(panels):
            mode = modes[i]
            img = self._get_scalar_2d_for_display(mode=mode)
            imgs_scalar.append(img)
            disp = self._apply_window_level(img, mode=mode) if (layout != "Single" or mode == single_mode) else self._apply_window_level(img, mode=mode)
            imgs_disp.append(disp)

        # Compute WL bounds (for colour bar labels)
        lo = self.level - self.window / 2.0 if (self.level is not None and self.window is not None) else None
        hi = self.level + self.window / 2.0 if (self.level is not None and self.window is not None) else None

        # Show panels + colour bars
        self.images = []
        for i in range(panels):
            ax = self.axes[i]
            ax.set_title(titles[i], fontsize=11)
            im = ax.imshow(imgs_disp[i], origin="lower", cmap="gray", interpolation="nearest")
            self.images.append(im)

            # colourbar with window bounds
            cb = self.fig.colorbar(im, ax=ax, fraction=0.046, pad=0.02)
            if lo is not None and hi is not None:
                cb.set_ticks([0.0, 1.0])
                cb.set_ticklabels([f"{lo:.4g}", f"{hi:.4g}"])
                cb.set_label("W/L", rotation=90)
            self.cbars.append(cb)

        # Re-draw ROI artists on the first axes (only)
        ax0 = self.axes[0]
        old_rois = self.rois
        self.rois = []
        for roi in old_rois:
            if roi.kind == "rect":
                verts = roi.path.vertices
                x0, y0 = verts[0]
                x1, y1 = verts[2]
                patch = ax0.add_patch(mpatches.Rectangle((x0, y0), x1-x0, y1-y0, fill=False, linewidth=2))
                self.rois.append(ROI(kind="rect", path=roi.path, artist=patch))
            elif roi.kind == "ellipse":
                verts = roi.path.vertices
                xs, ys = verts[:, 0], verts[:, 1]
                cx = (xs.max() + xs.min()) / 2.0
                cy = (ys.max() + ys.min()) / 2.0
                rx = (xs.max() - xs.min()) / 2.0
                ry = (ys.max() - ys.min()) / 2.0
                patch = ax0.add_patch(mpatches.Ellipse((cx, cy), width=2*rx, height=2*ry, fill=False, linewidth=2))
                self.rois.append(ROI(kind="ellipse", path=roi.path, artist=patch))
            elif roi.kind == "lasso":
                verts = roi.path.vertices.tolist()
                xs, ys = zip(*(verts + [verts[0]]))
                line, = ax0.plot(xs, ys, linewidth=2)
                self.rois.append(ROI(kind="lasso", path=roi.path, artist=line))

        self.on_roi_mode_changed()

        # Update ROI stats (on current display_mode selection)
        self._compute_all_roi_stats()

        # Info line
        dims = self.loaded.dims16.tolist()
        msg = (
            f"Loaded: {self.loaded.base.name} | dims16: {dims} | "
            f"slice={self.slice_idx.get()} (axis {self.axis_slice}) | coil={self.coil_idx.get()} | time={self.time_idx.get()} | "
            f"layout={layout} | mode={single_mode} | rot={self.rot_k*90}° flipLR={self.flip_lr} flipUD={self.flip_ud} | "
            f"W={self.window:.4g} L={self.level:.4g} (min={lo:.4g}, max={hi:.4g})"
        )
        self.info_lbl.config(text=msg)

        self.canvas.draw_idle()


def main():
    root = tk.Tk()
    app = BartViewerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
