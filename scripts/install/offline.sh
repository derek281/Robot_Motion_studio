#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
bundle=$(realpath "${1:?pass the extracted offline artifact bundle directory}")
profile=${2:-runtime}
case "$profile" in
  runtime) requirements=requirements-lock.txt ;;
  dev) requirements=requirements-dev-lock.txt ;;
  *) echo 'Choose runtime or dev' >&2; exit 2 ;;
esac
test "$(dpkg --print-architecture)" = amd64
test "$(. /etc/os-release; echo "$VERSION_ID")" = 22.04
grep -qi wsl2 /proc/sys/kernel/osrelease
test "$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])')" = 3.10
command -v npm >/dev/null
test "$(node --version)" = v24.20.0
test "$(npm --version)" = 11.19.0
(cd "$bundle/wheels" && sha256sum -c "$OLDPWD/dependencies/manifests/SHA256SUMS")
python3 scripts/verify/npm-artifacts.py "$bundle/npm"
unset PYTHONPATH
python3 -m venv .venv
.venv/bin/python -m pip --disable-pip-version-check --no-cache-dir install --no-index --only-binary=:all: \
  --require-hashes --find-links "$bundle/wheels" -r "$requirements"
.venv/bin/python -m pip --disable-pip-version-check --no-cache-dir check
cache="$(mktemp -d)"
trap 'rm -rf "$cache"' EXIT
cp -a "$bundle/npm/_cacache" "$cache/"
(cd frontend && npm ci --offline --ignore-scripts --no-audit --no-fund --cache "$cache" && npm run build)
