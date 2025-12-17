#!/usr/bin/env python3
"""
Create BED file for IGV-Web visualization from DESeq2 results.

This script creates a simplified BED file suitable for IGV-Web that shows
differentially expressed genes with color coding based on significance and fold change.
It supports both human and mouse DESeq2 outputs, auto-detects CSV/TSV delimiters,
and can optionally map mouse genes to human orthologs to place them on human coordinates.

Usage:
    python create_igv_bed.py input.csv output.bed \\
        [--pval-threshold 0.05] [--fc-threshold 1.5] [--species auto] \\
        [--ortholog-map mouse_to_human.tsv] [--human-annotation hg38_genes.tsv]
"""

import argparse
import sys
from pathlib import Path
from typing import Dict, Optional, Tuple

import pandas as pd

GENE_ID_CANDIDATES = [
    'ensembl_gene_id', 'gene_id', 'ensembl_id', 'ensemblid',
    'geneid', 'gene', 'id'
]
GENE_SYMBOL_CANDIDATES = [
    'gene_symbol', 'symbol', 'hgnc_symbol', 'mgi_symbol',
    'gene_name', 'hgnc', 'mgi', 'name'
]
PVAL_COLUMNS = ['padj', 'pvalue', 'pval', 'p_value', 'p-value']
FC_COLUMNS = ['log2foldchange', 'logfc', 'log2fc', 'logfc_mean', 'log2ratiochange_3c2vsiso_samplemean', 'correlation r']
MOUSE_PREFIXES = ('ENSMUSG',)
HUMAN_PREFIXES = ('ENSG',)

def parse_arguments():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(description='Create BED file for IGV-Web from DESeq2 results')
    parser.add_argument('input_file', help='Input DESeq2 CSV/TSV file')
    parser.add_argument('output_file', help='Output BED file')
    parser.add_argument('--pval-threshold', type=float, default=0.05, 
                       help='P-value threshold for significance (default: 0.05)')
    parser.add_argument('--fc-threshold', type=float, default=1.5,
                       help='Fold change threshold for up/down regulation (default: 1.5)')
    parser.add_argument('--use-padj', action='store_true',
                       help='Use adjusted p-values instead of raw p-values')
    parser.add_argument('--species', choices=['auto', 'human', 'mouse'], default='auto',
                       help='Species for the DESeq2 results (default: auto-detect)')
    parser.add_argument('--ortholog-map',
                       help='Optional TSV/CSV map with columns like mouse_symbol → human_symbol')
    parser.add_argument('--human-annotation',
                       help='Optional TSV/CSV with human coordinates (chr,start,end,strand,gene_symbol)')
    return parser.parse_args()


def autodetect_column(df: pd.DataFrame, candidates):
    for col in candidates:
        if col in df.columns:
            return col
    return None


def safe_str(value: object) -> Optional[str]:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = str(value).strip()
    if not text or text.lower() == 'nan':
        return None
    return text


def detect_species(df: pd.DataFrame, gene_id_col: Optional[str],
                   gene_symbol_col: Optional[str], requested: str) -> str:
    if requested != 'auto':
        return requested

    if 'mgi_symbol' in df.columns or 'mgi' in df.columns:
        return 'mouse'

    sample_values = []
    for col in [gene_id_col, gene_symbol_col]:
        if col and col in df.columns:
            sample_values.extend(df[col].dropna().astype(str).head(50).tolist())

    for value in sample_values:
        val = value.upper()
        if any(val.startswith(prefix) for prefix in MOUSE_PREFIXES):
            return 'mouse'
        if any(val.startswith(prefix) for prefix in HUMAN_PREFIXES):
            return 'human'

    return 'human'


def load_table(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, sep=None, engine='python')
    df.columns = df.columns.str.lower()
    return df


