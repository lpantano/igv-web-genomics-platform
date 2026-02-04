# GitHub Actions Automation

This document describes the automated IGV track update workflow that runs daily via GitHub Actions.

## Overview

The `update-igv-tracks.yml` workflow automatically:
1. Mounts the S3 data bucket to access files
2. Scans for new CSV files and converts them to BED format
3. Updates track registry files (CSV and JSON)
4. Syncs changes back to S3
5. Fixes MIME types for BigWig files
6. Invalidates CloudFront cache

## Schedule

- **Automatic**: Runs daily at midnight UTC (00:00)
- **Manual**: Can be triggered manually from GitHub Actions tab

## Prerequisites

### Required GitHub Secrets

Configure these secrets in your repository settings (`Settings` → `Secrets and variables` → `Actions`):

| Secret Name | Description | Example |
|-------------|-------------|---------|
| `AWS_ROLE_ARN` | ARN of the IAM role to assume via OIDC | `arn:aws:iam::123456789012:role/github-actions-igv-role` |
| `S3_BUCKET_NAME` | S3 bucket name for IGV data storage | `hcbc-igv-web-skinpo1` |
| `CLOUDFRONT_DISTRIBUTION_ID` | CloudFront distribution ID | `E1234567890ABC` |

**Note**: This workflow uses **OIDC (OpenID Connect)** for authentication instead of long-lived access keys, which is the current AWS best practice for GitHub Actions. This provides:
- No long-lived credentials stored in GitHub
- Temporary credentials that expire automatically
- Fine-grained permissions tied to your repository
- No need to rotate keys manually

### AWS OIDC Setup

Before using this workflow, you need to configure AWS to trust GitHub's OIDC provider. This is a one-time setup:

#### Step 1: Create OIDC Identity Provider in AWS

In AWS IAM Console:
1. Go to **IAM** → **Identity providers** → **Add provider**
2. Select **OpenID Connect**
3. Use these values:
   - **Provider URL**: `https://token.actions.githubusercontent.com`
   - **Audience**: `sts.amazonaws.com`
4. Click **Add provider**

#### Step 2: Create IAM Role with Trust Policy

Create a new IAM role and configure the trust policy to allow GitHub Actions from your repository.

**Trust policy for specific branch (main):**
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
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
          "token.actions.githubusercontent.com:sub": "repo:hbc/app-igv-skinpo1:ref:refs/heads/main"
        }
      }
    }
  ]
}
```

**Trust policy for any branch (recommended for testing):**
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
          "token.actions.githubusercontent.com:sub": "repo:hbc/app-igv-skinpo1:*"
        },
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com"
        }
      }
    }
  ]
}
```

Replace `YOUR-ACCOUNT-ID` with your AWS account ID.

#### Step 3: Attach Permissions Policy

Attach this permissions policy to the IAM role:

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

Replace `YOUR-BUCKET-NAME` with your S3 bucket name.

#### Step 4: Copy Role ARN to GitHub Secrets

1. In AWS IAM, find your role and copy its ARN (e.g., `arn:aws:iam::123456789012:role/github-actions-igv-role`)
2. In GitHub, go to **Settings** → **Secrets and variables** → **Actions**
3. Create new secret `AWS_ROLE_ARN` with the role ARN

## How It Works

### Step-by-Step Process

1. **Checkout Code**: Clones the repository

2. **Configure AWS via OIDC**: 
   - GitHub generates a JWT (JSON Web Token)
   - AWS validates the token against the trust policy
   - AWS returns temporary credentials (valid for job duration only)

3. **Mount S3 Bucket**: Uses `s3fs-fuse` to mount the S3 data folder as `./data/`

4. **Run Automation**: Scans projects and converts CSV files to BED format

5. **Sync Registry Files**: Uploads updated metadata to S3

6. **Fix MIME Types**: Ensures BigWig files have correct content type

7. **Invalidate CloudFront**: Clears cache so users see updates

## Manual Trigger

To manually run the workflow:

1. Go to **Actions** tab in GitHub
2. Select **Update IGV Tracks**
3. Click **Run workflow**
4. Select branch and click **Run workflow**

## Security Best Practices

✅ **Use OIDC** - No long-lived credentials
✅ **Least privilege** - Only grant necessary permissions
✅ **Scope trust policy** - Limit to specific repository
✅ **Use secrets** - Never commit credentials

## Troubleshooting

### OIDC Authentication Fails

- Verify OIDC provider is set up in AWS
- Check trust policy includes correct repository path
- Ensure `AWS_ROLE_ARN` secret is correct

### Permission Denied

- Verify IAM role has S3 and CloudFront permissions
- Check role trust policy allows your repository

### Test OIDC Setup

Add this step to verify authentication:
```yaml
- name: Verify AWS identity
  run: aws sts get-caller-identity
```

## Related Documentation

- [ADDING_DATASETS.md](ADDING_DATASETS.md) - Dataset addition guide
- [GitHub OIDC Documentation](https://docs.github.com/en/actions/deployment/security-hardening-your-deployments/configuring-openid-connect-in-amazon-web-services)
