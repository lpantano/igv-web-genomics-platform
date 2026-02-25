# AWS Deployment Guide with Password Protection

This guide provides step-by-step instructions for deploying the IGV-Web application to AWS S3 with optional password protection using CloudFront and Lambda@Edge.

## Deployment Strategy

We'll deploy in **two phases**:

1. **Phase 1**: Basic deployment without password protection - Test that everything works
2. **Phase 2**: Add password protection with Lambda@Edge

## Architecture Overview

**Phase 1 (Testing):**
```
User → CloudFront → S3 Bucket (Static Website)
```

**Phase 2 (Production with Auth):**
```
User → CloudFront (with Lambda@Edge auth) → S3 Bucket (Static Website)
```

**Components:**
- **S3 Bucket**: Hosts static files (HTML, JS, CSS, data files)
- **CloudFront**: CDN distribution with custom domain support
- **Lambda@Edge** (Phase 2): Provides Basic Authentication at the edge
- **Route 53** (optional): Custom domain management

## Prerequisites

- AWS Account with appropriate permissions
- AWS CLI installed and configured (`aws configure`)
- Basic knowledge of AWS services
- (Optional) A custom domain name

---

# PHASE 1: Basic Deployment (No Password Protection)

In this phase, we'll deploy the application publicly to verify everything works correctly before adding authentication.


---

# PHASE 1: Basic Deployment (No Password Protection)

In this phase, we'll deploy the application publicly to verify everything works correctly before adding authentication.

## Phase 1 - Step 1: Create S3 Bucket for Static Website

### 1.1 Create the Bucket

```bash
# Set your bucket name (must be globally unique)
# Change this to your own preferred bucket name
BUCKET_NAME="YOUR_BUCKET_NAME"
REGION="us-east-1"

# Create the bucket
aws s3 mb s3://${BUCKET_NAME} --region ${REGION}
```

**✏️ Note**: `YOUR_BUCKET_NAME` is used as a placeholder throughout this guide. Replace it with your own chosen bucket name wherever you see it.

### 1.2 Enable Static Website Hosting

```bash
# Enable static website hosting
aws s3 website s3://${BUCKET_NAME} \
  --index-document index.html \
  --error-document index.html
```

### 1.3 Create Bucket Policy

Create a file named `bucket-policy.json` (or use the one in `aws-configs/bucket-policy.json`):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "PublicReadGetObject",
      "Effect": "Allow",
      "Principal": "*",
      "Action": "s3:GetObject",
      "Resource": "arn:aws:s3:::YOUR_BUCKET_NAME/*"
    }
  ]
}
```

**✏️ Important**: Replace `YOUR_BUCKET_NAME` with your actual bucket name from Step 1.1.

Apply the policy:

```bash
aws s3api put-bucket-policy \
  --bucket ${BUCKET_NAME} \
  --policy file://bucket-policy.json
```

### 1.4 Disable Block Public Access (for CloudFront)

```bash
aws s3api put-public-access-block \
  --bucket ${BUCKET_NAME} \
  --public-access-block-configuration \
  "BlockPublicAcls=false,IgnorePublicAcls=false,BlockPublicPolicy=false,RestrictPublicBuckets=false"
```

## Phase 1 - Step 2: Upload Application Files to S3

### 2.1 Sync Files to S3

```bash
# From the repository root directory
aws s3 sync . s3://${BUCKET_NAME}/ \
  --exclude ".git/*" \
  --exclude ".gitignore" \
  --exclude "node_modules/*" \
  --exclude ".DS_Store" \
  --exclude "docs/*" \
  --exclude "*.md" \
  --exclude "pixi.toml" \
  --cache-control "public, max-age=3600"
```

### 2.2 Set Correct MIME Types for Special Files

```bash
# Set MIME type for JavaScript modules
aws s3 cp s3://${BUCKET_NAME}/app_bundle-2.3.0.esm.js \
  s3://${BUCKET_NAME}/app_bundle-2.3.0.esm.js \
  --content-type "application/javascript" \
  --metadata-directive REPLACE

# Set MIME type for BigWig files
aws s3 cp s3://${BUCKET_NAME}/data/ s3://${BUCKET_NAME}/data/ \
  --recursive --exclude "*" --include "*.bw" \
  --content-type "application/octet-stream" \
  --metadata-directive REPLACE
