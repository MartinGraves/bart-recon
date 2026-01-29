# End-to-end pipeline: GE ScanArchive → ISMRMRD → BART → Interleave → Reconstruct → View

This guide walks through **single or batch conversion** of GE ScanArchives to ISMRMRD,
export to BART, interleaving by acquisition slice number, reconstruction, and GUI display.

---

## Pipeline summary

ScanArchive → ge2ismrmrd → ISMRMRD → gui_ismrmrd_to_bart.py → BART k-space  
→ interleave_kspace_by_slice_numbers.py → bart fft → bart_viewer_gui.py

---

## Environment setup

```bash
export GE_TOOLS_HOME=$HOME/local/ge-tools
export ISMRMRD_HOME=$HOME/local/ismrmrd
export PATH=$HOME/bin:$GE_TOOLS_HOME/bin:$PATH
export LD_LIBRARY_PATH=$GE_TOOLS_HOME/lib:$ISMRMRD_HOME/lib64:$LD_LIBRARY_PATH
conda activate mri_py311
```

---

## Single ScanArchive conversion

```bash
safe_ge2ismrmrd.sh ScanArchive_XXXX.h5 ismrmrd_out/
```

## Batch conversion

```bash
batch_ge2ismrmrd.sh scanarchives/ ismrmrd_out/
```

---

## ISMRMRD → BART

```bash
python gui_ismrmrd_to_bart.py --in input_ismrmrd.h5 --out kspace_STEM
```

---

## Slice map generation

```bash
python extract_slice_map.py input_ismrmrd.h5 slice_map.json
```

---

## Interleave k-space

```bash
python interleave_kspace_by_slice_numbers.py   --inputs kspace_pass1 kspace_pass2   --slice-map slice_map_all.json   --out kspace_interleaved
```

---

## Reconstruct and view

```bash
bart fft -i 3 kspace_interleaved img_interleaved
python bart_viewer_gui.py
```

---

## Notes

- Each ScanArchive is converted independently.
- Interleaving uses original `acq.idx.slice` values.
