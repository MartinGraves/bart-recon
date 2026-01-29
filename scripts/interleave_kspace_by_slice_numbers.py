#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np


# ---------- BART I/O ----------

def read_bart_hdr(hdr_path: Path) -> np.ndarray:
    lines = hdr_path.read_text(encoding="ascii", errors="replace").splitlines()
    if len(lines) < 2 or "Dimensions" not in lines[0]:
        raise ValueError(f"Not a BART hdr file: {hdr_path}")
    dims = np.array([int(x) for x in lines[1].split()], dtype=int)
    if dims.size != 16:
        raise ValueError(f"Expected 16 dims in hdr, got {dims.size}: {hdr_path}")
    return dims


def readcfl(base: Path) -> Tuple[np.ndarray, np.ndarray]:
    """
    Read BART .cfl/.hdr. Returns (complex ndarray, dims16).
    """
    base = Path(base)
    hdr = base.with_suffix(".hdr")
    cfl = base.with_suffix(".cfl")
    if not hdr.exists():
        raise FileNotFoundError(f"Missing hdr: {hdr}")
    if not cfl.exists():
        raise FileNotFoundError(f"Missing cfl: {cfl}")

    dims16 = read_bart_hdr(hdr)
    n_complex = int(np.prod(dims16, dtype=np.int64))
    need = n_complex * 2

    raw = np.fromfile(cfl, dtype=np.float32)
    if raw.size < need:
        raise ValueError(f"{cfl} too small: expected {need} float32, got {raw.size}")
    raw = raw[:need]

    z = raw[0::2] + 1j * raw[1::2]
    data = z.reshape(tuple(dims16.tolist()), order="F")
    return data, dims16


def writecfl(base: Path, arr: np.ndarray) -> None:
    """
    Write BART .cfl/.hdr. Writes 16 dims, Fortran order, complex64.
    """
    base = Path(base)
    arr = np.asfortranarray(np.asarray(arr, dtype=np.complex64))

    dims = list(arr.shape) + [1] * (16 - arr.ndim)
    base.with_suffix(".hdr").write_text(
        "# Dimensions\n" + " ".join(map(str, dims)) + "\n",
        encoding="ascii",
    )

    flat = arr.ravel(order="F")
    out = np.empty(flat.size * 2, dtype=np.float32)
    out[0::2] = flat.real
    out[1::2] = flat.imag
    out.tofile(base.with_suffix(".cfl"))


# ---------- Interleaving ----------

def validate_compatibility(dims_list: List[np.ndarray]) -> None:
    """
    Require all inputs to match in all dims except dim2 (slice).
    Also allow dim2 to vary (different number of slices per file).
    """
    ref = dims_list[0].copy()
    for i, d in enumerate(dims_list[1:], start=2):
        d2 = d.copy()
        ref2 = ref.copy()
        d2[2] = 1
        ref2[2] = 1
        if not np.array_equal(d2, ref2):
            raise ValueError(
                f"Input {i} dims incompatible.\n"
                f"Ref dims: {ref.tolist()}\n"
                f"This dims: {d.tolist()}\n"
                f"(All dims must match except dim2 (slice))"
            )


def parse_slice_map_json(path: Path) -> Dict[str, List[int]]:
    """
    JSON format:
    {
      "kspace_pass1": [0,2,4,6,8,10],
      "kspace_pass2": [1,3,5,7,9,11]
    }
    Keys are input basenames (without extension), or any name you’ll reference.
    """
    obj = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(obj, dict):
        raise ValueError("slice-map JSON must be an object/dict")
    out: Dict[str, List[int]] = {}
    for k, v in obj.items():
        if not isinstance(v, list) or not all(isinstance(x, int) for x in v):
            raise ValueError(f"slice-map entry for {k} must be list[int]")
        out[k] = v
    return out


