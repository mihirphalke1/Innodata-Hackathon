#!/usr/bin/env bash
# Upload the hosted workbench to a Hugging Face Docker Space (needs `hf auth login` and, for Docker Spaces, PRO).
# Usage: scripts/deploy_space.sh <user>/<space>
set -euo pipefail
space="${1:?Usage: scripts/deploy_space.sh <user>/<space>}"
stage="$(mktemp -d)"; trap 'rm -rf "$stage"' EXIT
"$(dirname "$0")/stage_hosted.sh" "$stage"
hf repos create "$space" --repo-type space --space-sdk docker --exist-ok >/dev/null
hf upload "$space" "$stage" . --repo-type space --commit-message "Deploy TaskFoundry workbench"
echo "https://huggingface.co/spaces/$space"
