#!/usr/bin/env bash
# GitHub-hosted Ubuntu and WSL x86-64. Both checks run locally without a token.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ "$(uname -sm)" != "Linux x86_64" ]]; then
  echo "Usa actionlint y zizmor para tu plataforma. Este script requiere Linux x86-64." >&2
  exit 1
fi
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
download_release() {
  local binary=$1 path=$2 digest=$3
  curl --proto '=https' --proto-redir '=https' --fail --silent --show-error --location \
    --retry 3 --max-time 90 "https://github.com/$path" -o "$tmp/$binary.tar.gz"
  echo "$digest  $tmp/$binary.tar.gz" | sha256sum --check --status
  tar -xzf "$tmp/$binary.tar.gz" -C "$tmp" "$binary"
}
download_release actionlint rhysd/actionlint/releases/download/v1.7.12/actionlint_1.7.12_linux_amd64.tar.gz \
  8aca8db96f1b94770f1b0d72b6dddcb1ebb8123cb3712530b08cc387b349a3d8
download_release zizmor zizmorcore/zizmor/releases/download/v1.34.0/zizmor-x86_64-unknown-linux-gnu.tar.gz \
  00033f081cb32597a3b65c1eb127d463fa2ea3a568ff3f0c0a0b7eeb4c0fed50
shopt -s nullglob
workflows=(.github/workflows/*.yml .github/workflows/*.yaml)
(( ${#workflows[@]} > 0 )) || exit 1
"$tmp/actionlint" "${workflows[@]}"
"$tmp/zizmor" --offline --no-progress --persona auditor "${workflows[@]}"