```

## Phase 1 - Step 3: Create CloudFront Distribution (Without Auth)

For Phase 1, we'll create a CloudFront distribution **without** Lambda@Edge authentication to test the deployment.

You can create the distribution using either the **AWS Console** (easier) or **AWS CLI** (automation-friendly).

### Option A: Create Distribution via AWS Console (Recommended for First Time)

1. Go to **CloudFront Console**
2. Click **"Create Distribution"**

3. **Origin Settings:**
   - **Origin domain**: Select your S3 bucket from the dropdown (e.g., `YOUR_BUCKET_NAME.s3.us-east-1.amazonaws.com`)
   - **Origin path**: (leave empty)
   - **Name**: `S3-igv-web` (auto-filled)
   - **Origin access**: **Public** (we'll secure this in Phase 2)

4. **Default Cache Behavior:**
   - **Viewer protocol policy**: **Redirect HTTP to HTTPS**
   - **Allowed HTTP methods**: **GET, HEAD**
   - **Cache key and origin requests**: **Cache policy and origin request policy (recommended)**
   - **Cache policy**: **CachingOptimized**
   - **Compress objects automatically**: **Yes**
   - **Function associations**: **None** (we'll add auth in Phase 2)

5. **Settings:**
   - **Price class**: **Use Only North America and Europe** (or choose based on your needs)
   - **Alternate domain name (CNAME)**: (leave empty for now)
   - **Custom SSL certificate**: (leave as default)
   - **Default root object**: `index.html`
   - **Standard logging**: **Off** (or enable if desired)

6. Click **"Create Distribution"**

**⏱️ Note**: Distribution creation takes 5-15 minutes. Wait for status to change from "In Progress" to "Deployed".

### Option B: Create Distribution via AWS CLI

Create a configuration file `cloudfront-distribution-config.json`:

```json
{
  "CallerReference": "igv-web-$(date +%s)",
  "Comment": "IGV Web Application - Phase 1 (No Auth)",
  "Enabled": true,
  "Origins": {
    "Quantity": 1,
    "Items": [
      {
        "Id": "S3-igv-web",
        "DomainName": "YOUR_BUCKET_NAME.s3.YOUR_AWS_REGION.amazonaws.com",
        "CustomOriginConfig": {
          "HTTPPort": 80,
          "HTTPSPort": 443,
          "OriginProtocolPolicy": "http-only"
        }
      }
    ]
  },
  "DefaultRootObject": "index.html",
  "DefaultCacheBehavior": {
    "TargetOriginId": "S3-igv-web",
    "ViewerProtocolPolicy": "redirect-to-https",
    "AllowedMethods": {
      "Quantity": 2,
      "Items": ["GET", "HEAD"],
      "CachedMethods": {
        "Quantity": 2,
        "Items": ["GET", "HEAD"]
      }
    },
    "Compress": true,
    "ForwardedValues": {
      "QueryString": false,
      "Cookies": {
        "Forward": "none"
      }
    },
    "MinTTL": 0,
    "DefaultTTL": 86400,
    "MaxTTL": 31536000,
    "TrustedSigners": {
      "Enabled": false,
      "Quantity": 0
    }
  },
  "PriceClass": "PriceClass_100"
}
```

**✏️ Important**: Replace `YOUR_BUCKET_NAME.s3.YOUR_AWS_REGION.amazonaws.com` with your actual S3 bucket domain.

Create the distribution:

```bash
# Create distribution
aws cloudfront create-distribution \
  --distribution-config file://cloudfront-distribution-config.json

# Or in one command with environment variables:
aws cloudfront create-distribution \
  --distribution-config "{
    \"CallerReference\": \"igv-web-$(date +%s)\",
    \"Comment\": \"IGV Web Application - Phase 1\",
    \"Enabled\": true,
    \"Origins\": {
      \"Quantity\": 1,
      \"Items\": [{
        \"Id\": \"S3-igv-web\",
        \"DomainName\": \"${BUCKET_NAME}.s3.${REGION}.amazonaws.com\",
        \"CustomOriginConfig\": {
          \"HTTPPort\": 80,
          \"HTTPSPort\": 443,
          \"OriginProtocolPolicy\": \"http-only\"
        }
      }]
    },
    \"DefaultRootObject\": \"index.html\",
    \"DefaultCacheBehavior\": {
      \"TargetOriginId\": \"S3-igv-web\",
      \"ViewerProtocolPolicy\": \"redirect-to-https\",
      \"AllowedMethods\": {
        \"Quantity\": 2,
        \"Items\": [\"GET\", \"HEAD\"],
        \"CachedMethods\": {
          \"Quantity\": 2,
          \"Items\": [\"GET\", \"HEAD\"]
        }
      },
      \"Compress\": true,
      \"ForwardedValues\": {
        \"QueryString\": false,
        \"Cookies\": {\"Forward\": \"none\"}
      },
      \"MinTTL\": 0,
      \"DefaultTTL\": 86400,
      \"MaxTTL\": 31536000,
      \"TrustedSigners\": {
        \"Enabled\": false,
        \"Quantity\": 0
      }
    },
    \"PriceClass\": \"PriceClass_100\"
  }"
```

**Save the Distribution ID** from the output:

```bash
# Extract distribution ID from output
DISTRIBUTION_ID=$(aws cloudfront list-distributions \
  --query "DistributionList.Items[?Comment=='IGV Web Application - Phase 1'].Id" \
  --output text)

echo "Distribution ID: ${DISTRIBUTION_ID}"

# Save for future use
export DISTRIBUTION_ID="${DISTRIBUTION_ID}"
echo "export DISTRIBUTION_ID=\"${DISTRIBUTION_ID}\"" >> ~/.bashrc
```

**⏱️ Note**: Distribution creation takes 5-15 minutes. Monitor status:

```bash
# Check distribution status
aws cloudfront get-distribution --id ${DISTRIBUTION_ID} \
  --query 'Distribution.Status' --output text

# Wait until status is "Deployed"
```

### 3.2 Get Your CloudFront URL

Once deployed:

```bash
# List your distributions
aws cloudfront list-distributions \
  --query 'DistributionList.Items[*].[Id,DomainName,Comment]' \
  --output table
```

Note your distribution details:
- **Distribution ID**: (e.g., `E1234567890ABC`)
- **Domain Name**: (e.g., `d1234567890.cloudfront.net`)

### 3.3 Update Environment Variables

```bash
# Save these for future deployments (replace with your actual values)
export BUCKET_NAME="YOUR_BUCKET_NAME"
export DISTRIBUTION_ID="YOUR_DISTRIBUTION_ID"

