# Adding Datasets to IGV-Web

This guide explains how to add new genomic datasets to the IGV-Web application. Designed for **non-technical users** - no command-line required.

---

## Quick Overview

**Two simple steps:**

1. **Upload your files** using the web application to S3
2. **Trigger automation** via GitHub Actions (one click)

The automation does everything else:
- ✅ Converts DESeq2 results to visualization format
- ✅ Creates track configurations automatically
- ✅ Deploys to website

**⏱️ Total time**: 10-15 minutes from upload to live

---

## Step 1: Upload Your Data Files

Upload files using the web application interface to the S3 bucket.

**File types supported:**
- **BED files** (`.bed`, `.narrowPeak`, `.broadPeak`) - Peaks and regions
- **BigWig files** (`.bw`, `.bigwig`) - Signal/coverage tracks
- **DESeq2 results** (`.csv`, `.txt`) - Differential expression (auto-converted)

**Where to upload:**
- Path: `data/<project_name>/<your_experiment_folder>/`
- Current projects: `project1_example` (replace with your actual project names)
- Use descriptive folder names (e.g., `exp001_atacseq`, `experiment_2024_01`)

**Example:**
```
data/project1_example/exp001_atacseq/
  ├── peaks.bed
  └── signal.bigwig
```

---

## Step 2: Trigger the Automation

After uploading files:

1. Go to **GitHub Actions** in your repository (`https://github.com/YOUR_GITHUB_ORG/YOUR_GITHUB_REPO/actions`)
2. Click **"Update IGV Tracks"** (left sidebar)
3. Click **"Run workflow"** button (top right)
4. Select branch: **main**
5. Click green **"Run workflow"** button

The automation starts immediately.

---

## Step 3: Monitor Progress

1. Click your workflow run (top of list)
2. Click **"update-tracks"** job for details
3. Wait 5-15 minutes for completion
4. Look for: ✅ Green checkmarks = Success

---

## Step 4: Verify on Website

**Wait 5-10 minutes** after workflow completes (cache needs to clear).

1. Open the IGV-Web application
2. Select genome: `hg38` or `mm10`
3. Open project modal (project button in toolbar)
4. Select your project
5. Your new tracks appear in the list
6. Click track name to load

**Check:**
- Tracks load without errors
- Colors correct (RNA-seq: Red=Up, Blue=Down, Orange=Significant, Gray=NS)
- Data displays properly

---

## File Format Requirements

### DESeq2 Results (CSV)

For RNA-seq differential expression, include these columns:

**Required columns:**
- `gene_id` or `gene_symbol`
- `pvalue` or `padj`
- `log2FoldChange`

**Example:**
```csv
gene_id,gene_symbol,log2FoldChange,pvalue,padj
ENSG00000000003,TSPAN6,2.3,0.001,0.01
ENSG00000000005,TNMD,-1.8,0.002,0.015
```

**Automatic color coding:**
- Red: Up-regulated (significant + high fold change)
- Blue: Down-regulated (significant + high fold change)
- Orange: Significant but low fold change
- Gray: Not significant

### BED Files

Standard format (tab-separated):
```
chr1  100000  101000  peak1  100  .
```

### BigWig Files

No preparation needed - just upload the file.

---

## Troubleshooting

### Workflow Fails

Check GitHub Actions logs for errors:
- **Invalid CSV**: Verify required columns exist
- **Permission error**: Contact administrator
- **File not found**: Check upload path

### Tracks Don't Appear

- Wait full 15 minutes (processing + cache)
- Hard refresh: `Ctrl+Shift+R` (Windows) or `Cmd+Shift+R` (Mac)
- Try incognito/private window
- Verify correct genome selected

### Tracks Show Errors

- **404 error**: Contact administrator (path issue)
- **Old data showing**: Wait 15 minutes for cache clear

---

## Adding a New Project

To create a new project (not just add files):

1. Upload files to: `data/<new_project_name>/subfolder/`
2. **Contact administrator** to configure workflow
3. After setup, use normal process above

---

## For Developers

Technical documentation for:
- Command-line workflows
- Local testing
- Manual configuration
- System internals

See **[DEVELOPMENT.md](DEVELOPMENT.md)** and **[GITHUB_ACTIONS.md](GITHUB_ACTIONS.md)**

---

## Getting Help

- **Workflow logs**: GitHub Actions → Your run → "update-tracks" job
- **Still not working**: Wait 15 minutes, hard refresh browser
- **Need assistance**: Contact repository administrators
