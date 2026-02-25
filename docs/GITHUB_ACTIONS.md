# GitHub Actions Automation

Technical documentation for the automated IGV track update workflow.

**👤 For end users**: See **[ADDING_DATASETS.md](ADDING_DATASETS.md)** for how to use the workflow.

---

## Overview

The `update-igv-tracks.yml` workflow automatically:

1. Authenticates via OIDC (no stored credentials)
2. Scans S3 for data files (BED, BigWig, CSV)
3. Converts CSV files to BED format with color coding
4. Generates track metadata and configuration files
5. Syncs updated files back to S3
6. Fixes MIME types for BigWig files
7. Invalidates CloudFront cache

**Trigger**: Manual only (via GitHub Actions tab)

---

## Required GitHub Secrets

Configure in repository settings: `Settings` → `Secrets and variables` → `Actions`

| Secret | Description | Example |
|--------|-------------|---------|
| `AWS_ROLE_ARN` | IAM role ARN for OIDC | `arn:aws:iam::123456789012:role/github-actions-igv-role` |
| `S3_BUCKET_NAME` | S3 bucket name | `my-igv-web-bucket` |
| `CLOUDFRONT_DISTRIBUTION_ID` | CloudFront distribution ID | `E1234567890ABC` |

---

## AWS OIDC Setup (One-Time)

### Why OIDC?

OIDC provides:

- ✅ No long-lived credentials in GitHub
- ✅ Temporary credentials that auto-expire
- ✅ Fine-grained permissions
- ✅ No manual key rotation

### Step 1: Create OIDC Identity Provider

In AWS IAM Console:

1. Go to **IAM** → **Identity providers** → **Add provider**
2. Select **OpenID Connect**
3. **Provider URL**: `https://token.actions.githubusercontent.com`
4. **Audience**: `sts.amazonaws.com`
5. Click **Add provider**

### Step 2: Create IAM Role with Trust Policy

**Trust policy** (replace `YOUR-ACCOUNT-ID`):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::YOUR-ACCOUNT-ID:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringLike": {
          "token.actions.githubusercontent.com:sub": "repo:YOUR_GITHUB_ORG/YOUR_GITHUB_REPO:*"
        },
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com"
        }
      }
    }
  ]
}
```

### Step 3: Attach Permissions Policy

**Permissions policy** (replace `YOUR-BUCKET-NAME`):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "s3:ListBucket",
        "s3:GetObject",
        "s3:PutObject",
        "s3:DeleteObject"
      ],
      "Resource": [
        "arn:aws:s3:::YOUR-BUCKET-NAME",
        "arn:aws:s3:::YOUR-BUCKET-NAME/*"
      ]
    },
    {
      "Effect": "Allow",
      "Action": [
        "cloudfront:CreateInvalidation",
        "cloudfront:GetInvalidation",
        "cloudfront:GetDistribution"
      ],
      "Resource": "arn:aws:cloudfront::*:distribution/*"
    }
  ]
}
```

### Step 4: Add Role ARN to GitHub Secrets

1. Copy role ARN from AWS IAM
2. In GitHub: `Settings` → `Secrets and variables` → `Actions`
3. Create secret: `AWS_ROLE_ARN` = `arn:aws:iam::123456789012:role/github-actions-igv-role`

---

## Workflow Details

### How It Works

```
GitHub triggers workflow
  ↓
Generates JWT token
  ↓
AWS validates token via OIDC
  ↓
Returns temporary credentials (session-only)
  ↓
Runs automation for each configured project:
  - project1_example
  - (add more in .github/workflows/update-igv-tracks.yml)
  ↓
Syncs registry files to S3
  ↓
Fixes BigWig MIME types
  ↓
Invalidates CloudFront cache
```

### Adding New Projects

Edit `.github/workflows/update-igv-tracks.yml`:

```yaml
- name: Run IGV track automation
  run: |
    # ... existing projects ...

    # Add your new project (replace project2_myproject with your folder name)
    echo "Processing project2_myproject..."
    pixi run python scripts/automate_igv_tracks.py project2_myproject \
      --s3-bucket ${{ env.BUCKET_NAME }} \
      --s3-prefix data/project2_myproject
```

Commit and push changes.

---

## Troubleshooting

### OIDC Authentication Fails

**Symptoms**: "Error: AssumeRoleWithWebIdentity failed"

**Solutions**:

- Verify OIDC provider exists in AWS IAM
- Check trust policy includes correct repository path
- Ensure `AWS_ROLE_ARN` secret is correct
- Verify role has necessary permissions

**Test OIDC setup**:

Add to workflow:

```yaml
- name: Verify AWS identity
  run: aws sts get-caller-identity
```

### Workflow Fails During Processing

**Symptoms**: Red X, error in logs

**Solutions**:

- Check logs in GitHub Actions → Your run → "update-tracks" job
- Verify S3 bucket permissions
- Confirm CloudFront distribution ID is correct
- Check for invalid CSV format in data files

### Permission Denied Errors

**Symptoms**: "Access Denied" when accessing S3 or CloudFront

**Solutions**:

- Verify IAM role permissions policy
- Check S3 bucket exists and name matches `S3_BUCKET_NAME` secret
- Ensure CloudFront distribution ID is correct

---

## Security Best Practices

✅ **Use OIDC** - Never use long-lived access keys
✅ **Least privilege** - Grant only necessary permissions
✅ **Scope trust policy** - Limit to specific repository
✅ **Monitor logs** - Review workflow execution logs regularly
✅ **Rotate secrets** - If using any passwords, rotate periodically

---

## Related Documentation

- **[ADDING_DATASETS.md](ADDING_DATASETS.md)** - User guide for adding datasets
- **[DEVELOPMENT.md](DEVELOPMENT.md)** - Local development and manual workflows
- **[AWS_DEPLOYMENT.md](AWS_DEPLOYMENT.md)** - AWS infrastructure setup
- **[GitHub OIDC Docs](https://docs.github.com/en/actions/deployment/security-hardening-your-deployments/configuring-openid-connect-in-amazon-web-services)** - Official GitHub documentation