# Optional: Add to your ~/.bashrc or ~/.zshrc
echo "export BUCKET_NAME=\"YOUR_BUCKET_NAME\"" >> ~/.bashrc
echo "export DISTRIBUTION_ID=\"YOUR_DISTRIBUTION_ID\"" >> ~/.bashrc
```

## Phase 1 - Step 4: Test Your Deployment

### 4.1 Access the Application

Open your browser and navigate to your CloudFront URL:

```
https://d1234567890.cloudfront.net
```

You should see the IGV-Web application load without any authentication prompt.

### 4.2 Verify Functionality

Test the following:

- ✅ Application loads correctly
- ✅ IGV genome browser displays
- ✅ Track registry loads
- ✅ Can load tracks from different projects
- ✅ BigWig files display properly
- ✅ BED files display with correct colors
- ✅ Navigation and zoom work smoothly

### 4.3 Troubleshooting Phase 1

**Issue: 403 Forbidden**
- Check S3 bucket policy is applied correctly
- Verify Block Public Access settings are disabled
- Ensure files were uploaded successfully: `aws s3 ls s3://${BUCKET_NAME}/`

**Issue: Application loads but no data**
- Check MIME types are set correctly (see Step 2.2)
- Check browser console for CORS errors
- Verify file paths in track configuration files

**Issue: CloudFront shows old content**
- Create invalidation: `aws cloudfront create-invalidation --distribution-id ${DISTRIBUTION_ID} --paths "/*"`
- Wait 5-10 minutes for invalidation to complete

### 4.4 Configure Custom Error Responses (Optional)

To handle SPA routing properly:

1. In CloudFront Console, select your distribution
2. Go to **"Error Pages"** tab
3. Click **"Create Custom Error Response"**:
   - **HTTP error code**: 403
   - **Customize error response**: Yes
   - **Response page path**: `/index.html`
   - **HTTP response code**: 200
4. Click **"Create Custom Error Response"**

---

# PHASE 2: Add Password Protection

Once you've verified everything works in Phase 1, proceed to add authentication.

## Phase 2 - Step 1: Create IAM Role for Lambda@Edge

**⚠️ Important**: Lambda@Edge functions **must** be created in the **us-east-1** region.

### 1.1 Create Lambda Execution Role

First, create an IAM role that allows both Lambda and Lambda@Edge services to execute:

```bash
# Create trust policy file
cat > /tmp/lambda-trust-policy.json << 'EOF'
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": [
          "lambda.amazonaws.com",
          "edgelambda.amazonaws.com"
        ]
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
EOF

# Create the IAM role
aws iam create-role \
  --role-name lambda-edge-execution-role \
  --assume-role-policy-document file:///tmp/lambda-trust-policy.json \
  --description "Execution role for Lambda@Edge functions"

# Attach basic execution policy for CloudWatch Logs
aws iam attach-role-policy \
  --role-name lambda-edge-execution-role \
  --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
```

**✅ Role Created**: `lambda-edge-execution-role` with permissions for Lambda@Edge execution and CloudWatch logging.

## Phase 2 - Step 2: Create and Deploy Lambda Function

### 2.1 Prepare Lambda Function Code

The Lambda function code is located in `aws-configs/lambda-auth.js` and now reads credentials from environment variables. Create or update a gitignored `.env` file alongside the Lambda code:

Copy the example file and fill in your own credentials:

```bash
cp aws-configs/.env.example aws-configs/.env
# Edit aws-configs/.env and set your own username and password
```

**✏️ Important**: Never commit `.env` to version control — it contains sensitive credentials. Keep `.env` out of version control but include it when packaging the Lambda bundle so the variables are available at runtime (Lambda@Edge does not currently support native environment variables).

### 2.2 Package and Create Lambda Function

```bash
# Navigate to the aws-configs directory
cd aws-configs/

# Create a zip file with the Lambda function and local .env
zip -q lambda-auth.zip lambda-auth.js .env

# Wait 10 seconds for IAM role to propagate
sleep 10

# Create Lambda function with --publish flag (creates Version 1)
aws lambda create-function \
  --function-name igv-web-basic-auth \
  --region us-east-1 \
  --runtime nodejs18.x \
  --role arn:aws:iam::$(aws sts get-caller-identity --query Account --output text):role/lambda-edge-execution-role \
  --handler lambda-auth.handler \
  --zip-file fileb://lambda-auth.zip \
  --timeout 5 \
  --memory-size 128 \
  --description "Basic Auth for IGV-Web CloudFront Distribution" \
  --publish
```

**📝 Important**: Save the **Lambda Function ARN** with version from the output:
```
"FunctionArn": "arn:aws:lambda:us-east-1:YOUR_AWS_ACCOUNT_ID:function:igv-web-basic-auth:1"
```

Note that the ARN ends with `:1` - this is the **published version number** required for Lambda@Edge.

### 2.3 Verify Lambda Function

```bash
# Verify the function was created
aws lambda get-function \
  --function-name igv-web-basic-auth \
  --region us-east-1 \
  --query 'Configuration.[FunctionName,Runtime,Version]' \
  --output table
```

## Phase 2 - Step 3: Associate Lambda@Edge with CloudFront

### 3.1 Check CloudFront Distribution Status

Before updating, ensure your distribution from Phase 1 is fully deployed:

```bash
# Check distribution status
aws cloudfront get-distribution \
  --id ${DISTRIBUTION_ID} \
  --query 'Distribution.Status' \
  --output text
```

**Wait until status shows**: `Deployed`

### 3.2 Get Current Distribution Configuration

