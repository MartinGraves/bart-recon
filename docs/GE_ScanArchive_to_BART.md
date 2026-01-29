# Converting GE ScanArchive to BART format via ISMRMRD

This document describes a **reproducible, end-to-end workflow** for converting **GE ScanArchive HDF5 files** into **BART-compatible `.cfl/.hdr` files**, using **ISMRMRD** as the intermediate representation.

The pipeline is:

```
GE ScanArchive (.h5)
        ↓
   ge2ismrmrd
        ↓
ISMRMRD HDF5 (.h5)
        ↓
 Python export
        ↓
BART (.cfl / .hdr)
```

This guide reflects a *working, debugged* pipeline suitable for research use.

---

## 1. Prerequisites

### System
- Linux (tested on openSUSE Leap 15.x)
- GCC ≥ 12 (required for BART)
- CMake ≥ 3.21
- Python ≥ 3.9 (conda recommended)

### Required software
- GE Orchestra SDK (**runtime/libs only**, no C++ development required)
- ISMRMRD
- ge_to_ismrmrd
- BART
- Python packages:
  - `numpy`
  - `h5py`
  - `ismrmrd`
  - `matplotlib` (optional, for inspection)

---

## 2. Build and install ISMRMRD

```bash
git clone https://github.com/ismrmrd/ismrmrd.git
cd ismrmrd
mkdir build && cd build

cmake .. \
  -DCMAKE_INSTALL_PREFIX=$HOME/local/ismrmrd

make -j
make install
```

Verify installation:

```bash
ls $HOME/local/ismrmrd/lib64/cmake/ISMRMRD/ISMRMRDConfig.cmake
```

---

## 3. Build and install `ge_to_ismrmrd`

```bash
git clone https://github.com/ismrmrd/ge_to_ismrmrd.git
cd ge_to_ismrmrd
mkdir build && cd build
```

Configure (example paths):

```bash
cmake .. \
  -DCMAKE_INSTALL_PREFIX=$HOME/local/ge-tools \
  -DISMRMRD_DIR=$HOME/local/ismrmrd/lib64/cmake/ISMRMRD \
  -DHDF5_ROOT=/opt/orchestra/orchestra-sdk-libs_3.0.3/3p
```

Build and install:

```bash
make -j
make install
```

Ensure runtime linking:

```bash
export LD_LIBRARY_PATH=$HOME/local/ge-tools/lib:$HOME/local/ismrmrd/lib64:$LD_LIBRARY_PATH
```

Test:

```bash
$HOME/local/ge-tools/bin/ge2ismrmrd -h
```

---

## 4. Convert GE ScanArchive → ISMRMRD

```bash
ge2ismrmrd ScanArchive_XXXX.h5 converted_data.h5
```

Inspect the output:

```bash
h5ls converted_data.h5
```

Typical ISMRMRD structure:

```
/dataset/data
/dataset/xml
```

---

## 5. Inspect acquisition structure (critical step)

Before exporting to BART, determine **how spatial dimensions are encoded**.

```python
import ismrmrd

d = ismrmrd.Dataset("converted_data.h5", "dataset")

slices = set()
kz = set()

for i in range(d.number_of_acquisitions()):
    a = d.read_acquisition(i)
    slices.add(int(a.idx.slice))
    kz.add(int(a.idx.kspace_encode_step_2))

print("Unique idx.slice:", sorted(slices))
print("Unique kz:", sorted(kz))

d.close()
```

Interpretation:

| Case | Meaning |
|----|----|
| `idx.slice` varies, `kspace_encode_step_2 = 0` | 2D multi-slice |
| `kspace_encode_step_2` varies | 3D acquisition |

Non-contiguous slice indices (e.g. `[0,2,4,6,…]`) are common and **must be remapped**.

---

## 6. Export ISMRMRD → BART (Python)

Key rules:

- Use `idx.slice` for **2D multi-slice**
- Remap slice numbers to `0…Ns-1`
- BART dimensions are always **16D**:
  ```
  [X, Y, Slice, Coil, Time, ...]
  ```

### Example exporter logic

```python
import numpy as np
import ismrmrd

dset = ismrmrd.Dataset("converted_data.h5", "dataset")

Nx = dset.read_acquisition(0).number_of_samples
Nc = dset.read_acquisition(0).active_channels

Ny = max(
    dset.read_acquisition(i).idx.kspace_encode_step_1
    for i in range(dset.number_of_acquisitions())
) + 1

slice_vals = sorted({
    int(dset.read_acquisition(i).idx.slice)
    for i in range(dset.number_of_acquisitions())
})

sl_map = {s: i for i, s in enumerate(slice_vals)}
Ns = len(slice_vals)

kspace = np.zeros((Nx, Ny, Ns, Nc), dtype=np.complex64)

for i in range(dset.number_of_acquisitions()):
    a = dset.read_acquisition(i)
    ky = a.idx.kspace_encode_step_1
    sl = sl_map[int(a.idx.slice)]
    kspace[:, ky, sl, :] = a.data.T

dset.close()
```

---

## 7. Write BART `.cfl / .hdr`

```python
def writecfl(name, array):
    array = np.asarray(array, order="F")
    dims = list(array.shape) + [1] * (16 - array.ndim)

    with open(name + ".hdr", "w") as f:
        f.write("# Dimensions\n")
        f.write(" ".join(map(str, dims)) + "\n")

    data = np.empty(array.size * 2, dtype=np.float32)
    data[0::2] = array.real.flatten(order="F")
    data[1::2] = array.imag.flatten(order="F")
    data.tofile(name + ".cfl")
```

```python
writecfl("kspace", kspace)
```

---

## 8. Reconstruct in BART

```bash
bart fft -i 3 kspace img
```

Inspect dimensions:

```bash
cat img.hdr
```

Example:

```
256 256 6 1 1 1 1 1 1 1 1 1 1 1 1 1
```

---

## 9. View result

Single slice:

```bash
bart slice 2 3 img img_s3
bart toimg img_s3 s3.png
xdg-open s3.png
```

Alternatively, use a Python-based viewer for window/level, phase, ROIs, etc.

---

## 10. Common pitfalls

| Issue | Cause | Fix |
|----|----|----|
| Only 1 slice in BART | `idx.slice` ignored | Export slice dimension explicitly |
| `Position out of range` | Wrong slice dimension | Inspect `.hdr` line 2 |
| Converted HDF5 much larger | ISMRMRD stores float32 complex | Expected |
| `abs` missing in BART | Older BART build | Use `cabs`, `rss`, or Python |

---

## 11. Summary

- **GE ScanArchive ≠ ISMRMRD**
- **ISMRMRD ≠ BART**
- The **Python export step** defines the reconstruction geometry
- Always inspect:
  - `idx.slice`
  - `kspace_encode_step_1/2`
  - `.hdr` dimensions

Once the mapping is correct, **BART works exactly as expected**.

---

### Optional extensions
- ESPIRiT / SENSE reconstruction
- MRS support
- Pixel spacing propagation from XML
- Automated QC plots
- GUI viewer integration

Contributions welcome.
