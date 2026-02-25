#!/bin/bash
set -e

# AWS S3 + CloudFront Deployment Script for IGV-Web
# This script syncs files to S3 and invalidates CloudFront cache

# Configuration
# Set these environment variables before running, or they will be prompted interactively:
#   export BUCKET_NAME="your-globally-unique-bucket-name"
#   export DISTRIBUTION_ID="your-cloudfront-distribution-id"   # optional; set after Phase 1 setup
#   export AWS_REGION="us-east-1"  # us-east-1 required if using Lambda@Edge
BUCKET_NAME="${BUCKET_NAME:-}"
DISTRIBUTION_ID="${DISTRIBUTION_ID:-}"
REGION="${AWS_REGION:-us-east-1}"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo "🚀 IGV-Web AWS Deployment Script"
echo "=================================="
echo ""

# Check if AWS CLI is installed
if ! command -v aws &> /dev/null; then
    echo -e "${RED}❌ Error: AWS CLI is not installed${NC}"
    echo "Please install it first: https://aws.amazon.com/cli/"
    exit 1
fi

# Check AWS credentials
if ! aws sts get-caller-identity &> /dev/null; then
    echo -e "${RED}❌ Error: AWS credentials not configured${NC}"
    echo "Please run: aws configure"
    exit 1
fi

echo -e "${GREEN}✓ AWS CLI configured${NC}"
echo ""

# Prompt for bucket name if not set
if [ -z "$BUCKET_NAME" ]; then
    read -p "Enter S3 bucket name: " BUCKET_NAME
fi

# Check if bucket exists
if ! aws s3 ls "s3://${BUCKET_NAME}" &> /dev/null; then
    echo -e "${YELLOW}⚠️  Bucket does not exist. Creating...${NC}"
    aws s3 mb "s3://${BUCKET_NAME}" --region "${REGION}"
    
    # Disable block public access FIRST (before applying policy)
    echo "🔓 Disabling block public access..."
    aws s3api put-public-access-block \
      --bucket "${BUCKET_NAME}" \
      --public-access-block-configuration \
      "BlockPublicAcls=false,IgnorePublicAcls=false,BlockPublicPolicy=false,RestrictPublicBuckets=false"
    
    # Enable static website hosting
    echo "🌐 Enabling static website hosting..."
    aws s3 website "s3://${BUCKET_NAME}" \
      --index-document index.html \
      --error-document index.html
    
    # Create and apply bucket policy
    echo "📋 Configuring bucket policy..."
    cat > /tmp/bucket-policy-temp.json <<EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "PublicReadGetObject",
      "Effect": "Allow",
      "Principal": "*",
      "Action": "s3:GetObject",
      "Resource": "arn:aws:s3:::${BUCKET_NAME}/*"
    }
  ]
}
EOF
    
    aws s3api put-bucket-policy \
      --bucket "${BUCKET_NAME}" \
      --policy file:///tmp/bucket-policy-temp.json
    
    rm -f /tmp/bucket-policy-temp.json
    
    echo -e "${GREEN}✓ Bucket created and configured${NC}"
else
    # Bucket exists - check if it needs configuration
    echo -e "${GREEN}✓ Bucket exists${NC}"
    
    # Try to disable block public access if needed
    echo "🔍 Checking bucket configuration..."
    if ! aws s3api get-bucket-policy --bucket "${BUCKET_NAME}" &> /dev/null; then
        echo "📋 Configuring bucket for public access..."
        
        # Disable block public access
        aws s3api put-public-access-block \
          --bucket "${BUCKET_NAME}" \
          --public-access-block-configuration \
          "BlockPublicAcls=false,IgnorePublicAcls=false,BlockPublicPolicy=false,RestrictPublicBuckets=false" 2>/dev/null || \
          echo -e "${YELLOW}⚠️  Could not modify block public access settings (may need admin permissions)${NC}"
        
        # Apply bucket policy
        cat > /tmp/bucket-policy-temp.json <<EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "PublicReadGetObject",
      "Effect": "Allow",
      "Principal": "*",
      "Action": "s3:GetObject",
      "Resource": "arn:aws:s3:::${BUCKET_NAME}/*"
    }
  ]
}
EOF
        
        aws s3api put-bucket-policy \
          --bucket "${BUCKET_NAME}" \
          --policy file:///tmp/bucket-policy-temp.json 2>/dev/null || \
          echo -e "${YELLOW}⚠️  Could not apply bucket policy (may need admin permissions)${NC}"
        
        rm -f /tmp/bucket-policy-temp.json
    fi
fi

# Sync files to S3
echo "📦 Syncing files to S3..."
aws s3 sync . "s3://${BUCKET_NAME}/" \
  --exclude ".git/*" \
  --exclude ".gitignore" \
  --exclude "node_modules/*" \
  --exclude ".DS_Store" \
  --exclude "docs/*" \
  --exclude "*.md" \
  --exclude "pixi.toml" \
  --exclude "deploy.sh" \
  --exclude ".pixi/*"\
  --delete \
  --cache-control "public, max-age=3600"

echo -e "${GREEN}✓ Files synced to S3${NC}"
echo ""

