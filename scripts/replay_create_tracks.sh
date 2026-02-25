#!/usr/bin/env bash

# Recreate IGV tracks (BED + JSON) from project data
# This script documents and replays the exact commands used to generate
# RNA-seq BEDs and register their JSON collections in trackRegistry.json.
#
# Copy and adapt this file for each project you want to process.

set -euo pipefail

# ----------------------------------------------------------------------------
# Configuration — set these variables for your project
# ----------------------------------------------------------------------------

# Root of the IGV web app repository (auto-detected from git)
IGV_ROOT="$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"

# Project identifier — used for the output JSON/CSV name
PROJECT_NAME="project1_example"

# Genome assembly key used in trackRegistry.json (hg38 or mm10)
GENOME="hg38"

# Directory containing the RNA-seq DESeq2 .txt or .csv files
DATA_DIR="$IGV_ROOT/data/$PROJECT_NAME/exp1_rnaseq"

# Python executable
PYTHON_BIN="python"

# ----------------------------------------------------------------------------
# Step 1: Convert DESeq2 TXT/CSV results to BED and assemble track JSONs
# ----------------------------------------------------------------------------
# automate_igv_tracks.py will:
#  - Detect DESeq2 files named like:
#      DESeq2_shrunkenLFCashr_norm_gene_symbol_all_nonzero_<contrast>.txt
#  - Convert each to BED named: <PROJECT_NAME>_<contrast>.bed
#  - Create/Update:
#      resources/tracks/${PROJECT_NAME}.json   (project track collection)
#      resources/tracks/${PROJECT_NAME}.csv    (track metadata table)
#  - Update resources/tracks/trackRegistry.json under $GENOME

"$PYTHON_BIN" "$IGV_ROOT/scripts/automate_igv_tracks.py" \
  "$PROJECT_NAME" \
  "$DATA_DIR" \
  --genome "$GENOME" \
  --igv-root "$IGV_ROOT"

# ----------------------------------------------------------------------------
# Step 2: (Optional) Manually convert a single DESeq2 file to BED
# ----------------------------------------------------------------------------
# Uncomment and adjust paths to run one file directly:
#
# SINGLE_TXT="$DATA_DIR/DESeq2_shrunkenLFCashr_norm_gene_symbol_all_nonzero_condA_vs_condB.txt"
# OUT_BED="$DATA_DIR/${PROJECT_NAME}_condA_vs_condB.bed"
# "$PYTHON_BIN" "$IGV_ROOT/scripts/create_igv_bed.py" "$SINGLE_TXT" "$OUT_BED"

# ----------------------------------------------------------------------------
# Step 3: Print pointers to generated artifacts
# ----------------------------------------------------------------------------
echo ""
echo "Generated/updated files:"
echo "  - $IGV_ROOT/resources/tracks/${PROJECT_NAME}.json"
echo "  - $IGV_ROOT/resources/tracks/${PROJECT_NAME}.csv"
echo "  - $IGV_ROOT/resources/tracks/trackRegistry.json (updated under $GENOME)"
echo ""
echo "BED outputs are under: $DATA_DIR"
echo ""
echo "Done."
