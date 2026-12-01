# SimForge: Cloud Vehicle-Simulation Job Platform

A small cloud-native platform where clients submit vehicle-simulation jobs over a REST API.
Jobs run asynchronously, results land in S3, and an S3-triggered Lambda marks them complete in DynamoDB.
Built to demonstrate the stack from KPIT's *Cloud Simulation Platform* internship JD.

```
Client -> FastAPI (ECS Fargate / Kubernetes)
            |-- DynamoDB: job metadata (QUEUED -> RUNNING -> COMPLETED/FAILED)
            '-- S3 results/<job_id>.json --(ObjectCreated)--> Lambda --> DynamoDB COMPLETED
```

The simulator is a point-mass longitudinal vehicle model (drag, rolling resistance, motor force/power limits)
that returns top speed, 0-100 km/h time, distance and energy use.

## JD skill -> where it lives

| JD requirement | Where |
|---|---|
| Python framework, OOP, REST | `app/` (FastAPI, Pydantic validation) |
| Docker | `Dockerfile` (non-root), `docker-compose.yml` |
| Kubernetes | `k8s/` (Deployment w/ probes + rolling update, Service, ConfigMap, HPA, ServiceAccount/IRSA) |
| AWS ECS | `infra/terraform/main.tf` (Fargate cluster, task def, service) |
| AWS DynamoDB / S3 | `app/storage.py`, Terraform |
| AWS Lambda | `lambda_fn/handler.py` + S3 event notification |
| AWS IAM | Least-privilege task, execution and Lambda roles in Terraform |
| Shell / bash | `scripts/deploy.sh` (ECS deploy + auto-rollback), `scripts/smoke_test.sh` |
| CI/CD (GitHub Actions + Jenkins) | `.github/workflows/ci.yml`, `Jenkinsfile` |
| DevOps / IaC | Terraform for all infrastructure |
| Testing | `tests/` (pytest + moto, incl. the full S3 -> Lambda -> DynamoDB flow) |

## Run locally (no AWS account)
```bash
pip install -r requirements-dev.txt && pytest -q      # 9 tests
docker compose up --build                             # API + LocalStack
scripts/smoke_test.sh http://localhost:8000           # submit job, poll to COMPLETED
```
API docs: http://localhost:8000/docs

## Run on Kubernetes (minikube)
```bash
minikube start && minikube addons enable metrics-server
eval $(minikube docker-env) && docker build -t simforge-api:latest .
# point pods at the LocalStack from docker-compose: uncomment the two lines in k8s/configmap.yaml
kubectl apply -k k8s/
kubectl port-forward svc/simforge-api 8000:80 &
scripts/smoke_test.sh http://localhost:8000
kubectl get hpa   # autoscaling on CPU
```
(Remove the IRSA annotation in `k8s/serviceaccount.yaml` for minikube; it only applies on EKS.)

## Deploy free live demo (Render / Koyeb, no AWS account)
Push this repo to GitHub and deploy [render.yaml](render.yaml) on Render (New -> Blueprint) or point Koyeb at `Dockerfile` with `MEMORY_STORE=true` and `LOCAL_MODE=true`. The GitHub Actions `test` job runs free on every push; ECS deployment only runs once you set repo variable `ENABLE_AWS_DEPLOY=true` and secret `AWS_ROLE_ARN`.

## Deploy to AWS
```bash
cd infra/terraform
terraform init
terraform apply -var vpc_id=vpc-xxx -var 'subnet_ids=["subnet-aaa","subnet-bbb"]' -var image=<ecr-uri>:<tag>
```
Note: the first apply needs an image already in ECR. Create the repo first with
`terraform apply -target=aws_ecr_repository.api -var vpc_id=vpc-xxx -var 'subnet_ids=["subnet-aaa","subnet-bbb"]' -var image=placeholder`,
push an image, then apply everything.
After that, CI/CD deploys via `scripts/deploy.sh`. For GitHub Actions, create an IAM role trusted for
GitHub OIDC, store its ARN as the `AWS_ROLE_ARN` secret, and set repo variable `ENABLE_AWS_DEPLOY=true`.

## Status / honesty notes
- Verified: unit and integration tests (moto + in-memory mode), `docker compose` (API + LocalStack), `kubectl kustomize`, bash syntax, YAML syntax.
- Not yet run: minikube/EKS, `terraform apply`, and live GitHub Actions / Jenkins pipelines.
