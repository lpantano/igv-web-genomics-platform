# IGV-Web Application on AWS — Template

A deployable template for hosting a custom [IGV-Web](https://igv.org/doc/webapp/) genomic data visualization platform on AWS, with automated track management via GitHub Actions.

After deploying, your application will be accessible at your own CloudFront URL (e.g. `https://dXXXXXXXXXX.cloudfront.net/`), optionally with password protection.

> **New here?** Start with [SETUP.md](SETUP.md) for a step-by-step guide to deploying your own instance.

---

## Architecture Overview

This application uses several AWS and development services:

- **GitHub** - Version control, source code repository, and automated CI/CD workflows via GitHub Actions
- **AWS S3** - Cloud storage for genomic data files (BED, BigWig, narrowPeak) and static web assets
- **CloudFront** - Content delivery network (CDN) for fast global access and password-protected distribution
- **Lambda@Edge** - Serverless functions for authentication and request/response handling at CloudFront edge locations
- **GitHub Actions** - Automated deployment pipeline that syncs code and data to S3 on push/workflow trigger
- **OIDC (OpenID Connect)** - Secure authentication between GitHub Actions and AWS without storing credentials

---

## Quick Start (Local Development)

1. **Prerequisites**: Install [Node.js](https://nodejs.org/) and [Pixi](https://pixi.sh/)

2. **Clone and install**:
   ```bash
   git clone <your-repository-url>
   cd <your-repository-name>
   pixi install
   ```

3. **Start local server**:
   ```bash
   npx http-server -a localhost .
   ```

4. **Open browser**: http://localhost:8080

---

## Repository Structure

```
data/                              # Genomic data by project (gitignored; upload to S3)
├── project1_example/              # Example project — replace with your own
└── project2_myproject/            # Add more projects here

resources/tracks/                  # Track configurations (committed to git)
├── trackRegistry.json             # Main registry — lists all project JSONs
├── project1_example.json          # IGV configuration for each project
└── project1_example.csv           # Track metadata table (auto-generated)

scripts/                           # Automation tools
├── automate_igv_tracks.py         # Automated pipeline (S3 or local)
└── create_igv_bed.py              # DESeq2 results to BED converter

aws-configs/                       # AWS configuration templates
├── .env.example                   # Template for Lambda auth credentials
├── bucket-policy.json             # S3 bucket policy template
├── cloudfront-distribution.json   # CloudFront distribution template
├── lambda-auth.js                 # Lambda@Edge basic auth function
└── cors.json                      # S3 CORS configuration

docs/                              # Documentation
├── ADDING_DATASETS.md             # Guide for adding new datasets
├── DEVELOPMENT.md                 # Local development and CLI tools
├── GITHUB_ACTIONS.md              # CI/CD workflow and OIDC setup
└── AWS_DEPLOYMENT.md              # AWS infrastructure setup guide
```

---

## Documentation

### For New Users (First-time Setup)

**📄 [SETUP.md](SETUP.md)** — Start here. Step-by-step guide to deploy your own instance.

### For End Users (Adding Data)

**📄 [Adding Datasets](docs/ADDING_DATASETS.md)** - Add new genomic datasets (web-based, no command-line needed)

### For Developers

**📄 [Development Guide](docs/DEVELOPMENT.md)** - Local development, manual workflows, command-line tools

### For Administrators

**📄 [GitHub Actions](docs/GITHUB_ACTIONS.md)** - Automated workflow and OIDC setup

**📄 [AWS Deployment](docs/AWS_DEPLOYMENT.md)** - AWS infrastructure with password protection

---

## Common Tasks

### Adding Datasets (Recommended)

See **[docs/ADDING_DATASETS.md](docs/ADDING_DATASETS.md)** for the complete guide:

1. Upload files via S3 Console or CLI to `data/<project_name>/<subfolder>/`
2. Trigger GitHub Actions workflow manually
3. Verify on website (allow 10–15 minutes for CloudFront cache to clear)

### Local Testing (Developers)

See **[docs/DEVELOPMENT.md](docs/DEVELOPMENT.md)** for technical details:

```bash
# Run automation locally
pixi run python scripts/automate_igv_tracks.py project1_example data/project1_example/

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

- Large genomic files (`*.bed`, `*.bw`, `*.narrowPeak`) are excluded from git — upload them to S3
- Supports `hg38` (human) and `mm10` (mouse) genomes; extend `igvwebConfig.js` for others
- BigWig files require `application/octet-stream` MIME type in S3 (handled automatically by the GitHub Actions workflow)
