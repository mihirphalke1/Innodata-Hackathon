#!/usr/bin/env bash
# Build and deploy the hosted workbench to Google Cloud Run (needs `gcloud auth login` and a billed project).
# One instance only: runs live in that instance's memory, and the cap keeps the cost inside the free tier.
# CPU stays allocated between requests so a factory run keeps going while the page polls.
# gen2 (a full Linux kernel, not gVisor) so pytest output matches the recorded run and replay finds every answer.
# Usage: scripts/deploy_cloud_run.sh <project-id> [region]
set -euo pipefail
project="${1:?Usage: scripts/deploy_cloud_run.sh <project-id> [region]}"
region="${2:-asia-south1}"
stage="$(mktemp -d)"; trap 'rm -rf "$stage"' EXIT
"$(dirname "$0")/stage_hosted.sh" "$stage"
gcloud run deploy taskfoundry --source "$stage" --project "$project" --region "$region" \
  --port 7860 --cpu 4 --memory 4Gi --execution-environment gen2 --no-cpu-throttling --min-instances 0 --max-instances 1 \
  --concurrency 80 --timeout 3600 --allow-unauthenticated --quiet
