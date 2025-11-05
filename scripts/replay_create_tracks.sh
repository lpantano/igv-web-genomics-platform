#!/usr/bin/env bash

# Recreate IGV tracks (BED + JSON) from project data
# This script documents and replays the exact commands used to generate
# the RNA-seq BEDs and register their JSON collections in trackRegistry.json.

set -euo pipefail

# ----------------------------------------------------------------------------
# Configuration
# ----------------------------------------------------------------------------
# Root of the IGV web app repository
IGV_ROOT="/Users/ruitong/Library/CloudStorage/GoogleDrive-ruitong@broadinstitute.org/My Drive/bioinfoCore/app-igv-skinpo1"

# Project identifiers and genome
PROJECT_NAME="hbc04967_epigenetics"      # Used for the project-level JSON name
GENOME="hg38"                           # Genome assembly key in trackRegistry.json

# Data directory containing the RNA-seq DESeq2 .txt files
DATA_DIR="$IGV_ROOT/data/project2_epigenetics/hbc04967_rnaseq"

# Python executable (defaults to system python)
PYTHON_BIN="python"

# ----------------------------------------------------------------------------
# Step 1: Convert DESeq2 TXT results to BED and assemble JSONs
# ----------------------------------------------------------------------------
# This will:
#  - Detect DESeq2 files named like: DESeq2_shrunkenLFCashr_norm_gene_symbol_all_nonzero_<contrast>.txt
#  - Convert each to BED named: <PROJECT_NAME>_<contrast>.bed
#  - Create/Update:
#      resources/tracks/${PROJECT_NAME}.json                 (project collection)
#      resources/tracks/${PROJECT_NAME}_rnaseq.json          (RNA-seq only)
#  - Update resources/tracks/trackRegistry.json to include them under $GENOME

"$PYTHON_BIN" "$IGV_ROOT/scripts/automate_igv_tracks.py" \
  "$PROJECT_NAME" \
  "$DATA_DIR" \
  --genome "$GENOME" \
  --igv-root "$IGV_ROOT"

# ----------------------------------------------------------------------------
# Step 2: (Optional) Manually convert a single DESeq2 file to BED
# ----------------------------------------------------------------------------
# Example of directly invoking the converter with autodetected TSV delimiter.
# Uncomment and adjust paths to run manually for one file.
#
# SINGLE_TXT="$DATA_DIR/DESeq2_shrunkenLFCashr_norm_gene_symbol_all_nonzero_Dox_vs_TGFB1.txt"
# OUT_BED="$DATA_DIR/${PROJECT_NAME}_Dox_vs_TGFB1.bed"
# "$PYTHON_BIN" "$IGV_ROOT/scripts/create_igv_bed.py" "$SINGLE_TXT" "$OUT_BED" --use-padj

# ----------------------------------------------------------------------------
# Step 3: Print pointers to generated artifacts
# ----------------------------------------------------------------------------
echo "\nGenerated/updated files:"
echo "  - $IGV_ROOT/resources/tracks/${PROJECT_NAME}.json"
echo "  - $IGV_ROOT/resources/tracks/${PROJECT_NAME}_rnaseq.json"
echo "  - $IGV_ROOT/resources/tracks/trackRegistry.json (updated under $GENOME)"

echo "\nBED outputs are under: $DATA_DIR"

echo "\nDone."


