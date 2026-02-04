# IGV-Web Application

This repository contains an IGV-Web application with custom genomic data tracks and configurations for visualization of ATAC-seq, RNA-seq, and other genomic datasets.

**Production Access:** https://d3vmnhp176lfr2.cloudfront.net/

## Getting Started

### Prerequisites

- Node.js and npm (for local development)
- A modern web browser
- [Pixi](https://pixi.sh/) (for Python dependencies and dataset management)

### Local Setup

1. **Clone the repository:**
   ```bash
   git clone <repository-url>
   cd app-igv-skinpo1
   ```

2. **Install Node.js and npm** (if not already installed):
   
   Visit [https://nodejs.org/](https://nodejs.org/) and download the LTS version, or use the recommended installer:
   ```bash
   curl -fsSL https://nodejs.org/dist/v20.11.0/node-v20.11.0.pkg -o node.pkg
   sudo installer -pkg node.pkg -target /
   rm node.pkg
   ```
   
   Verify installation:
   ```bash
   node --version
   npm --version
   npx --version
   ```

3. **Install Pixi** (if not already installed):
   ```bash
   curl -fsSL https://pixi.sh/install.sh | bash
   ```
   After installation, restart your terminal or run:
   ```bash
   source ~/.bashrc  # or ~/.zshrc depending on your shell
   ```

4. **Install dependencies:**
   ```bash
   pixi install
   ```

5. **Start local server:**
   ```bash
   npx http-server -a localhost .
   ```

6. **Access the application:**
   - Open browser to `http://localhost:8080`
   - The IGV-Web application will load with all configured tracks

## Repository Structure

```
data/                              # Genomic data organized by project
├── project1_reprogramming/        # Reprogramming project data
├── project2_epigenetics/          # Epigenetics project (ATAC-seq, RNA-seq)
└── project3_abcb5/                # ABCB5 project data

resources/tracks/                  # Track configurations
├── trackRegistry.json             # Main registry of all projects
├── project2_epigenetics.csv       # Track metadata for project 2
├── project2_epigenetics.json      # IGV config for project 2
├── project3_abcb5.csv             # Track metadata for project 3
└── project3_abcb5.json            # IGV config for project 3

scripts/                           # Automation and data processing
├── automate_igv_tracks.py         # Automated track pipeline
├── create_igv_bed.py              # DESeq2 to BED converter (advanced)
└── deseq2_to_bed.py               # DESeq2 to BED converter (simple)

docs/                              # Documentation
├── AWS_DEPLOYMENT.md              # AWS deployment with password protection
└── ADDING_DATASETS.md             # Complete guide for adding datasets

css/, img/, annotation/            # Application assets
index.html, igvwebConfig.js        # Application entry points
```

## Documentation

- **[Adding Datasets](docs/ADDING_DATASETS.md)** - Complete guide for adding new genomic datasets (automated or manual)
- **[AWS Deployment](docs/AWS_DEPLOYMENT.md)** - Deploy to AWS S3 + CloudFront with password protection

## Quick Reference

### Adding New Datasets

**Automated (recommended):**
```bash
pixi run python scripts/automate_igv_tracks.py project_name data/project_name/
```

**Manual (for small updates):**
1. Place files in `data/project_name/`
2. Edit `resources/tracks/project_name.csv`
3. Test locally: `npx http-server -a localhost .`

**For complete instructions, see [docs/ADDING_DATASETS.md](docs/ADDING_DATASETS.md)**

### Deploying to AWS

```bash
# Set environment variables
export BUCKET_NAME="hcbc-igv-web-skinpo1"
export DISTRIBUTION_ID="your-distribution-id"

# Deploy all files
./deploy.sh

# Or deploy specific files
aws s3 sync data/ s3://${BUCKET_NAME}/data/
aws cloudfront create-invalidation --distribution-id ${DISTRIBUTION_ID} --paths "/*"
```

**For complete instructions, see [docs/AWS_DEPLOYMENT.md](docs/AWS_DEPLOYMENT.md)**

## Additional Resources

- [IGV-Web Official Documentation](https://igv.org/doc/webapp/)
- [Hosting IGV-Web Applications](https://igv.org/doc/webapp/#Hosting/#serving-and-running-the-app)

## Notes

- Large genomic files (*.bed, *.bw, *.narrowPeak) are excluded from git via .gitignore
- Application supports hg38 (human) and mm10 (mouse) genomes
- BigWig files require correct MIME type (`application/octet-stream`) in AWS S3