class OrthologMapper:
    """Translate mouse genes to human genes using a precomputed mapping table."""

    MOUSE_SYMBOL_COLS = ['mouse_symbol', 'mouse_symbol', 'mousegene', 'mouse_gene', 'mgi_symbol', 'mgi']
    MOUSE_ENSEMBL_COLS = ['mouse_ensembl', 'mouse_ensemblid', 'mouse_ensembl_gene', 'ensembl_mouse', 'mouse_ensembl_gene_id']
    HUMAN_SYMBOL_COLS = ['human_symbol', 'human_symbol', 'humangene', 'human_gene', 'hgnc_symbol', 'gene_symbol', 'symbol']
    HUMAN_ENSEMBL_COLS = ['human_ensembl', 'human_ensemblid', 'ensembl_gene_id', 'human_ensembl_gene_id', 'ensembl_human']

    def __init__(self, mapping_path: str):
        self.path = Path(mapping_path)
        if not self.path.exists():
            raise FileNotFoundError(f"Ortholog map not found: {self.path}")

        df = load_table(self.path)
        self.mouse_symbol_col = autodetect_column(df, self.MOUSE_SYMBOL_COLS)
        self.mouse_ensembl_col = autodetect_column(df, self.MOUSE_ENSEMBL_COLS)
        self.human_symbol_col = autodetect_column(df, self.HUMAN_SYMBOL_COLS)
        self.human_ensembl_col = autodetect_column(df, self.HUMAN_ENSEMBL_COLS)

        if not self.human_symbol_col:
            raise ValueError("Ortholog map requires a human symbol column (e.g., human_symbol).")

        self.mouse_symbol_map: Dict[str, Tuple[Optional[str], Optional[str]]] = {}
        self.mouse_ensembl_map: Dict[str, Tuple[Optional[str], Optional[str]]] = {}
        self.human_symbol_to_ensembl: Dict[str, str] = {}

        for _, row in df.iterrows():
            mouse_symbol = safe_str(row.get(self.mouse_symbol_col)) if self.mouse_symbol_col else None
            mouse_ensembl = safe_str(row.get(self.mouse_ensembl_col)) if self.mouse_ensembl_col else None
            human_symbol = safe_str(row.get(self.human_symbol_col))
            human_ensembl = safe_str(row.get(self.human_ensembl_col)) if self.human_ensembl_col else None

            if human_symbol:
                normalized_human = self._normalize_symbol(human_symbol)
                if human_ensembl:
                    self.human_symbol_to_ensembl[normalized_human] = human_ensembl

            if mouse_symbol and human_symbol:
                self.mouse_symbol_map[self._normalize_symbol(mouse_symbol)] = (human_symbol, human_ensembl)

            if mouse_ensembl and human_symbol:
                key = mouse_ensembl.split('.')[0]
                self.mouse_ensembl_map[key] = (human_symbol, human_ensembl)

        if not self.mouse_symbol_map and not self.mouse_ensembl_map:
            raise ValueError("Ortholog map did not yield any mouse→human mappings.")

        print(f"Loaded ortholog map: {len(self.mouse_symbol_map)} symbol entries, "
              f"{len(self.mouse_ensembl_map)} Ensembl entries")

    @staticmethod
    def _normalize_symbol(symbol: str) -> str:
        return symbol.strip().upper()

    def map_to_human(self, mouse_symbol: Optional[str], mouse_ensembl: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
        if mouse_symbol:
            human = self.mouse_symbol_map.get(self._normalize_symbol(mouse_symbol))
            if human and human[0]:
                human_symbol, human_ensembl = human
                normalized = self._normalize_symbol(human_symbol)
                return human_symbol, human_ensembl or self.human_symbol_to_ensembl.get(normalized)

        if mouse_ensembl:
            key = mouse_ensembl.split('.')[0]
            human = self.mouse_ensembl_map.get(key)
            if human:
                human_symbol, human_ensembl = human
                normalized = self._normalize_symbol(human_symbol)
                return human_symbol, human_ensembl or self.human_symbol_to_ensembl.get(normalized)

        return None, None


class AnnotationLookup:
    """Lookup gene coordinates from a human annotation table."""

    SYMBOL_COLS = ['gene_symbol', 'symbol', 'hgnc_symbol', 'gene_name', 'name', 'external_gene_name']
    ENSEMBL_COLS = ['ensembl_gene_id', 'gene_id', 'ensembl_id', 'human_ensembl']
    CHR_COLS = ['chr', 'chrom', 'chromosome', 'seqname', 'chromosome_name']
    START_COLS = ['start', 'txStart', 'chromStart', 'start_position']
    END_COLS = ['end', 'txEnd', 'chromEnd', 'end_position']
    STRAND_COLS = ['strand']

    def __init__(self, annotation_path: str):
        self.path = Path(annotation_path)
        if not self.path.exists():
            raise FileNotFoundError(f"Annotation file not found: {self.path}")

        df = load_table(self.path)
        self.symbol_col = autodetect_column(df, self.SYMBOL_COLS)
        self.ensembl_col = autodetect_column(df, self.ENSEMBL_COLS)
        self.chr_col = autodetect_column(df, self.CHR_COLS)
        self.start_col = autodetect_column(df, self.START_COLS)
        self.end_col = autodetect_column(df, self.END_COLS)
        self.strand_col = autodetect_column(df, self.STRAND_COLS)

        required = [self.chr_col, self.start_col, self.end_col]
        if any(col is None for col in required):
            raise ValueError("Annotation file must include chromosome, start, and end columns.")

        self.symbol_map: Dict[str, Tuple[str, int, int, str]] = {}
        self.ensembl_map: Dict[str, Tuple[str, int, int, str]] = {}

        for _, row in df.iterrows():
            chr_name = safe_str(row[self.chr_col])
            start = row[self.start_col]
            end = row[self.end_col]
            strand_raw = safe_str(row[self.strand_col]) if self.strand_col else '+'

            if chr_name is None or pd.isna(start) or pd.isna(end):
                continue

            # Normalize chromosome name (add 'chr' prefix if missing, handle X, Y, MT)
            if chr_name and not chr_name.startswith('chr'):
                if chr_name.upper() in ['X', 'Y', 'MT', 'M']:
                    chr_name = f"chr{chr_name.upper()}"
                else:
                    try:
                        # Try to parse as number
                        int(chr_name)
                        chr_name = f"chr{chr_name}"
                    except ValueError:
                        pass  # Keep as-is if not a number

            # Normalize strand: -1/1 to -/+, or keep +/- as-is
            if strand_raw:
                if strand_raw in ['-1', '-1.0', -1]:
                    strand = '-'
                elif strand_raw in ['1', '1.0', 1]:
                    strand = '+'
                elif strand_raw in ['+', '-']:
                    strand = strand_raw
                else:
                    strand = '+'  # Default
            else:
                strand = '+'

            record = (chr_name, int(start), int(end), strand)

            if self.symbol_col:
                symbol = safe_str(row[self.symbol_col])
                if symbol:
                    self.symbol_map[self._normalize_symbol(symbol)] = record

            if self.ensembl_col:
                ensembl = safe_str(row[self.ensembl_col])
                if ensembl:
                    self.ensembl_map[ensembl.split('.')[0]] = record

        print(f"Loaded annotation table with {len(self.symbol_map)} symbols and "
              f"{len(self.ensembl_map)} Ensembl IDs")

    @staticmethod
    def _normalize_symbol(symbol: str) -> str:
        return symbol.strip().upper()

    def lookup(self, gene_symbol: Optional[str], gene_id: Optional[str]) -> Optional[Tuple[str, int, int, str]]:
        if gene_symbol:
            record = self.symbol_map.get(self._normalize_symbol(gene_symbol))
            if record:
                return record
        if gene_id:
            record = self.ensembl_map.get(gene_id.split('.')[0])
            if record:
                return record
        return None


def create_gene_bed_entry(display_name: str, chr_name: str, start: int, end: int, strand: str,
                          pvalue: float, log2fc: float, pval_threshold: float = 0.05,
                          fc_threshold: float = 1.5, human_gene: Optional[str] = None) -> str:
    """Create a BED9 entry for IGV-Web with color coding."""

    if pvalue < pval_threshold:
        if abs(log2fc) >= fc_threshold:
            if log2fc > 0:
                color = "255,0,0"  # Red for up-regulated
                score = 1000
            else:
                color = "0,0,255"  # Blue for down-regulated
                score = 1000
        else:
            color = "255,165,0"  # Orange for significant but low FC
            score = 500
    else:
        color = "128,128,128"  # Gray for not significant
        score = 100
    
    # BED9 format for IGV-Web: chr start end name score strand thickStart thickEnd itemRgb
    # IGV-Web supports BED9 with RGB colors better than BED12
    columns = [
        chr_name,                # 1. chrom
        str(int(start)),         # 2. chromStart
        str(int(end)),           # 3. chromEnd
        display_name,            # 4. name
        str(score),              # 5. score
        strand or '+',           # 6. strand
        str(int(start)),         # 7. thickStart
        str(int(end)),           # 8. thickEnd
        color,                   # 9. itemRgb (RGB color)
    ]

    return "\t".join(columns)


def generate_synthetic_coordinates(key: str) -> Tuple[str, int, int, str]:
    hashed = hash(key)
    chr_num = (hashed % 22) + 1
    chr_name = f"chr{chr_num}"
    start = (hashed % 100000000) + 1_000_000
    end = start + 1000
    strand = "+" if hashed % 2 == 0 else "-"
    return chr_name, start, end, strand


def get_gene_coordinates(gene_symbol: Optional[str], gene_id: Optional[str],
                         lookup: Optional[AnnotationLookup]) -> Tuple[str, int, int, str]:
    if lookup:
        record = lookup.lookup(gene_symbol, gene_id)
        if record:
            return record
    key = gene_symbol or gene_id or "unknown"
    return generate_synthetic_coordinates(key)


def process_deseq_results(df: pd.DataFrame, args,
                          ortholog_mapper: Optional[OrthologMapper],
                          annotation_lookup: Optional[AnnotationLookup]):
    """Process DESeq2 results and create BED entries."""
    bed_entries = []
    
    gene_id_col = autodetect_column(df, GENE_ID_CANDIDATES)
    gene_symbol_col = autodetect_column(df, GENE_SYMBOL_CANDIDATES)

    pval_col = None
    for col in PVAL_COLUMNS:
        if col in df.columns:
            pval_col = col
            if args.use_padj and col != 'padj':
                continue
            break
    if not pval_col:
        print("Warning: No p-value column found. All genes will be color-coded based on fold change only.")

    fc_col = autodetect_column(df, FC_COLUMNS)

    species = detect_species(df, gene_id_col, gene_symbol_col, args.species)
    print(f"Detected species: {species}")
    if species == 'mouse':
        if not ortholog_mapper:
            print("Error: Mouse dataset detected but no ortholog map available.")
            print("Mouse genes cannot be mapped to human coordinates without an ortholog mapping file.")
            print("Please provide --ortholog-map or ensure the default ortholog file exists in the annotation/ directory.")
            sys.exit(1)
        if not annotation_lookup:
            print("Warning: No human annotation file found. Genes will use synthetic coordinates.")
            print("For real human coordinates, provide --human-annotation or add gene_position.csv to annotation/ directory.")

    print(f"Using gene ID column: {gene_id_col}")
    print(f"Using gene symbol column: {gene_symbol_col}")
    print(f"Using p-value column: {pval_col}")
    print(f"Using fold-change column: {fc_col}")
    
    for idx, row in df.iterrows():
        try:
            gene_id = safe_str(row[gene_id_col]) if gene_id_col else None
            gene_symbol = safe_str(row[gene_symbol_col]) if gene_symbol_col else None
            display_name = gene_symbol or gene_id or f"gene_{idx}"

            # Handle p-value (may not exist for phosphoarray data)
            if pval_col:
                pvalue = float(row[pval_col]) if not pd.isna(row[pval_col]) else 1.0
            else:
                pvalue = 0.0  # Treat as significant when no p-value available

            log2fc = float(row[fc_col]) if fc_col and not pd.isna(row[fc_col]) else 0.0
            
            human_symbol = gene_symbol if species == 'human' else None
            human_ensembl = gene_id if species == 'human' else None

            if species == 'mouse':
                mouse_symbol = gene_symbol
                mouse_ensembl = gene_id if gene_id and gene_id.upper().startswith(MOUSE_PREFIXES) else None
                if ortholog_mapper:
                    mapped_symbol, mapped_ensembl = ortholog_mapper.map_to_human(mouse_symbol, mouse_ensembl)
                    human_symbol = mapped_symbol
                    human_ensembl = mapped_ensembl
                
                # Skip genes that cannot be mapped to human
                if not human_symbol:
                    continue
                    
                display_label = f"{human_symbol}"
            else:
                display_label = display_name

            chr_name, start, end, strand = get_gene_coordinates(
                human_symbol or gene_symbol,
                human_ensembl or gene_id,
                annotation_lookup
            )

            bed_entry = create_gene_bed_entry(
                display_label,
                chr_name,
                start,
                end,
                strand,
                pvalue,
                log2fc,
                args.pval_threshold,
                args.fc_threshold,
                human_gene=human_symbol if species == 'mouse' and human_symbol else None
            )
            bed_entries.append(bed_entry)
            
        except Exception as exc:
            print(f"Error processing gene {idx}: {exc}")
            continue
    
    return bed_entries

def find_default_ortholog_file(script_dir: Path) -> Optional[Path]:
    """Look for default ortholog file in annotation/ directory relative to script location."""
    # Try multiple possible locations
    possible_paths = [
        script_dir.parent / "annotation" / "human_mouse_orthologs.csv",
        script_dir.parent / "annotation" / "human_mouse_orthologs.tsv",
        script_dir.parent / "data" / "human_mouse_orthologs.csv",
        script_dir.parent / "data" / "human_mouse_orthologs.tsv",
        Path("annotation") / "human_mouse_orthologs.csv",
        Path("annotation") / "human_mouse_orthologs.tsv",
        Path("data") / "human_mouse_orthologs.csv",
        Path("data") / "human_mouse_orthologs.tsv",
    ]
    for path in possible_paths:
        if path.exists():
            return path
    return None


def find_default_annotation_file(script_dir: Path) -> Optional[Path]:
    """Look for default gene coordinates file in annotation/ directory."""
    possible_paths = [
        script_dir.parent / "annotation" / "gene_position.csv",
        script_dir.parent / "annotation" / "gene_position.tsv",
        script_dir.parent / "annotation" / "gene_coordinates.csv",
        script_dir.parent / "annotation" / "gene_coordinates.tsv",
        script_dir.parent / "data" / "gene_position.csv",
        script_dir.parent / "data" / "gene_position.tsv",
        script_dir.parent / "data" / "gene_coordinates.csv",
        script_dir.parent / "data" / "gene_coordinates.tsv",
        Path("annotation") / "gene_position.csv",
        Path("annotation") / "gene_position.tsv",
        Path("data") / "gene_position.csv",
        Path("data") / "gene_position.tsv",
    ]
    for path in possible_paths:
        if path.exists():
            return path
    return None


def main():
    args = parse_arguments()
    
    print(f"Processing {args.input_file}")
    print(f"P-value threshold: {args.pval_threshold}")
    print(f"Fold change threshold: {args.fc_threshold}")
    
    # Load data (auto-detect delimiter)
    try:
        # Use Python engine with sep=None to sniff delimiter (handles CSV/TSV)
        df = pd.read_csv(args.input_file, sep=None, engine="python")
        # Convert column headers to lowercase
        df.columns = df.columns.str.lower()
        print(f"Loaded {len(df)} genes")
    except Exception as e:
        print(f"Error loading file: {e}")
        sys.exit(1)
    
    # Auto-detect species before loading ortholog map
    script_dir = Path(__file__).parent
    gene_id_col = autodetect_column(df, GENE_ID_CANDIDATES)
    gene_symbol_col = autodetect_column(df, GENE_SYMBOL_CANDIDATES)
    species = detect_species(df, gene_id_col, gene_symbol_col, args.species)
    
    ortholog_mapper = None
    ortholog_path = args.ortholog_map
    if not ortholog_path and species == 'mouse':
        # Try to find default ortholog file
        default_path = find_default_ortholog_file(script_dir)
        if default_path:
            ortholog_path = str(default_path)
            print(f"Auto-detected ortholog file: {ortholog_path}")
    
    if ortholog_path:
        try:
            ortholog_mapper = OrthologMapper(ortholog_path)
        except Exception as exc:
            print(f"Error loading ortholog map: {exc}")
            sys.exit(1)

    annotation_lookup = None
    annotation_path = args.human_annotation
    if not annotation_path and (species == 'mouse' or (species == 'human' and not args.human_annotation)):
        # Try to find default annotation file (useful for both mouse→human and human datasets)
        default_path = find_default_annotation_file(script_dir)
        if default_path:
            annotation_path = str(default_path)
            print(f"Auto-detected annotation file: {annotation_path}")
    
    if annotation_path:
        try:
            annotation_lookup = AnnotationLookup(annotation_path)
        except Exception as exc:
            print(f"Error loading annotation file: {exc}")
            sys.exit(1)
    
    # Process data
    bed_entries = process_deseq_results(df, args, ortholog_mapper, annotation_lookup)
    
    # Write BED file with track line to enable itemRgb colors
    with open(args.output_file, 'w') as f:
        # Add track line to tell IGV to use itemRgb colors
        f.write('track name="DE Genes" itemRgb="On"\n')
        f.write('# BED9 file for IGV-Web visualization\n')
        f.write('# Generated from DESeq2 results\n')
        f.write('# Color coding:\n')
        f.write('#   Red: Up-regulated (p < {} & |log2FC| >= {})\n'.format(args.pval_threshold, args.fc_threshold))
        f.write('#   Blue: Down-regulated (p < {} & |log2FC| >= {})\n'.format(args.pval_threshold, args.fc_threshold))
        f.write('#   Orange: Significant but low FC (p < {} & |log2FC| < {})\n'.format(args.pval_threshold, args.fc_threshold))
        f.write('#   Gray: Not significant (p >= {})\n'.format(args.pval_threshold))
        f.write('# Format: BED9 (chr start end name score strand thickStart thickEnd itemRgb)\n')
        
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
