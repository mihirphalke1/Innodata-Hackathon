#!/usr/bin/env bash
# Stage and upload the hosted workbench to a Hugging Face Docker Space.
# Usage: scripts/deploy_space.sh <user>/<space>   (needs `hf auth login`)
set -euo pipefail
space="${1:?Usage: scripts/deploy_space.sh <user>/<space>}"
root="$(cd "$(dirname "$0")/.." && pwd)"
stage="$(mktemp -d)"
trap 'rm -rf "$stage"' EXIT
cp "$root"/deploy/huggingface/{Dockerfile,README.md} "$root/requirements.txt" "$stage/"
git -C "$root" archive HEAD taskfoundry submission/ai-run | tar -x -C "$stage"
# The finished run the page opens on, without Harbor's host logs (they hold local paths).
rsync -a --exclude .harbor "$root/.agent-run/runs/a1f0c7000042/" "$stage/featured-run/"
if grep -rIlE "AIza[0-9A-Za-z_-]{20,}|gsk_[A-Za-z0-9]{20,}|sk-or-[A-Za-z0-9-]{20,}|GEMINI_API_KEY=." "$stage"; then
  echo "Refusing to upload: a file above looks like it holds a key." >&2; exit 1
fi
hf repo create "$space" --repo-type space --space-sdk docker --exist-ok >/dev/null
hf upload "$space" "$stage" . --repo-type space --commit-message "Deploy TaskFoundry workbench"
echo "https://huggingface.co/spaces/$space"
