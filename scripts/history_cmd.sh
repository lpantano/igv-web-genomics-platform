#!/usr/bin/env bash
# Command history for track generation
# Use this file to document the exact commands you ran to generate tracks,
# so results are reproducible later.
#
# Add a comment above each command describing what it does.

# Example: Convert a DESeq2 CSV to a BED file (human)
# python scripts/create_igv_bed.py \
#   data/project1_example/exp1_rnaseq/condA_vs_condB.csv \
#   data/project1_example/exp1_rnaseq/condA_vs_condB.bed \
#   --species human

# Example: Convert a DESeq2 TXT to a BED file (mouse)
# python scripts/create_igv_bed.py \
#   data/project1_example/exp1_rnaseq/DESeq2_shrunkenLFCashr_norm_gene_symbol_all_nonzero_condA_vs_condB.txt \
#   data/project1_example/exp1_rnaseq/condA_vs_condB.bed \
#   --species mouse

# Example: Run the full automation pipeline for a project from S3
# python scripts/automate_igv_tracks.py project1_example \
#   --s3-bucket YOUR_BUCKET_NAME \
#   --s3-prefix data/project1_example
