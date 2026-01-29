#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'EOF'
Usage:
  batch_ge2ismrmrd.sh <indir> <outdir>

Example:
  batch_ge2ismrmrd.sh ~/mri_work/scanarchives ~/mri_work/ismrmrd_out
EOF
}

if [[ $# -ne 2 ]]; then
  usage
  exit 2
fi

INDIR="$1"
OUTDIR="$2"

if [[ ! -d "$INDIR" ]]; then
  echo "ERROR: Input directory not found: $INDIR" >&2
  exit 1
fi

mkdir -p "$OUTDIR"

shopt -s nullglob
files=( "$INDIR"/*.h5 )

if [[ ${#files[@]} -eq 0 ]]; then
  echo "No .h5 files found in $INDIR"
  exit 0
fi

for f in "${files[@]}"; do
  echo "=== Converting: $f"
  safe_ge2ismrmrd.sh "$f" "$OUTDIR"
done
