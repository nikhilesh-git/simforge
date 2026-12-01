"""S3 ObjectCreated trigger: reads the simulation result and marks the job COMPLETED."""
import json
import os
import time
from decimal import Decimal
from urllib.parse import unquote_plus

import boto3


def _kw():
    ep = os.getenv("AWS_ENDPOINT_URL")
    return {"endpoint_url": ep} if ep else {}


def handler(event, context=None):
    s3 = boto3.client("s3", **_kw())
    table = boto3.resource("dynamodb", **_kw()).Table(os.environ["JOBS_TABLE"])
    done = []
    for rec in event["Records"]:
        bucket = rec["s3"]["bucket"]["name"]
        key = unquote_plus(rec["s3"]["object"]["key"])
        job_id = key.rsplit("/", 1)[-1].removesuffix(".json")
        body = json.loads(s3.get_object(Bucket=bucket, Key=key)["Body"].read(),
                          parse_float=Decimal)
        body.pop("trace", None)  # keep DynamoDB item small; full trace stays in S3
        table.update_item(
            Key={"job_id": job_id},
            UpdateExpression="SET #s = :s, summary = :m, updated_at = :u",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={":s": "COMPLETED", ":m": body, ":u": int(time.time())},
        )
        done.append(job_id)
    return {"completed": done}
