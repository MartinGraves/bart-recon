# GE ScanArchive → BART (Command Summary)

This document is a **minimal, command-focused summary** of the steps required to convert a **GE ScanArchive** into **BART-compatible `.cfl/.hdr` files**, using **ISMRMRD** as an intermediate.

It is intended as a **quick reference / cheat sheet**.

---

## 0. Environment setup

```bash
# Paths (example)
export ISMRMRD_HOME=$HOME/local/ismrmrd
export GE_TOOLS_HOME=$HOME/local/ge-tools

export LD_LIBRARY_PATH=$GE_TOOLS_HOME/lib:$ISMRMRD_HOME/lib64:$LD_LIBRARY_PATH
```

Activate Python environment:

```bash
conda activate mri_py311
```

---

## 1. Convert GE ScanArchive → ISMRMRD

```bash
ge2ismrmrd ScanArchive_XXXX.h5 converted_data.h5
```

Verify output:

```bash
h5ls converted_data.h5
```

---

## 2. Inspect acquisition structure (critical)

```bash
python - << 'EOF'
import ismrmrd

d = ismrmrd.Dataset("converted_data.h5", "dataset")
slices = set()
kz = set()

for i in range(d.number_of_acquisitions()):
    a = d.read_acquisition(i)
    slices.add(int(a.idx.slice))
    kz.add(int(a.idx.kspace_encode_step_2))

print("idx.slice:", sorted(slices))
print("kz:", sorted(kz))
d.close()
EOF
```

Interpretation:

- **2D multi-slice** → `idx.slice` varies, `kspace_encode_step_2 = 0`
- **3D** → `kspace_encode_step_2` varies

---

## 3. Export ISMRMRD → BART (Python)

```bash
python ismrmd_to_bart.py
```

Expected output:

```text
kspace.hdr
kspace.cfl
```

Inspect dimensions:

```bash
cat kspace.hdr
```

Example:
```
256 256 6 8 1 1 1 1 1 1 1 1 1 1 1 1
```

---

## 4. Reconstruct in BART

```bash
bart fft -i 3 kspace img
```

Check image dimensions:

```bash
cat img.hdr
```

---

## 5. View result

```bash
bart slice 2 3 img img_s3
bart toimg img_s3 s3.png
xdg-open s3.png
```

Or launch the Python GUI viewer.

---

## Notes

- Slice dimension **must appear explicitly** in `.hdr`
- Non-contiguous `idx.slice` values must be remapped
- ISMRMRD data is always float32 complex → files will be larger than ScanArchive
- BART indices are **0-based**

---

## Minimal pipeline

```bash
ge2ismrmrd ScanArchive.h5 converted_data.h5
python ismrmd_to_bart.py
bart fft -i 3 kspace img
```

That’s it.
