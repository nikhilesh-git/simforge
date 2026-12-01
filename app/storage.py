"""DynamoDB (job metadata) and S3 (results) access, with an optional in-memory
fallback (MEMORY_STORE=true) for single-container free-tier hosting."""
import copy
import json
import os
import threading
import time
from decimal import Decimal

import boto3

_MEM_LOCK = threading.Lock()
_MEM_JOBS: dict[str, dict] = {}
_MEM_RESULTS: dict[str, dict] = {}


def _use_memory() -> bool:
    return os.getenv("MEMORY_STORE") == "true"


def _kw() -> dict:
    ep = os.getenv("AWS_ENDPOINT_URL")
    return {"endpoint_url": ep} if ep else {}


def _table():
    return boto3.resource("dynamodb", **_kw()).Table(os.environ["JOBS_TABLE"])


def _s3():
    return boto3.client("s3", **_kw())


def _dec(obj):  # DynamoDB rejects floats
    return json.loads(json.dumps(obj), parse_float=Decimal)


def result_key(job_id: str) -> str:
    return f"results/{job_id}.json"


def create_job(job_id: str, request: dict) -> None:
    now = int(time.time())
    item = {
        "job_id": job_id, "status": "QUEUED", "request": request,
        "created_at": now, "updated_at": now,
    }
    if _use_memory():
        with _MEM_LOCK:
            _MEM_JOBS[job_id] = copy.deepcopy(item)
        return
    _table().put_item(Item=_dec(item))


def update_status(job_id: str, status: str, **attrs) -> None:
    now = int(time.time())
    if _use_memory():
        with _MEM_LOCK:
            job = _MEM_JOBS.setdefault(job_id, {"job_id": job_id})
            job["status"] = status
            job["updated_at"] = now
            job.update(copy.deepcopy(attrs))
        return
    names, values = {"#s": "status"}, {":s": status, ":u": now}
    sets = ["#s = :s", "updated_at = :u"]
    for i, (k, v) in enumerate(_dec(attrs).items()):
        names[f"#a{i}"], values[f":a{i}"] = k, v
        sets.append(f"#a{i} = :a{i}")
    _table().update_item(
        Key={"job_id": job_id}, UpdateExpression="SET " + ", ".join(sets),
        ExpressionAttributeNames=names, ExpressionAttributeValues=values,
    )


def get_job(job_id: str):
    if _use_memory():
        with _MEM_LOCK:
            return copy.deepcopy(_MEM_JOBS.get(job_id))
    return _table().get_item(Key={"job_id": job_id}).get("Item")


def list_jobs(limit: int = 20) -> list:
    if _use_memory():
        with _MEM_LOCK:
            return [copy.deepcopy(v) for v in list(_MEM_JOBS.values())[-limit:][::-1]]
    return _table().scan(Limit=limit).get("Items", [])


def put_result(job_id: str, result: dict) -> None:
    if _use_memory():
        with _MEM_LOCK:
            _MEM_RESULTS[job_id] = copy.deepcopy(result)
        return
    # In AWS this PutObject fires the S3 -> Lambda notification
    _s3().put_object(Bucket=os.environ["RESULTS_BUCKET"], Key=result_key(job_id),
                     Body=json.dumps(result).encode(), ContentType="application/json")


def get_result(job_id: str):
    if _use_memory():
        with _MEM_LOCK:
            return copy.deepcopy(_MEM_RESULTS.get(job_id))
    try:
        obj = _s3().get_object(Bucket=os.environ["RESULTS_BUCKET"], Key=result_key(job_id))
    except _s3().exceptions.NoSuchKey:
        return None
    return json.loads(obj["Body"].read())
