#!/bin/bash
# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
set -e

echo '=== Building and Pushing Docker Image ==='

export AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
export AWS_REGION=${AWS_REGION:-us-east-1}
export IMAGE_NAME='dapr-agent'
export IMAGE_TAG=${IMAGE_TAG:-v1.0.0}

echo "AWS Account: $AWS_ACCOUNT_ID"
echo "AWS Region: $AWS_REGION"
echo "Image: $IMAGE_NAME:$IMAGE_TAG"

echo ''
echo 'Ensuring ECR repository exists...'
aws ecr describe-repositories --repository-names $IMAGE_NAME --region $AWS_REGION 2>/dev/null || \
  aws ecr create-repository --repository-name $IMAGE_NAME --region $AWS_REGION

# Prefer CodeBuild over local Docker
if aws codebuild batch-get-projects --names agent-build --region $AWS_REGION \
     --query 'projects[0].name' --output text 2>/dev/null | grep -q 'agent-build'; then

    echo ''
    echo 'Using CodeBuild to build and push image...'

    S3_BUCKET="codebuild-agent-source-${AWS_ACCOUNT_ID}"
    aws s3 ls "s3://${S3_BUCKET}" > /dev/null 2>&1 || \
      aws s3api create-bucket --bucket "$S3_BUCKET" --region "$AWS_REGION" > /dev/null 2>&1 || true

    TMPZIP="/tmp/ash-source-$$.zip"
    rm -f "$TMPZIP"
    zip -r "$TMPZIP" agent/ buildspec.yml \
      -x "agent/.venv/*" "agent/.pytest_cache/*" "agent/__pycache__/*" \
      "agent/tests/__pycache__/*" "agent/src/__pycache__/*" "agent/.coverage" > /dev/null
    aws s3 cp "$TMPZIP" "s3://${S3_BUCKET}/source.zip" > /dev/null
    rm -f "$TMPZIP"

    BUILD_ID=$(aws codebuild start-build \
      --project-name agent-build \
      --region $AWS_REGION \
      --environment-variables-override "name=IMAGE_TAG,value=$IMAGE_TAG,type=PLAINTEXT" \
      --query 'build.id' --output text)
    echo "Build started: $BUILD_ID"

    while true; do
        STATUS=$(aws codebuild batch-get-builds --ids "$BUILD_ID" --region $AWS_REGION \
          --query 'builds[0].buildStatus' --output text)
        if [ "$STATUS" != "IN_PROGRESS" ]; then break; fi
        echo "  Building... ($(date +%H:%M:%S))"
        sleep 15
    done

    if [ "$STATUS" = "SUCCEEDED" ]; then
        echo "✓ CodeBuild succeeded"
    else
        echo "✗ CodeBuild failed: $STATUS"
        exit 1
    fi
else
    echo ''
    echo 'Building locally with Docker...'
    if ! docker info > /dev/null 2>&1; then
        echo '✗ Docker not running. Start Docker Desktop or set up CodeBuild project "agent-build".'
        exit 1
    fi
    aws ecr get-login-password --region $AWS_REGION | \
      docker login --username AWS --password-stdin $AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com
    docker build -t $IMAGE_NAME:$IMAGE_TAG agent/
    docker tag $IMAGE_NAME:$IMAGE_TAG \
      $AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/$IMAGE_NAME:$IMAGE_TAG
    docker push $AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/$IMAGE_NAME:$IMAGE_TAG
fi

echo ''
echo "Image URI: $AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/$IMAGE_NAME:$IMAGE_TAG"
echo ''
echo 'Note: All 4 agents (coordinator, classification, sentiment, resolution) use the same image'
echo 'Different entry points are specified in Kubernetes deployment files'
