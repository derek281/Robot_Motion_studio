#!/usr/bin/env bash
# Run only on an internet-connected preparation computer with npm.
set -euo pipefail
cd "$(dirname "$0")/../.."
cache=$(realpath -m "${1:?pass the destination npm cache}")
node --input-type=module -e '
  import fs from "node:fs";
  for (const p of Object.values(JSON.parse(fs.readFileSync("frontend/package-lock.json")).packages)) {
    if (!p.resolved || p.os && !p.os.includes("linux") || p.cpu && !p.cpu.includes("x64") || p.libc && !p.libc.includes("glibc")) continue;
    console.log(p.resolved);
  }
' | while IFS= read -r url; do
  npm cache add "$url" --cache "$cache" --ignore-scripts --no-audit --no-fund
done
python3 scripts/verify/npm-artifacts.py "$cache"