def interleave_by_slice_numbers(
    inputs: List[Path],
    slice_numbers_per_input: List[List[int]],
    out_base: Path,
) -> None:
    """
    Interleave along BART dim2 using provided acquisition slice numbers.

    - Each input is a base path (without extension) or a .cfl/.hdr path.
    - slice_numbers_per_input[i] gives the acquisition slice label for each
      slice index 0..Ns_i-1 in that input.
    """
    # Normalise to base paths
    bases: List[Path] = []
    for p in inputs:
        p = Path(p)
        if p.suffix in (".cfl", ".hdr"):
            bases.append(p.with_suffix(""))
        else:
            bases.append(p)

    arrays = []
    dims_list = []
    ns_list = []

    for b in bases:
        arr, dims = readcfl(b)
        arrays.append(arr)
        dims_list.append(dims)
        ns_list.append(int(dims[2]))

    validate_compatibility(dims_list)

    # Check slice number lists match input slice counts
    for i, (ns, sls) in enumerate(zip(ns_list, slice_numbers_per_input), start=1):
        if len(sls) != ns:
            raise ValueError(
                f"Input {i} has {ns} slices (dim2) but you provided {len(sls)} slice numbers."
            )

    # Build global ordering: sort unique acquisition slice labels
    all_labels = sorted(set(x for sls in slice_numbers_per_input for x in sls))
    label_to_outidx = {lab: j for j, lab in enumerate(all_labels)}
    Ns_out = len(all_labels)

    # Ensure no duplicates across inputs unless you want overwrite (we forbid)
    seen = {}
    for i, sls in enumerate(slice_numbers_per_input):
        for j, lab in enumerate(sls):
            if lab in seen:
                raise ValueError(
                    f"Duplicate acquisition slice label {lab} in input {i+1} slice {j} "
                    f"(already seen in input {seen[lab][0]+1} slice {seen[lab][1]})."
                )
            seen[lab] = (i, j)

    # Allocate output: same as ref dims except dim2 = Ns_out
    ref_dims = dims_list[0].copy()
    out_dims = ref_dims.copy()
    out_dims[2] = Ns_out

    out_shape = tuple(out_dims.tolist())
    out_arr = np.zeros(out_shape, dtype=np.complex64, order="F")

    # Copy slices
    for arr, sls in zip(arrays, slice_numbers_per_input):
        for in_sl_idx, lab in enumerate(sls):
            out_sl_idx = label_to_outidx[lab]
            out_arr[:, :, out_sl_idx, ...] = arr[:, :, in_sl_idx, ...]

    writecfl(out_base, out_arr)
    print(f"Wrote interleaved BART: {out_base.with_suffix('.hdr')} and {out_base.with_suffix('.cfl')}")
    print(f"Output slices (dim2) = {Ns_out} with labels: {all_labels}")


# ---------- CLI ----------

def main():
    ap = argparse.ArgumentParser(
        description="Interleave multiple BART k-space .cfl/.hdr pairs into one, using acquisition slice numbers."
    )
    ap.add_argument(
        "--inputs",
        nargs="+",
        required=True,
        help="Input k-space bases or .cfl/.hdr paths (e.g. kspace_p1 kspace_p2).",
    )
    ap.add_argument(
        "--slice-map",
        required=True,
        help="JSON file mapping each input name to its acquisition slice numbers.",
    )
    ap.add_argument(
        "--out",
        required=True,
        help="Output base name (without extension), e.g. kspace_interleaved",
    )
    ap.add_argument(
        "--key-mode",
        choices=["basename", "given"],
        default="basename",
        help=(
            "How to match inputs to keys in slice-map JSON. "
            "'basename' (default) uses Path(input).stem; "
            "'given' uses the raw input string as provided."
        ),
    )
    args = ap.parse_args()

    slice_map = parse_slice_map_json(Path(args.slice_map))

    # Resolve slice-number list for each input in order
    slice_lists: List[List[int]] = []
    for raw in args.inputs:
        p = Path(raw)
        key = raw if args.key_mode == "given" else p.with_suffix("").name
        if key not in slice_map:
            raise KeyError(
                f"Input '{raw}' expected key '{key}' in slice-map JSON, but not found.\n"
                f"Available keys: {list(slice_map.keys())}"
            )
        slice_lists.append(slice_map[key])

    interleave_by_slice_numbers(
        inputs=[Path(x) for x in args.inputs],
        slice_numbers_per_input=slice_lists,
        out_base=Path(args.out),
    )


if __name__ == "__main__":
    main()
