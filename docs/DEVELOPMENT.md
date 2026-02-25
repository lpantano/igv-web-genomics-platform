# Local Development and Manual Dataset Management

Technical documentation for developers and system administrators.

**👤 For end users**: See **[ADDING_DATASETS.md](ADDING_DATASETS.md)** for the simple web-based workflow.

---

## When to Use This Guide

Use this guide if you need to:

- Test automation changes locally before deployment
- Debug automation scripts
- Manually edit track configurations
- Understand system internals
- Deploy via command-line

---

## Repository Structure

```
data/
├── project1_example/               # Replace with your project names
│   ├── exp1_atacseq/
│   └── exp1_rnaseq/
└── project2_myproject/

resources/tracks/
├── trackRegistry.json              # Main registry
├── project1_example.csv            # Track metadata (auto-generated)
└── project1_example.json           # IGV configuration (auto-generated)
```

**Key principles:**

- Data files: `data/<project_name>/<subfolder>/`
- Metadata: CSV files (one per project)
- Configuration: JSON files reference CSV
- Registry: `trackRegistry.json` lists all projects

---

## Local Automated Pipeline

### Prerequisites

Install Pixi and dependencies (see [README.md](../README.md)).

### Usage

**Auto-scan all projects:**

```bash
pixi run python scripts/automate_igv_tracks.py
```

**Process single project:**

```bash
pixi run python scripts/automate_igv_tracks.py project1_example data/project1_example/
```

**Dry-run mode:**

```bash
pixi run python scripts/automate_igv_tracks.py --dry-run
```

**Options:**

- `--genome <hg38|mm10>` - Specify genome (default: hg38)
- `--dry-run` - Preview changes without modifying files
- `--igv-root <path>` - Specify IGV root directory

### What It Does

1. Scans for BED, BigWig, CSV files
2. Converts CSV to BED format (if needed)
3. Generates `resources/tracks/<project>.csv`
4. Generates `resources/tracks/<project>.json`
5. Updates `trackRegistry.json`

### Testing Locally

```bash
# Start local server
npx http-server -a localhost .

# Visit http://localhost:8080
# Load genome → Open project modal → Verify tracks
```

---

## Manual Dataset Addition

### When to Use

- Fine-grained control over metadata
- Small incremental updates
- Learning the system

### Process

1. **Add data files** to `data/<project>/<subfolder>/`

2. **Convert CSV to BED** (if needed):

   ```bash
   pixi run python scripts/create_igv_bed.py \
     data/project1_example/exp1_rnaseq/full_DE_results.csv \
     data/project1_example/exp1_rnaseq/condA_vs_condB.bed \
     --species human
   ```

3. **Edit CSV** (`resources/tracks/<project>.csv`):

   Add row with columns: `Subfolder`, `Experiment_ID`, `name`, `type`, `url`, `displayMode`, `height`, `description`

   Example:
   ```csv
   exp1_atacseq,exp001,ATAC_peaks,bed,data/project1_example/exp1_atacseq/peaks.bed,,100,ATAC-seq peaks
   ```

4. **Test locally** (see above)

5. **Deploy** (see below)

---

## Converting DESeq2 Results to BED Format

### Advanced Converter (Recommended)

```bash
pixi run python scripts/create_igv_bed.py input.csv output.bed \
  --species human \
  --pval-threshold 0.05 \
  --fc-threshold 1.5
```

**Required CSV columns:**

- `gene_id` or `gene_symbol`
- `pvalue` or `padj`
- `log2FoldChange`

**Color coding:**

- Red: Up-regulated (p < 0.05, log2FC > 1.5)
- Blue: Down-regulated (p < 0.05, log2FC < -1.5)
- Orange: Significant, low fold change
- Gray: Not significant

**Options:**

- `--species <human|mouse>`
- `--pval-threshold <float>` (default: 0.05)
- `--fc-threshold <float>` (default: 1.5)
- `--use-padj` (use adjusted p-values)

---

## Deploying to AWS

### Prerequisites

```bash
export BUCKET_NAME="YOUR_BUCKET_NAME"
export DISTRIBUTION_ID="YOUR_DISTRIBUTION_ID"
```

### Full Deployment

```bash
./deploy.sh
```

### Incremental Upload

```bash
# Upload new data files (replace project1_example with your project name)
aws s3 sync data/project1_example/new_experiment/ \
  s3://${BUCKET_NAME}/data/project1_example/new_experiment/ \
  --exclude ".DS_Store"

# Upload updated metadata
aws s3 cp resources/tracks/project1_example.csv \
  s3://${BUCKET_NAME}/resources/tracks/project1_example.csv

aws s3 cp resources/tracks/project1_example.json \
  s3://${BUCKET_NAME}/resources/tracks/project1_example.json

# Upload registry
aws s3 cp resources/tracks/trackRegistry.json \
  s3://${BUCKET_NAME}/resources/tracks/trackRegistry.json
```

### BigWig MIME Type Fix

```bash
aws s3 cp s3://${BUCKET_NAME}/data/project2/file.bigwig \
  s3://${BUCKET_NAME}/data/project2/file.bigwig \
  --content-type "application/octet-stream" \
  --metadata-directive REPLACE
```

### CloudFront Cache Invalidation

```bash
aws cloudfront create-invalidation \
  --distribution-id ${DISTRIBUTION_ID} \
  --paths "/resources/tracks/*" "/data/project1_example/*"
```

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| Track returns 404 | Check `url` in CSV; verify file exists in S3 |
| Track shows old data | Invalidate CloudFront cache |
| BigWig MIME error | Run MIME type update command |
| Project missing | Verify JSON listed in `trackRegistry.json` |
| Automation fails | Check file permissions; verify pandas installed |
| Colors wrong | Verify CSV has `pvalue` and `log2FoldChange` columns |

### Validation Commands

```bash
# Test automation without writing files
pixi run python scripts/automate_igv_tracks.py --dry-run

# Check S3 file exists
aws s3 ls s3://${BUCKET_NAME}/data/project1_example/

# Check CloudFront invalidation status
aws cloudfront get-invalidation \
  --distribution-id ${DISTRIBUTION_ID} \
  --id <INVALIDATION_ID>
```

---

## Summary

**For production deployment (RECOMMENDED):**

See [ADDING_DATASETS.md](ADDING_DATASETS.md) - Upload files → Trigger GitHub Actions

**For local testing:**

```bash
# Run automation locally
pixi run python scripts/automate_igv_tracks.py

# Test locally
npx http-server -a localhost .

# Deploy to AWS
./deploy.sh
```

**Best practices:**

- Test locally before deploying
- Use `--dry-run` to preview changes
- Document commands in `scripts/history_cmd.sh`
- For production, use GitHub Actions workflow

---

## Related Documentation

- **[ADDING_DATASETS.md](ADDING_DATASETS.md)** - User-friendly dataset addition guide
- **[GITHUB_ACTIONS.md](GITHUB_ACTIONS.md)** - CI/CD workflow and OIDC setup
- **[AWS_DEPLOYMENT.md](AWS_DEPLOYMENT.md)** - AWS infrastructure setup