```bash
# Download current distribution config
aws cloudfront get-distribution-config \
  --id ${DISTRIBUTION_ID} > /tmp/cf-config.json

# Extract ETag for update
cat /tmp/cf-config.json | jq -r '.ETag' > /tmp/cf-etag.txt

# Extract distribution configuration
cat /tmp/cf-config.json | jq '.DistributionConfig' > /tmp/cf-dist-config.json

# Verify ETag
echo "Current ETag: $(cat /tmp/cf-etag.txt)"
```

### 3.3 Add Lambda@Edge to Configuration

Update the distribution configuration to add Lambda@Edge authentication:

```bash
# Add Lambda@Edge function to default cache behavior
cat /tmp/cf-dist-config.json | jq '.DefaultCacheBehavior.LambdaFunctionAssociations = {
  "Quantity": 1,
  "Items": [{
    "LambdaFunctionARN": "arn:aws:lambda:us-east-1:YOUR_ACCOUNT_ID:function:igv-web-basic-auth:1",
    "EventType": "viewer-request",
    "IncludeBody": false
  }]
}' > /tmp/cf-dist-config-updated.json
```

**✏️ Important**: Replace `YOUR_ACCOUNT_ID` with your AWS account ID, or use the full ARN from Step 2.2.

### 3.4 Update CloudFront Distribution

```bash
# Apply the updated configuration
aws cloudfront update-distribution \
  --id ${DISTRIBUTION_ID} \
  --distribution-config file:///tmp/cf-dist-config-updated.json \
  --if-match $(cat /tmp/cf-etag.txt) \
  --query 'Distribution.[Id,Status,DomainName]' \
  --output table
```

**Expected Output**:
```
-----------------------------------
|       UpdateDistribution        |
+---------------------------------+
|  YOUR_DISTRIBUTION_ID           |
|  InProgress                     |
|  dXXXXXXXXXX.cloudfront.net     |
+---------------------------------+
```

**⏱️ Wait Time**: 5-15 minutes for Lambda@Edge to propagate to all CloudFront edge locations worldwide.

## Phase 2 - Step 4: Test Password Protection

### 4.1 Monitor Distribution Deployment

Check the deployment status periodically:

```bash
# Check distribution status
aws cloudfront get-distribution \
  --id ${DISTRIBUTION_ID} \
  --query 'Distribution.Status' \
  --output text

# Expected output after 5-15 minutes: "Deployed"
```

**⏱️ Wait until the status changes from `InProgress` to `Deployed` before testing.**

### 4.2 Test Authentication via Command Line

Once deployed, test the authentication:

```bash
# Get your CloudFront domain name
CLOUDFRONT_DOMAIN=$(aws cloudfront get-distribution \
  --id ${DISTRIBUTION_ID} \
  --query 'Distribution.DomainName' \
  --output text)

echo "Testing: https://${CLOUDFRONT_DOMAIN}"

# Test 1: Without credentials (should return 401 Unauthorized)
echo -e "\n=== Test 1: No credentials (expect 401) ==="
curl -I https://${CLOUDFRONT_DOMAIN}

# Test 2: With correct credentials (should return 200 OK)
echo -e "\n=== Test 2: With credentials (expect 200) ==="
curl -I -u YOUR_USERNAME:YOUR_SECURE_PASSWORD https://${CLOUDFRONT_DOMAIN}
```

**Expected Results**:
- **Test 1** (no auth): `HTTP/2 401` with `www-authenticate: Basic realm="IGV Web Application - Protected Access"`
- **Test 2** (with auth): `HTTP/2 200` with successful response

### 4.3 Test in Browser

1. Open your CloudFront URL in a web browser:
   ```
   https://YOUR_CLOUDFRONT_DOMAIN
   ```

2. **You should see a Basic Authentication prompt**:
   - Browser will display: "Authentication Required" or "Sign in"
   - Shows realm: "IGV Web Application - Protected Access"

3. **Enter credentials**:
   - **Username**: (the value you set in `aws-configs/.env`)
   - **Password**: (the value you set in `aws-configs/.env`)

4. **Application loads**: After successful authentication, the IGV-Web application should load normally

### 4.4 Test Different Scenarios

```bash
# Test with wrong password (expect 401)
curl -I -u YOUR_USERNAME:WrongPassword https://${CLOUDFRONT_DOMAIN}

# Test with wrong username (expect 401)
curl -I -u wronguser:YOUR_SECURE_PASSWORD https://${CLOUDFRONT_DOMAIN}

# Test with authentication header directly (expect 200)
AUTH_HEADER=$(echo -n "YOUR_USERNAME:YOUR_SECURE_PASSWORD" | base64)
curl -I -H "Authorization: Basic ${AUTH_HEADER}" https://${CLOUDFRONT_DOMAIN}
```

## Phase 2 - Step 5: Troubleshooting Phase 2

**Issue: No authentication prompt appears**
- **Wait 10-15 minutes** for Lambda@Edge to propagate to all edge locations
- Check Lambda function is published (not using $LATEST):
  ```bash
  aws lambda list-versions-by-function \
    --function-name igv-web-basic-auth \
    --region us-east-1
  ```
- Verify Function ARN includes version number (`:1` at the end) in CloudFront configuration
- Clear browser cache and cookies
- Try incognito/private browsing mode
- Test from different geographic location (Lambda@Edge deploys to edges globally)

