import argparse
from pathlib import Path

import ismrmrd
import numpy as np

import bart_config

def writecfl(name: Path, arr: np.ndarray) -> None:
    name = Path(name)
    arr = np.asfortranarray(np.asarray(arr, dtype=np.complex64))
    dims = list(arr.shape) + [1] * (16 - arr.ndim)

    (name.with_suffix(".hdr")).write_text(
        "# Dimensions\n" + " ".join(map(str, dims)) + "\n",
        encoding="ascii"
    )

    flat = arr.ravel(order="F")
    out = np.empty(flat.size * 2, dtype=np.float32)
    out[0::2] = flat.real
    out[1::2] = flat.imag
    out.tofile(name.with_suffix(".cfl"))


def resolve_output_base(infile: Path, output_root: Path, preserve_tree: bool) -> Path:
    if preserve_tree:
        try:
            rel_parent = infile.resolve().parent.relative_to(bart_config.INPUT_ROOT.resolve())
        except ValueError:
            rel_parent = infile.parent
        outdir = output_root / rel_parent
    else:
        outdir = output_root
    outdir.mkdir(parents=True, exist_ok=True)
    return outdir / infile.stem


def convert(
    infile: Path,
    output_root: Path,
    preserve_tree: bool = True,
    progress_cb=None,
) -> Path:
    outfile_base = resolve_output_base(infile, output_root, preserve_tree)

    dset = ismrmrd.Dataset(str(infile), "dataset", create_if_needed=False)
    try:
        # Basic dims from first acquisition
        a0 = dset.read_acquisition(0)
        Nx = int(a0.number_of_samples)
        Nc = int(a0.active_channels)

        # Determine slice count from idx.slice over all acquisitions
        slices = set()
        for i in range(dset.number_of_acquisitions()):
            a = dset.read_acquisition(i)
            slices.add(int(a.idx.slice))
        slices = sorted(slices)
        Ns = len(slices)
        sl_map = {sl: i for i, sl in enumerate(slices)}

        # Determine Ny (max ky + 1)
        kys = set()
        for i in range(dset.number_of_acquisitions()):
            a = dset.read_acquisition(i)
            kys.add(int(a.idx.kspace_encode_step_1))
        Ny = max(kys) + 1 if kys else 1

        print(f"Nx={Nx}, Ny={Ny}, Nc={Nc}, Ns(slices)={Ns}")
        if Ns == 1:
            print("Warning: only 1 slice found in idx.slice. If you expected >1, tell me.")

        kspace = np.zeros((Nx, Ny, Ns, Nc, 1), dtype=np.complex64)

        filled = 0
        total = dset.number_of_acquisitions()
        for i in range(total):
            acq = dset.read_acquisition(i)
            ky = int(acq.idx.kspace_encode_step_1)
            sl = int(acq.idx.slice)

            if sl not in sl_map or not (0 <= ky < Ny):
                continue

            data = acq.data  # (coil, x)

            # Enforce coil count
            if data.shape[0] != Nc:
                continue

            # Crop/pad readout
            xlen = data.shape[1]
            if xlen > Nx:
                data = data[:, :Nx]
            elif xlen < Nx:
                tmp = np.zeros((Nc, Nx), dtype=data.dtype)
                tmp[:, :xlen] = data
                data = tmp

            kspace[:, ky, sl_map[sl], :, 0] = data.T
            filled += 1
            if progress_cb is not None:
                progress_cb(i + 1, total)

        writecfl(outfile_base, kspace)
        print("Wrote:", outfile_base.with_suffix(".cfl"), "and", outfile_base.with_suffix(".hdr"))
        print("Filled acquisitions:", filled, "of", dset.number_of_acquisitions())
        return outfile_base

    finally:
        dset.close()


def main():
    parser = argparse.ArgumentParser(description="Convert ISMRMRD dataset to BART CFL/HDR.")
    parser.add_argument(
        "infile",
        nargs="?",
        default=str(bart_config.INPUT_ROOT / "converted_data.h5"),
        help="Input ISMRMRD HDF5 file.",
    )
    parser.add_argument(
        "--output-root",
        default=str(bart_config.OUTPUT_ROOT),
        help="Output root directory for BART files.",
    )
    parser.add_argument(
        "--no-preserve-tree",
        action="store_true",
        help="Do not preserve input directory structure under output root.",
    )
    args = parser.parse_args()

    convert(
        Path(args.infile),
        Path(args.output_root),
        preserve_tree=not args.no_preserve_tree,
    )

if __name__ == "__main__":
    main()
