#!/usr/bin/env bash
# Pull changes from GitHub (origin/main) into this cloud workspace.
# Run this after pushing changes from VS Code to GitHub, to bring them here.
set -euo pipefail

cd "$(dirname "$0")"

echo "Fetching from origin..."
git fetch origin main

echo ""
echo "=== Files changed on GitHub since last sync ==="
git diff --stat HEAD origin/main 2>/dev/null || git diff --stat origin/main

echo ""
read -p "Apply GitHub's versions to local files? [y/N] " confirm
if [[ "$confirm" != "y" && "$confirm" != "Y" ]]; then
    echo "Aborted. No files changed."
    exit 0
fi

# Update all tracked files from origin/main
git checkout origin/main -- .
echo "Done. Local files now match origin/main."

echo ""
echo "NOTE: Untracked files (like .env, local data) are NOT touched."