**Issue: Authentication prompt appears but always fails**
- Verify `aws-configs/.env` (or the environment variables you packaged) matches what you're entering
- Check for typos in username/password (case-sensitive!)
- Verify Lambda function code deployed correctly:
  ```bash
  aws lambda get-function \
    --function-name igv-web-basic-auth \
    --region us-east-1 \
    --query 'Code.Location'
  ```
- Check CloudWatch Logs in the AWS region closest to your location:
  ```bash
  # Lambda@Edge logs appear in the nearest edge location
  aws logs describe-log-groups \
    --log-group-name-prefix "/aws/lambda/us-east-1.igv-web-basic-auth" \
    --region us-east-1
  ```

**Issue: 503 Service Unavailable or 504 Gateway Timeout**
- Check Lambda function execution role has proper permissions:
  ```bash
  aws iam get-role \
    --role-name lambda-edge-execution-role \
    --query 'Role.AssumeRolePolicyDocument'
  ```
- Verify Lambda function timeout is reasonable (5 seconds is sufficient)
- Check Lambda function has no syntax errors:
  ```bash
  aws lambda invoke \
    --function-name igv-web-basic-auth:1 \
    --region us-east-1 \
    --payload '{"Records":[{"cf":{"request":{"headers":{}}}}]}' \
    /tmp/lambda-test-output.json
  ```
- Review CloudWatch Logs for error details

**Issue: Distribution update fails with "InvalidLambdaFunctionAssociation"**
- Ensure you're using a **published version** (`:1`, `:2`, etc.) not `$LATEST`
- Verify Lambda function is in **us-east-1** region
- Check Lambda execution role has trust relationship with `edgelambda.amazonaws.com`

**Issue: 403 Forbidden instead of 401 Unauthorized**
- Lambda@Edge may not be associated correctly with CloudFront
- Verify in CloudFront Console → Behaviors → Edit → Function associations
- Check ETag was correct when updating distribution (use `--if-match`)

## Phase 2 - Step 6: Monitor and Maintain

### 6.1 View Lambda@Edge Logs

Lambda@Edge logs appear in CloudWatch Logs in the AWS region closest to where the function executed:

```bash
# List log groups (in the region you're accessing from)
aws logs describe-log-groups \
  --log-group-name-prefix "/aws/lambda/us-east-1.igv-web-basic-auth" \
  --region us-east-1
```

### 6.2 Update Credentials

To rotate the password:

```bash
# 1. Edit the environment file (still ignored by git)
cd aws-configs/
code .env  # update BASIC_AUTH_USER / BASIC_AUTH_PASSWORD

# 2. Package the updated code and env file
zip -q lambda-auth.zip lambda-auth.js .env

# 3. Update Lambda function
aws lambda update-function-code \
  --function-name igv-web-basic-auth \
  --region us-east-1 \
  --zip-file fileb://lambda-auth.zip

# 4. Publish new version
aws lambda publish-version \
  --function-name igv-web-basic-auth \
  --region us-east-1 \
  --description "Updated credentials"

# 5. Note the new version ARN (e.g., :2)
# 6. Update CloudFront distribution with new version ARN (repeat Step 3)
# 7. Wait 10-15 minutes for propagation
```

## Phase 2 - Step 7: Secure S3 Bucket (Lock Down Direct Access)

After adding password protection, you need to ensure users cannot bypass authentication by accessing S3 directly. By default, the S3 bucket is publicly accessible, which means anyone can access files via the S3 URL:

```
https://YOUR_BUCKET_NAME.s3.YOUR_AWS_REGION.amazonaws.com/index.html  ← BYPASSES PASSWORD!
```

To prevent this, implement **CloudFront Origin Access Control (OAC)** to restrict S3 access to CloudFront only.

### 7.1 Create Origin Access Control

```bash
# Create OAC for S3 bucket
aws cloudfront create-origin-access-control \
  --origin-access-control-config '{
    "Name": "igv-web-oac",
    "Description": "OAC for IGV Web S3 bucket",
    "SigningProtocol": "sigv4",
    "SigningBehavior": "always",
    "OriginAccessControlOriginType": "s3"
  }'
```

**Save the OAC ID** from the output (e.g., `E2JPOQ5828LC2P`).

### 7.2 Update CloudFront Distribution to Use OAC

```bash
# Set OAC ID from previous step
export OAC_ID="E2JPOQ5828LC2P"  # Replace with your actual OAC ID

# Get current distribution config
aws cloudfront get-distribution-config \
  --id ${DISTRIBUTION_ID} > /tmp/cf-config-oac.json

# Extract ETag
cat /tmp/cf-config-oac.json | jq -r '.ETag' > /tmp/cf-etag-oac.txt

# Update configuration: Remove CustomOriginConfig, add OAC
cat /tmp/cf-config-oac.json | jq '.DistributionConfig | 
  del(.Origins.Items[0].CustomOriginConfig) | 
  .Origins.Items[0].S3OriginConfig = {"OriginAccessIdentity": ""} | 
  .Origins.Items[0].OriginAccessControlId = "'$OAC_ID'"' > /tmp/cf-dist-config-oac.json

# Apply the update
aws cloudfront update-distribution \
  --id ${DISTRIBUTION_ID} \
  --distribution-config file:///tmp/cf-dist-config-oac.json \
  --if-match $(cat /tmp/cf-etag-oac.txt)
```

### 7.3 Update S3 Bucket Policy (CloudFront-Only Access)

Replace the public bucket policy with one that only allows CloudFront:

