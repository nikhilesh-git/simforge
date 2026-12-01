import os
import sys

import boto3
import pytest
from moto import mock_aws

os.environ.pop("AWS_ENDPOINT_URL", None)
os.environ.update(AWS_ACCESS_KEY_ID="test", AWS_SECRET_ACCESS_KEY="test",
                  AWS_DEFAULT_REGION="ap-south-1", JOBS_TABLE="jobs-test",
                  RESULTS_BUCKET="results-test")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lambda_fn"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


@pytest.fixture
def aws():
    with mock_aws():
        boto3.resource("dynamodb").create_table(
            TableName="jobs-test", BillingMode="PAY_PER_REQUEST",
            KeySchema=[{"AttributeName": "job_id", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "job_id", "AttributeType": "S"}])
        boto3.client("s3").create_bucket(
            Bucket="results-test",
            CreateBucketConfiguration={"LocationConstraint": "ap-south-1"})
        yield
