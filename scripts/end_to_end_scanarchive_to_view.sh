#!/usr/bin/env bash
set -euo pipefail

# Minimal end-to-end ScanArchive → display pipeline

SCAN_DIR=$1
ISMRMRD_OUT=$2
BART_OUT=$3
SCRIPTS=$4
ENV=$5

source "$HOME/miniconda3/etc/profile.d/conda.sh"
conda activate "$ENV"

mkdir -p "$ISMRMRD_OUT" "$BART_OUT"

for sa in "$SCAN_DIR"/*.h5; do
  "$SCRIPTS/safe_ge2ismrmrd.sh" "$sa" "$ISMRMRD_OUT"
done

for f in "$ISMRMRD_OUT"/*.h5; do
  stem="$(basename "$f")"
  stem="${stem%%__ismrmrd__*}"
  python "$SCRIPTS/gui_ismrmrd_to_bart.py" --in "$f" --out "$BART_OUT/kspace_$stem"
done

python "$SCRIPTS/bart_viewer_gui.py"
