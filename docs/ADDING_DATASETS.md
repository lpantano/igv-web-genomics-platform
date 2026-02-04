# Adding Datasets to IGV-Web

This guide covers everything you need to add new genomic datasets (ATAC-seq, RNA-seq, ChIP-seq, etc.) to the IGV-Web application, from preparing your files to deploying them to AWS.

## Table of Contents

1. [Overview](#overview)
2. [Repository Structure](#repository-structure)
3. [Method 1: Automated Pipeline (Recommended)](#method-1-automated-pipeline-recommended)
4. [Method 2: Manual Dataset Addition](#method-2-manual-dataset-addition)
5. [Converting DESeq2 Results to BED Format](#converting-deseq2-results-to-bed-format)
6. [Deploying to AWS](#deploying-to-aws)
7. [GitHub Actions Automation](#github-actions-automation)
8. [Troubleshooting](#troubleshooting)

---

## Overview

There are two approaches to adding datasets:

- **Automated Pipeline**: Best for adding entire project folders with multiple files. The script automatically discovers files, converts formats, and generates all metadata.
- **Manual Addition**: Best for adding a handful of tracks to existing projects when you want precise control over metadata.

Choose the method that fits your workflow. Both produce the same result.

---

## Repository Structure

Data files and track configurations are organized as follows:

```
data/
├── project1_reprogramming/     # Reprogramming project data
├── project2_epigenetics/       # Epigenetics project data
│   ├── hbc04693_atacseq/       # ATAC-seq BigWig and BED files
│   └── hbc04693_rnaseq/        # RNA-seq BED and DESeq2 results
└── project3_abcb5/             # ABCB5 project data

resources/tracks/
├── trackRegistry.json          # Main registry (references all project JSONs)
├── project2_epigenetics.csv    # Track metadata for project 2
├── project2_epigenetics.json   # IGV-Web track configuration for project 2
├── project3_abcb5.csv          # Track metadata for project 3
└── project3_abcb5.json         # IGV-Web track configuration for project 3
```

**Key principles:**
- Place data files in `data/<project_name>/` organized by experiment or HBC ID
- Track metadata is stored in CSV files (one per project)
- JSON files reference the CSV and define how IGV displays the tracks
- The `trackRegistry.json` file lists all available project JSONs per genome

---

## Method 1: Automated Pipeline (Recommended)

### When to Use

- Adding a new project with multiple ATAC-seq or RNA-seq files
- Bulk importing datasets without manual metadata editing
- Converting DESeq2 CSV results to BED format automatically

### Prerequisites

- Pixi with dependencies installed (see [README.md](../README.md) for setup instructions)
- Data files placed in appropriate project directory under `data/`

### Quick Start

**Preferred Method: Auto-scan all projects**

Simply run the script without arguments to process all projects in the `data/` directory:

```bash
pixi run python scripts/automate_igv_tracks.py
```

This will:
- Automatically detect all project folders in `data/`
- Process each project recursively
- Skip CSV files that already have corresponding BED files
- Generate/update CSV and JSON files for each project

**Alternative: Process a single project**

For processing a specific project only:

```bash
pixi run python scripts/automate_igv_tracks.py <project_name> <data_directory> --genome <genome>
```

**Examples:**

```bash
# Process all projects in data/ directory (RECOMMENDED)
pixi run python scripts/automate_igv_tracks.py

# Process all projects with dry-run to preview changes
pixi run python scripts/automate_igv_tracks.py --dry-run

# Process a single project with default hg38 genome
pixi run python scripts/automate_igv_tracks.py project3_abcb5 data/project3_abcb5/

# Process a single project with specific genome
pixi run python scripts/automate_igv_tracks.py hbc04693_epigenetics data/project2_epigenetics/ --genome hg38

# Process a single mouse project
pixi run python scripts/automate_igv_tracks.py my_mouse_project data/my_mouse_project/ --genome mm10
```

### Options

Available command-line options:

```bash
# Auto-scan with specific genome (default: hg38)
pixi run python scripts/automate_igv_tracks.py --genome mm10

# Dry-run mode to preview changes without modifying files
pixi run python scripts/automate_igv_tracks.py --dry-run

# Specify custom IGV root directory
pixi run python scripts/automate_igv_tracks.py --igv-root /path/to/igv

# Process single project with all options
pixi run python scripts/automate_igv_tracks.py project_name data/project_name/ \
  --genome hg38 \
  --igv-root /Users/lop354/Science/skinpo1/app-igv-skinpo1 \
  --dry-run
```

### How the Pipeline Works

The automation script:

1. **Project Discovery** (auto-scan mode):
   - Scans `data/` directory for all immediate subdirectories
   - Each subdirectory is treated as a separate project
   - Processes each project independently

2. **File Discovery** (per project):
   - **ATAC-seq**: Recursively finds `.bed`, `.narrowPeak`, `.broadPeak`, `.bw`, `.bigwig` files
   - **RNA-seq**: Recursively finds existing `.bed` files and `.csv` files for conversion

3. **File Conversion**:
   - Automatically runs `create_igv_bed.py` on CSV files that don't have corresponding BED files
   - Converts to BED format with color coding for differential expression
   - Skips conversion if BED file already exists (avoids re-processing)
   - Saves conversion commands to `scripts/history_cmd.sh`

4. **JSON Generation**:
   - Creates or updates `resources/tracks/<project_name>.csv` with track metadata
   - Creates or updates `resources/tracks/<project_name>.json` with IGV configuration
   - Formats tracks with appropriate types (`annotation`, `wig`, `bed`)

5. **Registry Update**:
   - Adds the new project JSON to `trackRegistry.json`
   - Registers tracks under the specified genome (default: hg38)
   - Skips if project already registered

### Track Types Generated

- **ATAC-seq BED files**: Type `bed` for peak visualization
- **ATAC-seq BigWig files**: Type `wig` with automatic color assignment and height=100
- **RNA-seq BED files**: Type `annotation` with `displayMode: "EXPANDED"` and height=120

### Testing

After running the automation:

```bash
# Start local server
npx http-server -a localhost .

# Visit http://localhost:8080
# Load genome and verify tracks appear in project modal
```

---

## Method 2: Manual Dataset Addition

### When to Use

- Adding a handful of new tracks to an existing project
- You prefer manual control over track metadata
- Making small incremental updates

### Prerequisites

- Existing project CSV and JSON files in `resources/tracks/`
- AWS CLI configured (if deploying to production)
- Environment variables for AWS deployment:
  ```bash
  export BUCKET_NAME="hcbc-igv-web-skinpo1"
  export DISTRIBUTION_ID="E1234567890ABC"
  ```

### Project-to-File Map

| Project | Data Directory | Track CSV | Project JSON |
|---------|----------------|-----------|--------------|
| Project 1 – Reprogramming | `data/project1_reprogramming/` | `resources/tracks/project1_reprogramming.csv` | `resources/tracks/project1_reprogramming.json` |
| Project 2 – Epigenetics | `data/project2_epigenetics/` | `resources/tracks/project2_epigenetics.csv` | `resources/tracks/project2_epigenetics.json` |
| Project 3 – ABCB5 | `data/project3_abcb5/` | `resources/tracks/project3_abcb5.csv` | `resources/tracks/project3_abcb5.json` |

### Step-by-Step Process

#### Step 1: Stage the Raw Files

1. Copy BED (`.bed`, `.narrowPeak`, `.broadPeak`) and/or BigWig (`.bw`, `.bigwig`) files into the project folder under `data/`

2. For RNA-seq differential expression, convert CSV to BED first:
   ```bash
   pixi run python scripts/create_igv_bed.py \
     data/project2_epigenetics/hbc04693_rnaseq/full_DE_results.csv \
     data/project2_epigenetics/hbc04693_rnaseq/hbc04693_genes.bed \
     --species human --pval-threshold 0.05 --fc-threshold 1.5
   ```

3. Add the conversion command to `scripts/history_cmd.sh` for reproducibility

#### Step 2: Update the Project CSV

1. Open the relevant CSV file (e.g., `resources/tracks/project3_abcb5.csv`)

2. Add one row per new track with these columns:
   - `Subfolder` – descriptive folder name
   - `HBC_ID` – experiment identifier
   - `name` – human-readable track label
   - `type` – `bed`, `annotation`, or `wig`
   - `url` – relative path from repo root
   - `displayMode` – (optional) use `EXPANDED` for RNA-seq annotations
   - `height` – (optional) pixel height (e.g., 100 for wig, 120 for annotation)
   - `description` – (optional) tooltip text

**Example rows:**

```csv
# Annotation track (RNA-seq DE genes)
frank_frank_omics_human_abcb5skin_hbc04883,frank_frank_omics_human_abcb5skin_hbc04883,abcb5-pos-pos-corr,annotation,data/project3_abcb5/frank_frank_omics_human_abcb5skin_hbc04883/abcb5-pos-pos-corr.bed,EXPANDED,120,"DE genes (Red=Up, Blue=Down, Orange=Significant, Gray=Not significant)"

# BigWig signal track (ATAC-seq)
hbc04693_atacseq,hbc04693_atacseq,HBC04693_ATAC_signal,wig,data/project2_epigenetics/hbc04693_atacseq/signal.bigwig,,100,
```

3. Save the CSV without trailing blank lines

#### Step 3: Verify JSON and Registry

- Existing projects already have a JSON file pointing to the CSV. No edit needed unless renaming the CSV.
- For a brand-new project:
  1. Duplicate an existing JSON file
  2. Change `label`, `description`, and `data` fields
  3. Add the JSON path to `resources/tracks/trackRegistry.json` under the appropriate genome

#### Step 4: Test Locally

```bash
npx http-server -a localhost .
# Visit http://localhost:8080 and verify tracks load
```

---

## Converting DESeq2 Results to BED Format

### Basic Converter (Simple)

The `scripts/deseq2_to_bed.py` script provides basic conversion with simple color coding:

```bash
pixi run python scripts/deseq2_to_bed.py input.csv output.bed
```

**Color scheme:**
- **Orange**: Genes with p-value < 0.05 (significant)
- **Black**: Genes with p-value ≥ 0.05 (non-significant)

### Advanced Converter (Recommended)

The `scripts/create_igv_bed.py` script provides sophisticated color coding and customizable thresholds:

```bash
pixi run python scripts/create_igv_bed.py input.csv output.bed \
  --species human \
  --pval-threshold 0.05 \
  --fc-threshold 1.5 \
  --use-padj
```

**Advanced color coding:**
- **Red (255,0,0)**: Up-regulated genes (p < threshold & log2FC > FC_threshold)
- **Blue (0,0,255)**: Down-regulated genes (p < threshold & log2FC < -FC_threshold)
- **Orange (255,165,0)**: Significant but low fold change (p < threshold & |log2FC| < FC_threshold)
- **Gray (128,128,128)**: Not significant (p ≥ threshold)

### Options

- `--species`: `human` or `mouse` (determines gene annotation file)
- `--pval-threshold`: Significance threshold (default: 0.05)
- `--fc-threshold`: Log2 fold change threshold (default: 1.5)
- `--use-padj`: Use adjusted p-values instead of raw p-values

### Input Format

CSV file with DESeq2 results containing:
- `gene_id` or `gene_symbol` column
- `pvalue` or `padj` column
- `log2FoldChange` column (for advanced coloring)

### Requirements

Ensure pixi dependencies are installed (see [README.md](../README.md)).

### Example with Real Data

From the hbc04693 dataset (17,034 genes):

```bash
pixi run python scripts/create_igv_bed.py \
  data/project2_epigenetics/hbc04693_rnaseq/full_DE_results.csv \
  data/project2_epigenetics/hbc04693_rnaseq/hbc04693_genes.bed \
  --species human
```

**Results:**
- **Up-regulated**: 596 genes (red)
- **Down-regulated**: 307 genes (blue)
- **Significant low FC**: 4,560 genes (orange)
- **Not significant**: 11,571 genes (gray)

---

## Deploying to AWS

### Prerequisites

- AWS CLI configured with proper credentials
- CloudFront distribution already deployed (see [AWS_DEPLOYMENT.md](AWS_DEPLOYMENT.md))
- Environment variables set:
  ```bash
  export BUCKET_NAME="hcbc-igv-web-skinpo1"
  export DISTRIBUTION_ID="E1234567890ABC"
  ```

### Option 1: Full Deployment (All Files)

Use the deployment script to upload all files:

```bash
./deploy.sh
```

This uploads everything and creates a CloudFront invalidation.

### Option 2: Incremental Upload (Changed Files Only)

For manual updates, upload only what changed:

```bash
# 1. Upload new data files
aws s3 sync data/project3_abcb5/new_experiment/ \
  s3://${BUCKET_NAME}/data/project3_abcb5/new_experiment/ \
  --exclude ".DS_Store"

# 2. Upload updated metadata (CSV + JSON)
aws s3 cp resources/tracks/project3_abcb5.csv \
  s3://${BUCKET_NAME}/resources/tracks/project3_abcb5.csv
aws s3 cp resources/tracks/project3_abcb5.json \
  s3://${BUCKET_NAME}/resources/tracks/project3_abcb5.json

# 3. Upload registry (if edited)
aws s3 cp resources/tracks/trackRegistry.json \
  s3://${BUCKET_NAME}/resources/tracks/trackRegistry.json
```

### BigWig MIME Type Fix

After uploading BigWig files, set the correct MIME type:

```bash
aws s3 cp s3://${BUCKET_NAME}/data/project2_epigenetics/hbc04693_atacseq/signal.bigwig \
  s3://${BUCKET_NAME}/data/project2_epigenetics/hbc04693_atacseq/signal.bigwig \
  --content-type "application/octet-stream" --metadata-directive REPLACE
```

### CloudFront Cache Invalidation

Invalidate only the paths you changed:

```bash
aws cloudfront create-invalidation \
  --distribution-id ${DISTRIBUTION_ID} \
  --paths "/resources/tracks/*" "/data/project3_abcb5/new_experiment/*"
```

**Tips:**
- Use specific paths instead of `/*` for faster invalidations
- Wait for status to become `Completed` (usually <10 minutes)
- Check status:
  ```bash
  aws cloudfront get-distribution --id ${DISTRIBUTION_ID} \
    --query 'Distribution.Status'
  ```

### Verification

1. Wait for CloudFront invalidation to complete
2. Visit `https://<your-distribution>.cloudfront.net`
3. Load the genome and open the project modal
4. Verify:
   - New tracks appear in the list
   - Tracks load without 403/404 errors (check browser DevTools → Network)
   - Colors and heights display correctly

---

## GitHub Actions Automation

For fully automated track updates, use the GitHub Actions workflow that runs daily. See [GITHUB_ACTIONS.md](GITHUB_ACTIONS.md) for complete documentation.

### Quick Start

1. **Configure GitHub Secrets**:
   - `AWS_ACCESS_KEY_ID`
   - `AWS_SECRET_ACCESS_KEY`
   - `S3_BUCKET_NAME`
   - `CLOUDFRONT_DISTRIBUTION_ID`

2. **Upload new files to S3**:
   ```bash
   aws s3 sync data/project1_reprogramming/ \
     s3://${BUCKET_NAME}/data/project1_reprogramming/
   ```

3. **Wait for automation**: The workflow runs daily at midnight UTC, or trigger manually from GitHub Actions tab

### What It Does

- Mounts S3 data folder directly
- Runs automation script on all projects
- Converts new CSV files to BED format
- Updates and syncs registry files
- Fixes BigWig MIME types
- Invalidates CloudFront cache

For detailed information, see [GITHUB_ACTIONS.md](GITHUB_ACTIONS.md).

---

## Troubleshooting

### Common Issues

| Symptom | Solution |
|---------|----------|
| Track appears but returns 404 | Check `url` column in CSV for typos; verify file exists in S3 |
| Track shows old data | Re-upload file and invalidate exact path in CloudFront |
| BigWig fails with MIME error | Run MIME type update command (see above) |
| Project missing from modal | Verify JSON is listed in `trackRegistry.json` for selected genome |
| CSV edits disappear | Commit manual edits before running automation; automation regenerates CSV/JSON |
| Automation fails | Check file permissions; verify pandas is installed; review error messages |
| Colors wrong in RNA-seq track | Verify DESeq2 CSV has `pvalue` and `log2FoldChange` columns; check thresholds |

### Validation Commands

```bash
# Test automation without writing files
pixi run python scripts/automate_igv_tracks.py project2_epigenetics \
  data/project2_epigenetics --genome hg38 --dry-run

# Check S3 file exists
aws s3 ls s3://${BUCKET_NAME}/data/project3_abcb5/

# Check CloudFront invalidation status
aws cloudfront get-invalidation \
  --distribution-id ${DISTRIBUTION_ID} \
  --id <INVALIDATION_ID>
```

### Getting Help

- For AWS infrastructure issues, see [AWS_DEPLOYMENT.md](AWS_DEPLOYMENT.md)
- For local setup issues, see main [README.md](../README.md)
- Check browser DevTools → Console and Network tabs for client-side errors
- Review IGV-Web documentation: https://igv.org/doc/webapp/

---

## Summary

**For all projects (RECOMMENDED):** Use the automated pipeline without arguments
```bash
pixi run python scripts/automate_igv_tracks.py
```
This processes all projects in `data/` directory automatically, skipping existing conversions.

**For a single project:** Specify the project explicitly
```bash
pixi run python scripts/automate_igv_tracks.py project_name data/project_name/
```

**For small metadata updates only:** Use manual addition
1. Edit project CSV in `resources/tracks/`
2. Test locally
3. Upload to S3 and invalidate CloudFront

**Always:**
- Test locally first with `npx http-server -a localhost .`
- Use `--dry-run` flag to preview changes before applying
- Set correct MIME types for BigWig files on S3
- Invalidate CloudFront cache after uploads
- Document conversion commands in `scripts/history_cmd.sh`
