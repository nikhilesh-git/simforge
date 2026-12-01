#!/usr/bin/env bash
set -euo pipefail
export AWS_DEFAULT_REGION="${AWS_DEFAULT_REGION:-ap-south-1}"
awslocal s3api head-bucket --bucket simforge-results >/dev/null 2>&1 \
  || awslocal s3 mb s3://simforge-results
awslocal dynamodb describe-table --table-name simforge-jobs >/dev/null 2>&1 \
  || awslocal dynamodb create-table --table-name simforge-jobs \
       --attribute-definitions AttributeName=job_id,AttributeType=S \
       --key-schema AttributeName=job_id,KeyType=HASH \
       --billing-mode PAY_PER_REQUEST