```bash
# Create new bucket policy for CloudFront-only access
cat > /tmp/bucket-policy-oac.json << EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowCloudFrontServicePrincipal",
      "Effect": "Allow",
      "Principal": {
        "Service": "cloudfront.amazonaws.com"
      },
      "Action": "s3:GetObject",
      "Resource": "arn:aws:s3:::${BUCKET_NAME}/*",
      "Condition": {
        "StringEquals": {
          "AWS:SourceArn": "arn:aws:cloudfront::$(aws sts get-caller-identity --query Account --output text):distribution/${DISTRIBUTION_ID}"
        }
      }
    }
  ]
}
EOF

# Apply the new policy
aws s3api put-bucket-policy \
  --bucket ${BUCKET_NAME} \
  --policy file:///tmp/bucket-policy-oac.json
```

### 7.4 Verify S3 Direct Access is Blocked

Wait 5-10 minutes for CloudFront to update, then test:

```bash
# Test 1: Direct S3 access should be blocked (expect 403)
curl -I https://${BUCKET_NAME}.s3.${REGION}.amazonaws.com/index.html

# Test 2: CloudFront access should work with password (expect 401, then 200 with auth)
curl -I https://$(aws cloudfront get-distribution --id ${DISTRIBUTION_ID} --query 'Distribution.DomainName' --output text)
```

**Expected Results**:
- **Direct S3 URL**: `HTTP/1.1 403 Forbidden` ✅
- **CloudFront URL** (no auth): `HTTP/2 401` ✅
- **CloudFront URL** (with auth): `HTTP/2 200` ✅

### 7.5 Security Validation Checklist

✅ **Direct S3 access blocked**: `https://YOUR_BUCKET_NAME.s3.YOUR_AWS_REGION.amazonaws.com/index.html` → 403 Forbidden
✅ **CloudFront requires password**: `https://YOUR_CLOUDFRONT_DOMAIN` → 401 Unauthorized
✅ **Password authentication works**: Correct credentials → 200 OK and application loads
✅ **No backdoor access**: All requests must go through CloudFront with Lambda@Edge authentication

**🔒 Your application is now fully secure!** Users cannot bypass authentication by accessing S3 directly.

---

# Additional Configuration

## Update Application Files

When you need to update the application after deployment:

```bash
# Sync new files to S3
aws s3 sync . s3://${BUCKET_NAME}/ \
  --exclude ".git/*" \
  --exclude "node_modules/*" \
  --exclude "*.md" \
  --exclude "docs/*" \
  --delete

# Invalidate CloudFront cache
aws cloudfront create-invalidation \
  --distribution-id ${DISTRIBUTION_ID} \
  --paths "/*"
```

Or use the deployment script:

```bash
./deploy.sh
```

## Configure Custom Domain (Optional)

### Step 1: Request SSL Certificate

```bash
# Request certificate in us-east-1 (required for CloudFront)
aws acm request-certificate \
  --domain-name igv.yourdomain.com \
  --validation-method DNS \
  --region us-east-1
```

### Step 2: Validate Certificate

1. Go to **ACM Console** in us-east-1
2. Click on your certificate
3. Add the CNAME records to your DNS provider
4. Wait for validation to complete

### Step 3: Add to CloudFront

1. In CloudFront distribution settings:
   - **Alternate domain names (CNAMEs)**: Add `igv.yourdomain.com`
   - **Custom SSL certificate**: Select your ACM certificate
2. Save changes

### Step 4: Create DNS Record

In your DNS provider (or Route 53):

- Type: **CNAME** (or A-Alias for Route 53)
- Name: `igv`
- Value: Your CloudFront domain (e.g., `d1234567890.cloudfront.net`)

---

# Security Best Practices

1. **Use Strong Passwords**: The example credentials are for demonstration only
2. **Rotate Credentials**: Change passwords regularly
3. **Use AWS Secrets Manager**: Store credentials securely instead of hardcoding:
   ```javascript
   const AWS = require('aws-sdk');
   const secretsManager = new AWS.SecretsManager({region: 'us-east-1'});
   // Fetch credentials from Secrets Manager
   ```
4. **Enable CloudFront Logging**: Monitor access patterns
5. **Consider Cognito**: For multiple users, use Amazon Cognito instead of Basic Auth
6. **Restrict S3 Access**: Use CloudFront Origin Access Identity (OAI) instead of public bucket
7. **Enable WAF**: Add AWS WAF for additional protection against attacks
8. **HTTPS Only**: Always enforce HTTPS
9. **Regular Updates**: Keep Lambda runtime updated

---

# Cost Estimation

Typical monthly costs for this setup:

**Phase 1 (No Auth):**
- S3 Storage: ~$0.023/GB
- S3 Data Transfer to CloudFront: Free
- CloudFront: ~$0.085/GB (first 10 TB)
- CloudFront Requests: ~$0.0075 per 10,000 requests

**Phase 2 (With Auth):**
- All Phase 1 costs, plus:
- Lambda@Edge Requests: ~$0.60 per 1 million requests
- Lambda@Edge Compute: ~$0.00005001 per GB-second

**Example** (low traffic: <10 GB, <100K requests/month):
- Phase 1: $2-5/month
- Phase 2: $5-15/month

---

# Quick Reference Commands

```bash
# Set environment variables (replace with your actual values)
export BUCKET_NAME="YOUR_BUCKET_NAME"
export DISTRIBUTION_ID="YOUR_DISTRIBUTION_ID"
export REGION="us-east-1"

# Deploy/Update files
./deploy.sh

# Or manually:
aws s3 sync . s3://${BUCKET_NAME}/ --exclude ".git/*" --delete
aws cloudfront create-invalidation --distribution-id ${DISTRIBUTION_ID} --paths "/*"

# Check CloudFront status
aws cloudfront get-distribution --id ${DISTRIBUTION_ID} --query 'Distribution.Status'

# Publish new Lambda version
aws lambda publish-version --function-name igv-web-basic-auth --region us-east-1

# View CloudFront logs
aws cloudfront list-distributions --query 'DistributionList.Items[*].[Id,DomainName]'
```

