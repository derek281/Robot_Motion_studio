#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
source_library=$(realpath "${1:?pass the offline package library root}")
output=$(realpath -m "${2:-offline_packages/urms-0.1.0-jammy-amd64.tar.gz}")
mkdir -p "$(dirname "$output")"
test ! -e "$output"
stage="$(mktemp -d)"
trap 'rm -rf "$stage"' EXIT
root="$stage/urms-0.1.0"
mkdir -p "$root/frontend"
cp -a README.md AGENTS.md PROJECT_STATUS.md DEVELOPMENT_PLAN.md REQUIRED_PACKAGES.md INSTALL_HISTORY.md CHANGELOG.md \
  requirements*.txt backend simulation algorithms adapters schemas config robots docs scripts dependencies tests "$root/"
cp -a frontend/index.html frontend/package.json frontend/package-lock.json frontend/public frontend/src "$root/frontend/"
python3 scripts/verify/bundle.py "$source_library" "$root/artifacts"
python3 scripts/verify/npm-artifacts.py "$root/artifacts/npm"
(cd "$root/artifacts/wheels" && sha256sum -c ../../dependencies/manifests/SHA256SUMS)
(cd "$root/artifacts" && echo '2f2c0da162318f0de47665410c7c8c2ed3d36c8f3105de4bbc61176c70a7cbf2  node-v24.20.0-linux-x64.tar.xz' | sha256sum -c)
tar --exclude=__pycache__ -czf "$output" -C "$stage" urms-0.1.0
(cd "$(dirname "$output")" && sha256sum "$(basename "$output")" > "$(basename "$output").sha256")
