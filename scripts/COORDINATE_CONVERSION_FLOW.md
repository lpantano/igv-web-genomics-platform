# Gene Coordinate Conversion Flow

## Current Implementation

### Input Data (Mouse DESeq2 Results)
- **Columns detected:**
  - `ensembl_gene_id`: Mouse Ensembl IDs (e.g., `ENSMUSG00000028364`)
  - `mgi_symbol`: Mouse gene symbols (e.g., `Tnc`, `Fetub`, `Krt13`)
  - `log2FoldChange`, `padj`, `pvalue`: Differential expression statistics

### Current Coordinate Lookup Flow

```
1. Species Detection
   ├─ Auto-detect: Checks for `mgi_symbol` column or `ENSMUSG` prefix
   ├─ Manual: `--species mouse` or `--species human`
   └─ Result: Sets species = 'mouse' or 'human'

2. Mouse Gene → Human Ortholog Mapping (if mouse detected)
   ├─ Requires: `--ortholog-map <file.tsv>`
   ├─ Maps: mouse_symbol/ensembl → human_symbol/ensembl
   └─ If missing: Warning shown, no conversion performed

3. Coordinate Lookup
   ├─ If human annotation provided: `--human-annotation <file.tsv>`
   │  └─ Looks up coordinates by human_symbol or human_ensembl
   ├─ If missing: Falls back to synthetic coordinates
   └─ Synthetic: Uses hash of gene name to generate fake chr/start/end

4. BED Output
   ├─ Display name: Mouse gene name (e.g., "Tnc")
   ├─ Coordinates: Human coordinates (if mapped) or synthetic
   └─ Optional: Adds `humanGene=<human_symbol>` attribute if mapped
```


```r
library(GeneOrthology)
build_orthology_table(taxIDs = taxIDs,
                      primaryTaxID = 9606,
                      outputFilePrefix = "human_mouse_orthologs")

```


```r
library(biomaRt)
library(dplyr)
mart <- useEnsembl("genes", dataset = "hsapiens_gene_ensembl", GRCh = 38)

genes <- getBM(
    attributes = c("ensembl_gene_id", "external_gene_name",
                   "chromosome_name", "start_position",
                   "end_position", "strand", "gene_biotype"),
    mart = mart
)
genes %>% 
    filter(chromosome_name %in% c(as.character(1:22),"X","Y")) %>% 
    filter(external_gene_name!="") %>% 
    write.csv("data/gene_position.csv")
```


### Current Issues

1. **No default ortholog mapping**: Requires user to provide `--ortholog-map`
2. **No default annotation**: Requires user to provide `--human-annotation`
3. **Synthetic coordinates are not real**: Generated from hash, not actual gene locations
4. **No online API fallback**: Can't fetch orthologs/coordinates automatically

### Example: Current Behavior Without Mapping Files

```bash
# Without ortholog/annotation files
python create_igv_bed.py input.txt output.bed --species mouse

# Result:
# - Detects mouse ✓
# - No ortholog mapping ✗ (uses mouse symbols directly)
# - No coordinate lookup ✗ (uses synthetic coordinates)
# - BED entries have fake coordinates like: chr3:58420036-58421036
```

### Example: With Mapping Files

```bash
# With ortholog and annotation files
python create_igv_bed.py input.txt output.bed \
  --species mouse \
  --ortholog-map mouse_to_human_orthologs.tsv \
  --human-annotation hg38_gene_coordinates.tsv

# Result:
# - Detects mouse ✓
# - Maps Tnc → TNC (human ortholog) ✓
# - Looks up TNC coordinates: chr9:115019667-115055281 ✓
# - BED entry: chr9 115019667 115055281 Tnc (TNC) ... humanGene=TNC
```

## Required Mapping File Formats

### Ortholog Map (`--ortholog-map`)
Expected columns (auto-detected):
- Mouse: `mouse_symbol`, `mgi_symbol`, `mouse_ensembl`, `ensembl_mouse`
- Human: `human_symbol`, `hgnc_symbol`, `human_ensembl`, `ensembl_human`

Example:
```tsv
mouse_symbol	human_symbol	mouse_ensembl	human_ensembl
Tnc	TNC	ENSMUSG00000028364	ENSG00000041982
Fetub	FETUB	ENSMUSG00000022871	ENSG00000119681
```

### Human Annotation (`--human-annotation`)
Expected columns (auto-detected):
- Gene identifier: `gene_symbol`, `symbol`, `hgnc_symbol`, `ensembl_gene_id`
- Coordinates: `chr`, `chrom`, `start`, `end`, `strand`

Example:
```tsv
gene_symbol	chr	start	end	strand	ensembl_gene_id
TNC	chr9	115019667	115055281	+	ENSG00000041982
FETUB	chr3	186570000	186580000	+	ENSG00000119681
```

## Recommendations

### Option 1: Use biomaRt/Ensembl API (Recommended)
- Automatically fetch orthologs from Ensembl REST API
- Automatically fetch coordinates from Ensembl
- No need for pre-computed mapping files
- Requires internet connection

### Option 2: Provide default mapping files
- Include mouse→human ortholog mapping in repository
- Include hg38 gene coordinates in repository
- Larger repository size but works offline

### Option 3: Hybrid approach
- Try online API first (biomaRt/Ensembl)
- Fall back to local mapping files if API fails
- Cache results for future runs

## Next Steps

1. **Implement biomaRt integration** for automatic ortholog mapping
2. **Add Ensembl coordinate lookup** via REST API or biomaRt
3. **Add caching** to avoid repeated API calls
4. **Update documentation** with examples

