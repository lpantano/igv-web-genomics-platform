#!/usr/bin/env python3
"""
Create BED file for IGV-Web visualization from DESeq2 results.

This script creates a simplified BED file suitable for IGV-Web that shows
differentially expressed genes with color coding based on significance and fold change.

Usage:
    python create_igv_bed.py input.csv output.bed [--pval-threshold 0.05] [--fc-threshold 1.5]
"""

import pandas as pd
import sys
import argparse

def parse_arguments():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(description='Create BED file for IGV-Web from DESeq2 results')
    parser.add_argument('input_file', help='Input DESeq2 CSV file')
    parser.add_argument('output_file', help='Output BED file')
    parser.add_argument('--pval-threshold', type=float, default=0.05, 
                       help='P-value threshold for significance (default: 0.05)')
    parser.add_argument('--fc-threshold', type=float, default=1.5,
                       help='Fold change threshold for up/down regulation (default: 1.5)')
    parser.add_argument('--use-padj', action='store_true',
                       help='Use adjusted p-values instead of raw p-values')
    return parser.parse_args()

def create_gene_bed_entry(gene_id, chr_name, start, end, strand, pvalue, log2fc, 
                         pval_threshold=0.05, fc_threshold=1.5):
    """Create a BED entry for a gene with color coding."""
    
    # Determine color based on significance and fold change
    if pvalue < pval_threshold:
        if abs(log2fc) >= fc_threshold:
            if log2fc > 0:
                # Up-regulated: Red
                color = "255,0,0"
                score = min(int(-10 * pvalue), 1000)
            else:
                # Down-regulated: Blue
                color = "0,0,255"
                score = min(int(-10 * pvalue), 1000)
        else:
            # Significant but low fold change: Orange
            color = "255,165,0"
            score = min(int(-5 * pvalue), 500)
    else:
        # Not significant: Gray
        color = "128,128,128"
        score = 100
    
    # BED format: chr start end name score strand thickStart thickEnd itemRgb
    bed_entry = f"{chr_name}\t{start}\t{end}\t{gene_id}\t{score}\t{strand}\t{start}\t{end}\t{color}"
    return bed_entry

def get_gene_coordinates_from_ensembl(gene_id):
    """
    Get gene coordinates for ENSEMBL gene IDs.
    This is a simplified mapping - in practice, you'd use a proper annotation database.
    """
    # Extract chromosome from gene ID (simplified approach)
    # In reality, you'd use biomaRt or similar to get real coordinates
    chr_num = (hash(gene_id) % 22) + 1
    chr_name = f"chr{chr_num}"
    
    # Generate synthetic coordinates (in practice, use real gene coordinates)
    start = (hash(gene_id) % 100000000) + 1000000
    end = start + 1000  # 1kb gene length
    strand = "+" if hash(gene_id) % 2 == 0 else "-"
    
    return chr_name, start, end, strand

def process_deseq_results(df, args):
    """Process DESeq2 results and create BED entries."""
    bed_entries = []
    
    # Auto-detect column names
    gene_col = None
    pval_col = None
    fc_col = None
    
    # Find gene identifier/symbol column
    # Prefer symbols when present, otherwise use IDs
    for col in ['gene', 'gene_symbol', 'symbol', 'hgnc_symbol', 'mgi_symbol', 'gene_name', 'gene_id', 'ENSEMBL_ID', 'ensembl_gene_id']:
        if col in df.columns:
            gene_col = col
            break
    
    # Find p-value column
    if args.use_padj:
        pval_col = 'padj' if 'padj' in df.columns else 'pvalue'
    else:
        pval_col = 'pvalue' if 'pvalue' in df.columns else 'padj'
    
    # Find fold change column
    for col in ['log2FoldChange', 'logFC', 'log2FC']:
        if col in df.columns:
            fc_col = col
            break
    
    print(f"Using gene column: {gene_col}")
    print(f"Using p-value column: {pval_col}")
    print(f"Using fold change column: {fc_col}")
    
    # Process each gene
    for idx, row in df.iterrows():
        try:
            gene_id = str(row[gene_col])
            pvalue = float(row[pval_col]) if not pd.isna(row[pval_col]) else 1.0
            log2fc = float(row[fc_col]) if fc_col and not pd.isna(row[fc_col]) else 0.0
            
            # Get gene coordinates
            chr_name, start, end, strand = get_gene_coordinates_from_ensembl(gene_id)
            
            # Create BED entry
            bed_entry = create_gene_bed_entry(
                gene_id, chr_name, start, end, strand, 
                pvalue, log2fc, args.pval_threshold, args.fc_threshold
            )
            bed_entries.append(bed_entry)
            
        except Exception as e:
            print(f"Error processing gene {idx}: {e}")
            continue
    
    return bed_entries

def main():
    args = parse_arguments()
    
    print(f"Processing {args.input_file}")
    print(f"P-value threshold: {args.pval_threshold}")
    print(f"Fold change threshold: {args.fc_threshold}")
    
    # Load data (auto-detect delimiter)
    try:
        # Use Python engine with sep=None to sniff delimiter (handles CSV/TSV)
        df = pd.read_csv(args.input_file, sep=None, engine="python")
        print(f"Loaded {len(df)} genes")
    except Exception as e:
        print(f"Error loading file: {e}")
        sys.exit(1)
    
    # Process data
    bed_entries = process_deseq_results(df, args)
    
    # Write BED file
    with open(args.output_file, 'w') as f:
        f.write('# BED file for IGV-Web visualization\n')
        f.write('# Generated from DESeq2 results\n')
        f.write('# Color coding:\n')
        f.write('#   Red: Up-regulated (p < {} & |log2FC| >= {})\n'.format(args.pval_threshold, args.fc_threshold))
        f.write('#   Blue: Down-regulated (p < {} & |log2FC| >= {})\n'.format(args.pval_threshold, args.fc_threshold))
        f.write('#   Orange: Significant but low FC (p < {} & |log2FC| < {})\n'.format(args.pval_threshold, args.fc_threshold))
        f.write('#   Gray: Not significant (p >= {})\n'.format(args.pval_threshold))
        f.write('# Format: chr start end name score strand thickStart thickEnd itemRgb\n')
        
        for entry in bed_entries:
            f.write(entry + '\n')
    
    print(f"Created BED file: {args.output_file}")
    print(f"Total entries: {len(bed_entries)}")
    
    # Count by category
    red_count = sum(1 for entry in bed_entries if "255,0,0" in entry)
    blue_count = sum(1 for entry in bed_entries if "0,0,255" in entry)
    orange_count = sum(1 for entry in bed_entries if "255,165,0" in entry)
    gray_count = sum(1 for entry in bed_entries if "128,128,128" in entry)
    
    print(f"Up-regulated (red): {red_count}")
    print(f"Down-regulated (blue): {blue_count}")
    print(f"Significant low FC (orange): {orange_count}")
    print(f"Not significant (gray): {gray_count}")

if __name__ == "__main__":
    main()
