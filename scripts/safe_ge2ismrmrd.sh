#!/usr/bin/env bash
set -euo pipefail

# Safe wrapper around ge2ismrmrd:
# - never overwrites output
# - auto-names output based on input
# - creates a log file
# - supports optional output directory

usage() {
  cat <<'EOF'
Usage:
  safe_ge2ismrmrd.sh <ScanArchive.h5> [outdir]

Examples:
  safe_ge2ismrmrd.sh ScanArchive_70001MRS11_20251204_181018162.h5
  safe_ge2ismrmrd.sh /data/ScanArchive_*.h5 ~/mri_work/ismrmrd_out

Notes:
  - Output will be named: <input_stem>__ismrmrd__YYYYmmdd_HHMMSS.h5
  - Log will be:         <same>.log
EOF
}

if [[ $# -lt 1 || $# -gt 2 ]]; then
  usage
  exit 2
fi

IN="$1"
OUTDIR="${2:-.}"

if [[ ! -f "$IN" ]]; then
  echo "ERROR: Input not found: $IN" >&2
  exit 1
fi

mkdir -p "$OUTDIR"

# Locate ge2ismrmrd
GE2ISMRMRD="${GE2ISMRMRD:-ge2ismrmrd}"
if ! command -v "$GE2ISMRMRD" >/dev/null 2>&1; then
  # Fall back to $GE_TOOLS_HOME if set
  if [[ -n "${GE_TOOLS_HOME:-}" && -x "$GE_TOOLS_HOME/bin/ge2ismrmrd" ]]; then
    GE2ISMRMRD="$GE_TOOLS_HOME/bin/ge2ismrmrd"
  else
    echo "ERROR: ge2ismrmrd not found in PATH, and GE_TOOLS_HOME/bin/ge2ismrmrd not executable." >&2
    echo "Fix: export PATH=\$HOME/local/ge-tools/bin:\$PATH (or set GE_TOOLS_HOME)" >&2
    exit 1
  fi
fi

# Set runtime libs if using the common local install layout
if [[ -n "${GE_TOOLS_HOME:-}" || -n "${ISMRMRD_HOME:-}" ]]; then
  export LD_LIBRARY_PATH="${GE_TOOLS_HOME:-$HOME/local/ge-tools}/lib:${ISMRMRD_HOME:-$HOME/local/ismrmrd}/lib64:${LD_LIBRARY_PATH:-}"
fi

STAMP="$(date +%Y%m%d_%H%M%S)"
STEM="$(basename "$IN")"
STEM="${STEM%.h5}"

OUT="$OUTDIR/${STEM}__ismrmrd__${STAMP}.h5"
LOG="$OUTDIR/${STEM}__ismrmrd__${STAMP}.log"

if [[ -e "$OUT" ]]; then
  echo "ERROR: Output already exists (refusing to overwrite): $OUT" >&2
  exit 1
fi

echo "Input : $IN"
echo "Output: $OUT"
echo "Log   : $LOG"
echo "Cmd   : $GE2ISMRMRD \"$IN\" \"$OUT\""

# Run and capture stdout/stderr to log (also echo to terminal)
( set -x; "$GE2ISMRMRD" "$IN" "$OUT" ) 2>&1 | tee "$LOG"

echo "Done."