---

# Troubleshooting Summary

| Issue | Phase | Solution |
|-------|-------|----------|
| 403 Forbidden | 1 | Check S3 bucket policy and Block Public Access settings |
| Files not updating | 1, 2 | Create CloudFront invalidation |
| No auth prompt | 2 | Wait 15 min, verify Lambda published version with ARN |
| Auth always fails | 2 | Check credentials match, review CloudWatch Logs |
| CORS errors | 1, 2 | Add CORS configuration to S3 bucket |
| Slow loading | 1, 2 | Check CloudFront cache settings, verify MIME types |

---

# Additional Resources

- [AWS S3 Static Website Hosting](https://docs.aws.amazon.com/AmazonS3/latest/userguide/WebsiteHosting.html)
- [CloudFront with Lambda@Edge](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/lambda-at-the-edge.html)
- [Lambda@Edge Example Functions](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/lambda-examples.html)
- [Basic Auth with Lambda@Edge Tutorial](https://aws.amazon.com/blogs/networking-and-content-delivery/authorizationedge-using-cookies-protect-your-amazon-cloudfront-content-from-being-downloaded-by-unauthenticated-users/)

---

# Summary

✅ **Phase 1**: Deploy to S3 + CloudFront without auth → Test everything works  
✅ **Phase 2**: Add Lambda@Edge for password protection → Secure your deployment

This two-phase approach ensures you catch any configuration issues before adding the complexity of authentication.


```json
{
  "CallerReference": "igv-web-distribution-2026",
  "Comment": "IGV Web Application with Password Protection",
  "Enabled": true,
  "Origins": {
    "Quantity": 1,
    "Items": [
      {
        "Id": "S3-igv-web",
        "DomainName": "YOUR_BUCKET_NAME.s3.YOUR_AWS_REGION.amazonaws.com",
        "S3OriginConfig": {
          "OriginAccessIdentity": ""
        }
      }
    ]
  },
  "DefaultCacheBehavior": {
    "TargetOriginId": "S3-igv-web",
    "ViewerProtocolPolicy": "redirect-to-https",
    "AllowedMethods": {
      "Quantity": 2,
      "Items": ["GET", "HEAD"],
      "CachedMethods": {
        "Quantity": 2,
        "Items": ["GET", "HEAD"]
      }
    },
    "ForwardedValues": {
      "QueryString": true,
      "Cookies": {
        "Forward": "none"
      },
      "Headers": {
        "Quantity": 1,
        "Items": ["Authorization"]
      }
    },
    "MinTTL": 0,
    "DefaultTTL": 86400,
    "MaxTTL": 31536000,
    "Compress": true,
    "LambdaFunctionAssociations": {
      "Quantity": 1,
      "Items": [
        {
          "LambdaFunctionARN": "arn:aws:lambda:us-east-1:YOUR_ACCOUNT:function:igv-web-basic-auth:1",
          "EventType": "viewer-request"
        }
      ]
    }
  },
  "DefaultRootObject": "index.html",
  "PriceClass": "PriceClass_100"
}
```

**Important**: Replace the Lambda ARN with your actual function ARN from Step 3.3.

### 4.2 Create Distribution via AWS Console (Recommended)

1. Go to CloudFront Console
2. Click "Create Distribution"
3. **Origin Settings:**
   - Origin domain: Select your S3 bucket
   - Origin path: (leave empty)
   - Name: S3-igv-web
   - Origin access: Public

4. **Default Cache Behavior:**
   - Viewer protocol policy: Redirect HTTP to HTTPS
   - Allowed HTTP methods: GET, HEAD
   - Cache key and origin requests: Cache policy and origin request policy (recommended)
   - Cache policy: CachingOptimized
   - Compress objects automatically: Yes
   - **Function associations:**
     - Viewer request: Lambda@Edge (select your function ARN)

5. **Settings:**
   - Price class: Use Only North America and Europe (or choose based on your needs)
   - Alternate domain name (CNAME): (add if you have a custom domain)
   - Custom SSL certificate: (select if using custom domain)
   - Default root object: `index.html`

6. Click "Create Distribution"

## Step 5: Configure Custom Error Responses (Optional)

To handle SPA routing properly:

1. In CloudFront Console, select your distribution
2. Go to "Error Pages" tab
3. Create custom error response:
   - HTTP error code: 403
   - Customize error response: Yes
   - Response page path: /index.html
   - HTTP response code: 200

## Step 6: Test the Deployment

### 6.1 Get CloudFront Domain

```bash
# List distributions
aws cloudfront list-distributions --query 'DistributionList.Items[*].[Id,DomainName,Comment]' --output table
```

Note your distribution domain (e.g., `d1234567890.cloudfront.net`)

### 6.2 Test Authentication

```bash
# Test without credentials (should get 401)
curl -I https://d1234567890.cloudfront.net

# Test with credentials (should get 200)
curl -I -u igvuser:ChangeThisPassword123! https://d1234567890.cloudfront.net
```

### 6.3 Access in Browser

1. Open your CloudFront URL in a browser
2. You should see a Basic Auth prompt
3. Enter username and password
4. The IGV-Web application should load

## Step 7: Update Application Files

When you need to update the application:

```bash
# Sync new files to S3
aws s3 sync . s3://${BUCKET_NAME}/ \
  --exclude ".git/*" \
  --exclude "node_modules/*" \
  --delete

# Invalidate CloudFront cache
DISTRIBUTION_ID="YOUR_DISTRIBUTION_ID"
aws cloudfront create-invalidation \
  --distribution-id ${DISTRIBUTION_ID} \
  --paths "/*"
```

## Step 8: (Optional) Configure Custom Domain

### 8.1 Request SSL Certificate

```bash
# Request certificate in us-east-1 (required for CloudFront)
aws acm request-certificate \
  --domain-name igv.yourdomain.com \
  --validation-method DNS \
  --region us-east-1
```

### 8.2 Add Certificate to CloudFront

1. Validate the certificate via DNS
2. In CloudFront distribution settings:
   - Add alternate domain name: `igv.yourdomain.com`
   - Select custom SSL certificate: Choose your ACM certificate

### 8.3 Create Route 53 Record

```bash
# Create A record alias to CloudFront
aws route53 change-resource-record-sets \
  --hosted-zone-id YOUR_ZONE_ID \
  --change-batch file://route53-change.json
```

`route53-change.json`:
```json
{
  "Changes": [
    {
      "Action": "CREATE",
      "ResourceRecordSet": {
        "Name": "igv.yourdomain.com",
        "Type": "A",
        "AliasTarget": {
          "HostedZoneId": "Z2FDTNDATAQYW2",
          "DNSName": "d1234567890.cloudfront.net",
          "EvaluateTargetHealth": false
        }
      }
    }
  ]
}
```

## Alternative: CloudFront with Cognito (More Secure)

For a more robust authentication system, consider using Amazon Cognito:

1. Create Cognito User Pool
2. Create users in the pool
3. Use Lambda@Edge to validate Cognito tokens
4. Implement login page with Cognito authentication

See AWS documentation for detailed Cognito integration.

## Security Best Practices

1. **Change Default Credentials**: Always use strong, unique passwords
2. **Use Environment Variables**: Store credentials in Lambda environment variables or AWS Secrets Manager
3. **Enable CloudFront Access Logging**: Monitor access patterns
4. **Restrict S3 Bucket Access**: Use CloudFront Origin Access Identity (OAI) instead of public bucket
5. **Enable WAF**: Add AWS WAF rules to CloudFront for additional protection
6. **Regular Updates**: Keep Lambda runtime and dependencies updated
7. **HTTPS Only**: Always enforce HTTPS (redirect HTTP to HTTPS)

## Cost Estimation

Typical monthly costs for this setup:

- **S3 Storage**: $0.023/GB (first 50 TB)
- **S3 Data Transfer**: $0.09/GB out to CloudFront (free)
- **CloudFront**: $0.085/GB (first 10 TB) + $0.0075 per 10,000 requests
- **Lambda@Edge**: $0.60 per million requests + compute time
- **Route 53** (if using custom domain): $0.50/hosted zone + $0.40/million queries

**Example**: For a low-traffic application (< 10 GB transfer, < 100K requests/month):
- Estimated cost: $5-15/month

## Troubleshooting

### Issue: 403 Forbidden

**Solution**: Check S3 bucket policy and CloudFront origin access settings

### Issue: Authentication Not Working

**Solution**: 
- Verify Lambda@Edge function is published and associated with distribution
- Check Lambda function logs in CloudWatch (in the region closest to where you're testing)
- Ensure Lambda has correct IAM role permissions

### Issue: Files Not Updating

**Solution**: Create CloudFront invalidation or wait for cache to expire

### Issue: CORS Errors

**Solution**: Add CORS configuration to S3 bucket:

```bash
aws s3api put-bucket-cors --bucket ${BUCKET_NAME} --cors-configuration file://cors.json
```

`cors.json`:
```json
{
  "CORSRules": [
    {
      "AllowedOrigins": ["*"],
      "AllowedMethods": ["GET", "HEAD"],
      "AllowedHeaders": ["*"],
      "MaxAgeSeconds": 3000
    }
  ]
}
```

## Maintenance Scripts

Create a deployment script `deploy.sh`:

```bash
#!/bin/bash
set -e

BUCKET_NAME="igv-web-skinpo1"
DISTRIBUTION_ID="YOUR_DISTRIBUTION_ID"

echo "Syncing files to S3..."
aws s3 sync . s3://${BUCKET_NAME}/ \
  --exclude ".git/*" \
  --exclude "node_modules/*" \
  --exclude "*.md" \
  --exclude "docs/*" \
  --delete

echo "Creating CloudFront invalidation..."
aws cloudfront create-invalidation \
  --distribution-id ${DISTRIBUTION_ID} \
  --paths "/*"

echo "Deployment complete!"
```

Make it executable:
```bash
chmod +x deploy.sh
```

## Additional Resources

- [AWS S3 Static Website Hosting](https://docs.aws.amazon.com/AmazonS3/latest/userguide/WebsiteHosting.html)
- [CloudFront with Lambda@Edge](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/lambda-at-the-edge.html)
- [Basic Auth with Lambda@Edge Tutorial](https://aws.amazon.com/blogs/networking-and-content-delivery/authorizationedge-using-cookies-protect-your-amazon-cloudfront-content-from-being-downloaded-by-unauthenticated-users/)

## Support

For issues specific to this deployment, please refer to the main README.md or contact your AWS administrator.
