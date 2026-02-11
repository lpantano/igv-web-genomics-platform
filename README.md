# IGV-Web Application

Custom IGV-Web application for visualizing genomic data tracks (ATAC-seq, RNA-seq, ChIP-seq, etc.).

**Production Access:** https://d3vmnhp176lfr2.cloudfront.net/

---

## Quick Start

### Local Development

1. **Prerequisites**: Install [Node.js](https://nodejs.org/) and [Pixi](https://pixi.sh/)

2. **Clone and install**:
   ```bash
   git clone <repository-url>
   cd app-igv-skinpo1
   pixi install
   ```

3. **Start local server**:
   ```bash
   npx http-server -a localhost .
   ```

4. **Open browser**: http://localhost:8080

---

## Repository Structure

Make a link from the Dropbox folder `Consults/skin_aging_po1/igv_data` to `data`. It should look like this:


```
data/                              # Genomic data by project
├── project1_reprogramming/
├── project2_epigenetics/
└── project3_abcb5/

resources/tracks/                  # Track configurations
├── trackRegistry.json             # Main registry
├── project2_epigenetics.csv       # Track metadata
└── project2_epigenetics.json      # IGV configuration

scripts/                           # Automation tools
├── automate_igv_tracks.py         # Automated pipeline
└── create_igv_bed.py              # DESeq2 to BED converter

docs/                              # Documentation
├── ADDING_DATASETS.md             # User guide for adding datasets
├── DEVELOPMENT.md                 # Developer/technical guide
├── GITHUB_ACTIONS.md              # CI/CD workflow setup
└── AWS_DEPLOYMENT.md              # AWS infrastructure setup
```

Tip: `ln -s [HARVARD_DROPBOX_FOLDER]Consults/skin_aging_po1/igv_data data` to make the link

---

## Documentation

### For End Users

**📄 [Adding Datasets](docs/ADDING_DATASETS.md)** - Add new genomic datasets (web-based, no command-line)

### For Developers

**📄 [Development Guide](docs/DEVELOPMENT.md)** - Local development, manual workflows, command-line tools

### For Administrators

**📄 [GitHub Actions](docs/GITHUB_ACTIONS.md)** - Automated workflow and OIDC setup

**📄 [AWS Deployment](docs/AWS_DEPLOYMENT.md)** - AWS infrastructure with password protection

---

## Common Tasks

### Adding Datasets (Recommended)

See **[docs/ADDING_DATASETS.md](docs/ADDING_DATASETS.md)** for the complete guide:

1. Upload files via web interface to S3
2. Trigger GitHub Actions workflow
3. Verify on website (10-15 minutes)

### Local Testing (Developers)

See **[docs/DEVELOPMENT.md](docs/DEVELOPMENT.md)** for technical details:

```bash
# Run automation locally
pixi run python scripts/automate_igv_tracks.py

# Test in browser
npx http-server -a localhost .
```

### AWS Deployment (Administrators)

See **[docs/AWS_DEPLOYMENT.md](docs/AWS_DEPLOYMENT.md)** for infrastructure setup.

---

## Additional Resources

- [IGV-Web Official Documentation](https://igv.org/doc/webapp/)
- [Hosting IGV-Web Applications](https://igv.org/doc/webapp/#Hosting/#serving-and-running-the-app)

---

## Notes

- Large genomic files (*.bed, *.bw, *.narrowPeak) excluded from git
- Supports hg38 (human) and mm10 (mouse) genomes
- BigWig files require `application/octet-stream` MIME type in S3
