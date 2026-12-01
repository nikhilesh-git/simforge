#!/usr/bin/env bash
# Deploy a new image to ECS: registers a new task-definition revision, updates the
# service, waits for stability, and rolls back automatically if the deploy fails.
# Usage: CLUSTER=simforge SERVICE=simforge-api IMAGE=<ecr-uri>:<tag> scripts/deploy.sh
set -euo pipefail

: "${CLUSTER:?set CLUSTER}" "${SERVICE:?set SERVICE}" "${IMAGE:?set IMAGE}"
TMP=$(mktemp); trap 'rm -f "$TMP"' EXIT

OLD_TD=$(aws ecs describe-services --cluster "$CLUSTER" --services "$SERVICE" \
  --query 'services[0].taskDefinition' --output text)
echo "Current task definition: $OLD_TD"

aws ecs describe-task-definition --task-definition "$OLD_TD" --query taskDefinition \
  | jq --arg IMG "$IMAGE" '
      del(.taskDefinitionArn, .revision, .status, .requiresAttributes,
          .compatibilities, .registeredAt, .registeredBy)
      | .containerDefinitions[0].image = $IMG' > "$TMP"

NEW_TD=$(aws ecs register-task-definition --cli-input-json "file://$TMP" \
  --query taskDefinition.taskDefinitionArn --output text)
echo "Registered: $NEW_TD"

aws ecs update-service --cluster "$CLUSTER" --service "$SERVICE" --task-definition "$NEW_TD" >/dev/null

if aws ecs wait services-stable --cluster "$CLUSTER" --services "$SERVICE"; then
  echo "Deploy succeeded"
else
  echo "Deploy FAILED - rolling back to $OLD_TD" >&2
  aws ecs update-service --cluster "$CLUSTER" --service "$SERVICE" --task-definition "$OLD_TD" >/dev/null
  exit 1
fi
