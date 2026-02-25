# Setup Guide: Deploy Your Own IGV-Web Instance

This guide walks you through deploying your own instance of the IGV-Web genomics visualization platform on AWS.

---

## Prerequisites

Before starting, make sure you have:

- **AWS account** with permissions to create S3, CloudFront, Lambda, and IAM resources
- **AWS CLI** installed and configured (`aws configure`) — [Install guide](https://docs.aws.amazon.com/cli/latest/userguide/install-cliv2.html)
- **GitHub account** — you'll fork this repository
- **Pixi** — Python environment manager — [Install guide](https://pixi.sh/latest/#installation)
- **Node.js** — for local development server — [Install guide](https://nodejs.org/)

---

## Placeholder Reference

Throughout the configuration files and documentation, you'll see these placeholders. Replace each with your own values:

| Placeholder | Description | How to find it |
|---|---|---|
| `YOUR_BUCKET_NAME` | S3 bucket name (globally unique — you choose it) | Pick a name; check availability with `aws s3 ls` |
| `YOUR_AWS_REGION` | AWS region for your bucket | `us-east-1` is **required** if using Lambda@Edge |
| `YOUR_DISTRIBUTION_ID` | CloudFront distribution ID | AWS Console → CloudFront → Distributions → ID column |
| `YOUR_AWS_ACCOUNT_ID` | Your 12-digit AWS account number | `aws sts get-caller-identity --query Account --output text` |
| `YOUR_CLOUDFRONT_DOMAIN` | CloudFront auto-assigned domain | AWS Console → CloudFront → Distributions → Domain name |
| `YOUR_GITHUB_ORG` | Your GitHub username or organization | Your GitHub profile URL |
| `YOUR_GITHUB_REPO` | Your fork of this repository | The repository name after you fork |
| `YOUR_USERNAME` | Basic auth username (you choose) | — |
| `YOUR_SECURE_PASSWORD` | Basic auth password (you choose) | Use a strong, unique password |

---

## Step 1: Fork and Clone

1. Fork this repository to your GitHub account.

2. Clone your fork:
   ```bash
   git clone https://github.com/YOUR_GITHUB_ORG/YOUR_GITHUB_REPO.git
   cd YOUR_GITHUB_REPO
   pixi install
   ```

---

## Step 2: Set Up Your Credentials File

The Lambda@Edge function reads credentials from a `.env` file that you must create locally (it is never committed to git):

```bash
cp aws-configs/.env.example aws-configs/.env
```

Edit `aws-configs/.env` and set your own values:

```
BASIC_AUTH_USER=YOUR_USERNAME
BASIC_AUTH_PASSWORD=YOUR_SECURE_PASSWORD
```

> **Security note**: The `.env` file is listed in `.gitignore` and will never be committed. Do not copy it into git.

---

## Step 3: Deploy AWS Infrastructure

Follow the detailed guide: [docs/AWS_DEPLOYMENT.md](docs/AWS_DEPLOYMENT.md)

The deployment has two phases:

**Phase 1** — S3 + CloudFront (no authentication):
- Create an S3 bucket
- Configure static website hosting
- Create a CloudFront distribution
- Upload the application files
- Verify everything loads

**Phase 2** — Add password protection (Lambda@Edge):
- Create an IAM role for Lambda@Edge
- Create and deploy the Lambda function from `aws-configs/lambda-auth.js` + your `.env`
- Associate the Lambda with CloudFront
- Lock down S3 to CloudFront-only access

---

## Step 4: Set Up GitHub Actions (Automated Track Updates)

The workflow in `.github/workflows/update-igv-tracks.yml` automatically processes new data files you upload to S3.

**Configure GitHub Secrets** (`Settings → Secrets and variables → Actions`):

| Secret name | Value |
|---|---|
| `S3_BUCKET_NAME` | Your S3 bucket name |
| `AWS_ROLE_ARN` | The OIDC IAM role ARN (created in next step) |
| `CLOUDFRONT_DISTRIBUTION_ID` | Your CloudFront distribution ID |

**Set up OIDC authentication** (so GitHub Actions can access AWS without stored credentials):

Follow [docs/GITHUB_ACTIONS.md](docs/GITHUB_ACTIONS.md) — you'll need to:
1. Create an OIDC identity provider in AWS IAM
2. Create an IAM role with a trust policy referencing `YOUR_GITHUB_ORG/YOUR_GITHUB_REPO`
3. Attach an S3 + CloudFront permissions policy

---

## Step 5: Configure Your Projects

**Edit the workflow** to list your projects.

In `.github/workflows/update-igv-tracks.yml`, replace `project1_example` with your actual project folder name(s):

```yaml
pixi run python scripts/automate_igv_tracks.py my_project_name \
  --s3-bucket ${{ env.BUCKET_NAME }} \
  --s3-prefix data/my_project_name
```

Add one block per project.

---

## Step 6: Upload Data and Test

1. **Upload your genomic data files** to S3:
   ```bash
   aws s3 sync data/my_project_name/ s3://YOUR_BUCKET_NAME/data/my_project_name/
   ```

2. **Trigger the GitHub Actions workflow** manually:
   - Go to `Actions → Update IGV Tracks → Run workflow`

3. **Verify** the application loads correctly at your CloudFront URL.

See [docs/ADDING_DATASETS.md](docs/ADDING_DATASETS.md) for the full guide.

---

## Data Directory Structure

```
data/
└── my_project_name/
    ├── experiment1_atacseq/        # ATAC-seq data
    │   ├── sample1_peaks.bed
    │   └── sample1_signal.bw
    └── experiment1_rnaseq/         # RNA-seq data
        ├── deseq2_results.csv      # Auto-converted to BED
        └── condA_vs_condB.bed      # Generated output
```

- The `data/` directory is gitignored — files live in S3, not the repo
- Organize data in `data/<project_name>/<experiment_folder>/` — this structure drives automatic track grouping
- DESeq2 CSV/TXT files are automatically converted to color-coded BED tracks

---

## Detailed Documentation

| Document | Purpose |
|---|---|
| [docs/AWS_DEPLOYMENT.md](docs/AWS_DEPLOYMENT.md) | Step-by-step AWS infrastructure setup |
| [docs/GITHUB_ACTIONS.md](docs/GITHUB_ACTIONS.md) | CI/CD workflow and OIDC configuration |
| [docs/ADDING_DATASETS.md](docs/ADDING_DATASETS.md) | How to add new genomic datasets |
| [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) | Local development and manual workflows |
