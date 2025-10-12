# IGV-Web Application

This repository contains an IGV-Web application with custom genomic data tracks and configurations.

## Getting Started

### Prerequisites

- Node.js and npm installed on your system
- A modern web browser

### Installation

1. Clone this repository to your local machine:
   ```bash
   git clone <repository-url>
   cd app-igv-skinpo1
   ```

2. Install http-server globally (if not already installed):
   ```bash
   npm install -g http-server
   ```

### Running the Application

Start the http-server and pass it the path to this repository folder:

```bash
http-server -a localhost .
```

Or using npx (no global installation required):

```bash
npx http-server -a localhost .
```

### Accessing the Application

Open a web browser and navigate to:
- `http://localhost:8080`
- or `http://localhost:8080/index.html`

The IGV-Web application will load with the custom tracks and configurations included in this repository.

## Repository Structure

- `data/` - Contains project-specific genomic data organized by project:
  - `project1_reprogramming/` - Reprogramming project data
  - `project2_epigenetics/` - Epigenetics project data
    - `hbc04693_atacseq/` - ATAC-seq data (BigWig files and consensus.bed)
    - `hbc04693_rnaseq/` - RNA-seq data and DESeq2 results
  - `project3_abcb5/` - ABCB5 project data
- `scripts/` - Utility scripts for data processing
  - `deseq2_to_bed.py` - Basic DESeq2 to BED converter
  - `create_igv_bed.py` - Advanced BED creator with color coding for IGV-Web
- `resources/` - Contains session configurations and track definitions
- `css/` - Custom styling and FontAwesome icons
- `img/` - Application images and logos
- `index.html` - Main application entry point
- `igvwebConfig.js` - IGV-Web configuration file

## Adding Custom Tracks

To add custom tracks to your IGV-Web application, you can use the existing track configuration files:

### Track Configuration Files

The following track configuration files are available in the `resources/tracks/` directory:

- **`trackRegistry.json`** - Main registry file that defines available track collections
- **`project1_bed.json`** - Configuration for BED format tracks
- **`project1_bigwig.json`** - Configuration for BigWig format tracks

### How to Add Tracks

1. **Place your data files** in the appropriate project directory:
   - For project1_reprogramming: Place files in `data/project1_reprogramming/`
   - For project2_epigenetics: Place files in `data/project2_epigenetics/hbc04693_atacseq/` or `data/project2_epigenetics/hbc04693_rnaseq/`
   - For project3_abcb5: Place files in `data/project3_abcb5/`
   - For BigWig files: Place `.bw` files in the appropriate project directory
   - For BED/narrowPeak files: Place `.bed` or `.narrowPeak` files in the appropriate project directory

2. **Update track configurations**:
   - Edit `project1_bed.json` to add BED track definitions
   - Edit `project1_bigwig.json` to add BigWig track definitions
   - Update `trackRegistry.json` to register your new track collections

3. **Example track configuration**:
   ```json
   {
     "name": "HBC04693 ATAC-seq Peaks",
     "url": "data/project2_epigenetics/hbc04693_atacseq/consensus.bed",
     "type": "annotation",
     "displayMode": "EXPANDED"
   }
   ```

4. **Restart the application** after making changes to track configurations.

## Converting DESeq2 Results to BED Format

The repository includes a script to convert DESeq2 differential expression results to BED format for visualization in IGV-Web.

### Using the DESeq2 to BED Converter

The `scripts/deseq2_to_bed.py` script converts DESeq2 results to BED format with color coding:
- **Orange**: Genes with p-value < 0.05 (significant)
- **Black**: Genes with p-value ≥ 0.05 (non-significant)

### Usage

```bash
python scripts/deseq2_to_bed.py input.csv output.bed
```

### Examples

**Basic usage:**
```bash
# Convert DESeq2 results from hbc04693_rnaseq project
python scripts/deseq2_to_bed.py data/project2_epigenetics/hbc04693_rnaseq/full_DE_results.csv data/project2_epigenetics/hbc04693_rnaseq/genes.bed
```

**Advanced usage with custom thresholds:**
```bash
# Use adjusted p-values and custom fold change threshold
python scripts/create_igv_bed.py data/project2_epigenetics/hbc04693_rnaseq/full_DE_results.csv data/project2_epigenetics/hbc04693_rnaseq/hbc04693_genes.bed --pval-threshold 0.01 --fc-threshold 2.0 --use-padj
```

