import logging
import os
import uuid

from fastapi import BackgroundTasks, FastAPI, HTTPException
from pydantic import BaseModel, Field

from app import storage
from app.simulator import simulate

log = logging.getLogger("simforge")
app = FastAPI(title="SimForge", description="Cloud vehicle-simulation job platform")


class VehicleIn(BaseModel):
    mass_kg: float = Field(1500, gt=100, le=40000)
    drag_coeff: float = Field(0.30, gt=0, le=1.5)
    frontal_area_m2: float = Field(2.2, gt=0, le=15)
    rolling_resistance: float = Field(0.012, ge=0, le=0.1)
    max_force_n: float = Field(4000, gt=0)
    max_power_w: float = Field(100_000, gt=0)


class SimulationRequest(BaseModel):
    vehicle: VehicleIn = Field(default_factory=VehicleIn)
    throttle: float = Field(1.0, ge=0, le=1)
    duration_s: float = Field(30, gt=0, le=600)


def run_job(job_id: str, req: dict) -> None:
    try:
        storage.update_status(job_id, "RUNNING")
        result = simulate(req["vehicle"], req["throttle"], req["duration_s"])
        storage.put_result(job_id, result)  # S3 event -> Lambda marks COMPLETED
        if os.getenv("LOCAL_MODE") == "true" or os.getenv("MEMORY_STORE") == "true":  # no Lambda locally: finish inline
            summary = {k: v for k, v in result.items() if k != "trace"}
            storage.update_status(job_id, "COMPLETED", summary=summary)
    except Exception as exc:  # noqa: BLE001
        log.exception("job %s failed", job_id)
        storage.update_status(job_id, "FAILED", error=str(exc))


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.post("/simulations", status_code=202)
def create_simulation(req: SimulationRequest, bg: BackgroundTasks):
    job_id = uuid.uuid4().hex
    payload = req.model_dump()
    storage.create_job(job_id, payload)
    bg.add_task(run_job, job_id, payload)
    return {"job_id": job_id, "status": "QUEUED"}


@app.get("/simulations")
def list_simulations():
    return storage.list_jobs()


@app.get("/simulations/{job_id}")
def get_simulation(job_id: str):
    job = storage.get_job(job_id)
    if not job:
        raise HTTPException(404, "job not found")
    return job


@app.get("/simulations/{job_id}/result")
def get_simulation_result(job_id: str):
    result = storage.get_result(job_id)
    if result is None:
        raise HTTPException(404, "result not available yet")
    return result
