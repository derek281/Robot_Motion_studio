"""Verify npm lock artifacts for Linux AMD64/glibc before offline installation."""
import base64
import hashlib
import json
from pathlib import Path
import sys

cache = Path(sys.argv[1]) / '_cacache/content-v2'
lock = json.loads(Path('frontend/package-lock.json').read_text())['packages']
missing = []
for name, package in lock.items():
    if not name or any(
        key in package and value not in package[key]
        for key, value in [('os', 'linux'), ('cpu', 'x64'), ('libc', 'glibc')]
    ):
        continue
    algorithm, encoded = package['integrity'].split('-', 1)
    digest = base64.b64decode(encoded).hex()
    artifact = cache / algorithm / digest[:2] / digest[2:4] / digest[4:]
    if not artifact.is_file() or hashlib.new(algorithm, artifact.read_bytes()).hexdigest() != digest:
        missing.append(package['resolved'])
print('\n'.join(missing), end='\n' if missing else '')
sys.exit(bool(missing))
