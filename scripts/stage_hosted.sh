#!/usr/bin/env bash
# Assemble the hosted workbench (committed code + the recorded run) into a folder for a container build.
# Usage: scripts/stage_hosted.sh <empty-dir>
set -euo pipefail
stage="${1:?Usage: scripts/stage_hosted.sh <empty-dir>}"
root="$(cd "$(dirname "$0")/.." && pwd)"
cp "$root"/deploy/huggingface/{Dockerfile,README.md} "$root/requirements.txt" "$stage/"
git -C "$root" archive HEAD taskfoundry submission/ai-run | tar -x -C "$stage"
# The finished run the page opens on, without Harbor's host logs (they hold local paths).
rsync -a --exclude .harbor "$root/.agent-run/runs/a1f0c7000042/" "$stage/featured-run/"
if grep -rIlE "AIza[0-9A-Za-z_-]{20,}|gsk_[A-Za-z0-9]{20,}|sk-or-[A-Za-z0-9-]{20,}|GEMINI_API_KEY=." "$stage"; then
  echo "Refusing to deploy: a file above looks like it holds a key." >&2; exit 1
fi