# Set correct MIME types for special files
echo "🔧 Setting MIME types..."

# JavaScript modules
aws s3 cp "s3://${BUCKET_NAME}/app_bundle-2.3.0.esm.js" \
  "s3://${BUCKET_NAME}/app_bundle-2.3.0.esm.js" \
  --content-type "application/javascript" \
  --metadata-directive REPLACE 2>/dev/null || true

aws s3 cp "s3://${BUCKET_NAME}/app_bundle-2.3.0.esm.min.js" \
  "s3://${BUCKET_NAME}/app_bundle-2.3.0.esm.min.js" \
  --content-type "application/javascript" \
  --metadata-directive REPLACE 2>/dev/null || true

# BigWig files
aws s3 cp "s3://${BUCKET_NAME}/data/" "s3://${BUCKET_NAME}/data/" \
  --recursive --exclude "*" --include "*.bw" \
  --content-type "application/octet-stream" \
  --metadata-directive REPLACE 2>/dev/null || true

echo -e "${GREEN}✓ MIME types configured${NC}"
echo ""

# Check if CloudFront distribution exists, create if not
if [ -z "$DISTRIBUTION_ID" ]; then
    echo "🔍 No CloudFront distribution ID provided. Checking for existing distribution..."
    
    # Try to find existing distribution by comment
    EXISTING_DIST=$(aws cloudfront list-distributions \
      --query "DistributionList.Items[?Comment=='IGV Web Application - Phase 1'].Id" \
      --output text 2>/dev/null || echo "")
    
    if [ -n "$EXISTING_DIST" ]; then
        DISTRIBUTION_ID="$EXISTING_DIST"
        echo -e "${GREEN}✓ Found existing distribution: ${DISTRIBUTION_ID}${NC}"
    else
        echo -e "${YELLOW}⚠️  No existing distribution found. Creating new CloudFront distribution...${NC}"
        
        # Create CloudFront distribution
        CALLER_REF="igv-web-$(date +%s)"
        
        CREATE_OUTPUT=$(aws cloudfront create-distribution \
          --distribution-config "{
            \"CallerReference\": \"${CALLER_REF}\",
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
            \"CustomErrorResponses\": {
              \"Quantity\": 1,
              \"Items\": [{
                \"ErrorCode\": 403,
                \"ResponsePagePath\": \"/index.html\",
                \"ResponseCode\": \"200\",
                \"ErrorCachingMinTTL\": 300
              }]
            },
            \"PriceClass\": \"PriceClass_100\"
          }" 2>&1)
        
        if [ $? -eq 0 ]; then
            DISTRIBUTION_ID=$(echo "$CREATE_OUTPUT" | grep -o '"Id": "[^"]*"' | head -1 | cut -d'"' -f4)
            echo -e "${GREEN}✓ CloudFront distribution created: ${DISTRIBUTION_ID}${NC}"
            echo ""
            echo -e "${YELLOW}📝 IMPORTANT: Save this distribution ID for future deployments:${NC}"
            echo -e "${GREEN}   export DISTRIBUTION_ID=\"${DISTRIBUTION_ID}\"${NC}"
            echo -e "${GREEN}   echo 'export DISTRIBUTION_ID=\"${DISTRIBUTION_ID}\"' >> ~/.bashrc${NC}"
            echo ""
            echo -e "${YELLOW}⏱️  Distribution is being deployed (this takes 5-15 minutes)${NC}"
            echo "   You can check status with:"
            echo "   aws cloudfront get-distribution --id ${DISTRIBUTION_ID} --query 'Distribution.Status'"
        else
            echo -e "${RED}❌ Error creating CloudFront distribution${NC}"
            echo "$CREATE_OUTPUT"
            DISTRIBUTION_ID=""
        fi
    fi
fi

# Invalidate CloudFront cache if distribution ID is available
if [ -n "$DISTRIBUTION_ID" ]; then
    echo "🔄 Invalidating CloudFront cache..."
    INVALIDATION_ID=$(aws cloudfront create-invalidation \
      --distribution-id "${DISTRIBUTION_ID}" \
      --paths "/*" \
      --query 'Invalidation.Id' \
      --output text 2>&1)
    
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✓ Invalidation created: ${INVALIDATION_ID}${NC}"
        echo "Note: Cache invalidation may take several minutes to complete"
    else
        echo -e "${YELLOW}⚠️  Could not create invalidation (distribution may still be deploying)${NC}"
    fi
else
    echo -e "${YELLOW}⚠️  No CloudFront distribution available${NC}"
    echo "To manually create one later, see: docs/AWS_DEPLOYMENT.md"
fi

echo ""
echo "=================================="
echo -e "${GREEN}✅ Deployment complete!${NC}"
echo ""
echo "S3 URL: https://${BUCKET_NAME}.s3.${REGION}.amazonaws.com/index.html"

if [ -n "$DISTRIBUTION_ID" ]; then
    CLOUDFRONT_URL=$(aws cloudfront get-distribution \
      --id "${DISTRIBUTION_ID}" \
      --query 'Distribution.DomainName' \
      --output text)
    echo "CloudFront URL: https://${CLOUDFRONT_URL}"
fi

echo ""
