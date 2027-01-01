#!/usr/bin/env bash
# Ubuntu / WSL x86-64. Only the scanner is downloaded. Files stay on this machine.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ "$(uname -sm)" != "Linux x86_64" ]]; then
  echo "Este script requiere Linux x86-64. En otros sistemas usa Gitleaks para tu plataforma." >&2
  exit 1
fi
version=8.30.1
checksum=551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
curl --proto '=https' --proto-redir '=https' --fail --silent --show-error --location --retry 3 --max-time 90 \
  "https://github.com/gitleaks/gitleaks/releases/download/v$version/gitleaks_${version}_linux_x64.tar.gz" \
  -o "$tmp/gitleaks.tar.gz"
echo "$checksum  $tmp/gitleaks.tar.gz" | sha256sum --check --status
tar -xzf "$tmp/gitleaks.tar.gz" -C "$tmp" gitleaks
scan=("$tmp/gitleaks" git --redact=100 --no-banner --ignore-gitleaks-allow)
# Only follow the ancestry of HEAD. Other local worktrees can have private branches.
if git rev-parse --verify --quiet HEAD >/dev/null; then
  "${scan[@]}" --log-opts=HEAD .
fi
"${scan[@]}" --pre-commit --staged .