### Requirements

- Python 3.x
- pandas library: `pip install pandas`

### Input Format

The script expects a CSV file with DESeq2 results containing:
- `gene_id` column: Gene identifiers
- `pvalue` column: P-values from differential expression analysis

### Output Format

Creates a BED file with:
- Gene coordinates (requires gene annotation lookup)
- Color coding based on significance and fold change
- Proper BED format for IGV-Web visualization

### Color Coding System (Advanced Script)

The `create_igv_bed.py` script uses a sophisticated color coding system:

- **Red (255,0,0)**: Up-regulated genes (p < threshold & log2FC > FC_threshold)
- **Blue (0,0,255)**: Down-regulated genes (p < threshold & log2FC < -FC_threshold)  
- **Orange (255,165,0)**: Significant but low fold change (p < threshold & |log2FC| < FC_threshold)
- **Gray (128,128,128)**: Not significant (p ≥ threshold)

### Real Data Example

From the hbc04693 dataset (17,034 genes):
- **Up-regulated**: 596 genes (red)
- **Down-regulated**: 307 genes (blue)  
- **Significant low FC**: 4,560 genes (orange)
- **Not significant**: 11,571 genes (gray)

## Automated Track Pipeline

This repository includes an automated pipeline for adding new projects to IGV tracks. The pipeline automatically:

1. **Scans directories** for ATAC-seq (BED/BigWig files) and RNA-seq (BED files or DE_results*.csv files)
2. **Converts files** using `scripts/create_igv_bed.py` when needed
3. **Creates/updates project-specific JSON files** in `resources/tracks/`
4. **Registers tracks** in the main `trackRegistry.json` for the specified genome

### Quick Start

Use the wrapper script for easy project addition:

```bash
./add_project_tracks.sh <project_name> <data_directory> [genome]
```

**Examples:**
```bash
# Add a new project with default hg38 genome
./add_project_tracks.sh project3_abcb5 data/project3_abcb5/

# Add a project with specific genome
./add_project_tracks.sh hbc04693_epigenetics data/project2_epigenetics/ hg38

# Add a mouse project
./add_project_tracks.sh my_project /path/to/data mm10
```

### Direct Python Usage

For more control, use the Python script directly:

```bash
python scripts/automate_igv_tracks.py <project_name> <data_directory> [--genome hg38] [--igv-root /path/to/igv]
```

### How It Works

The automation pipeline:

1. **File Discovery**: 
   - ATAC-seq: Finds `.bed`, `.narrowPeak`, `.broadPeak`, `.bw`, `.bigwig` files
   - RNA-seq: First looks for existing `.bed` files, then falls back to `DE_results*.csv` files

2. **File Conversion**: 
   - Automatically runs `create_igv_bed.py` on DE results CSV files
   - Converts to BED format with color coding for differential expression

3. **JSON Generation**: 
   - Creates `resources/tracks/<project_name>.json` with all discovered tracks
   - Updates existing JSON files if they already exist
   - Properly formats tracks with appropriate types (annotation, wig, bed)

4. **Registry Update**: 
   - Adds the new project JSON to `trackRegistry.json`
   - Registers tracks under the specified genome (default: hg38)

### Track Types Generated

- **ATAC-seq BED files**: Annotated as `bed` type for peak visualization
- **ATAC-seq BigWig files**: Annotated as `wig` type with automatic color assignment
- **RNA-seq BED files**: Annotated as `annotation` type with expanded display and DE gene descriptions

### Requirements

- Python 3.x with pandas library
- The `scripts/create_igv_bed.py` script (included)
- Proper directory structure with data files

## Additional Resources

For more information about hosting and running IGV-Web applications, see the official IGV documentation:
- [Hosting Your Own IGV-Web](https://igv.org/doc/webapp/#Hosting/#serving-and-running-the-app)

## Notes

- Large genomic data files (*.bed, *.bw, *.narrowPeak) are excluded from git tracking via .gitignore
- The application is configured to work with the included genomic datasets and custom tracks
- The automation pipeline preserves existing track configurations when updating projects
