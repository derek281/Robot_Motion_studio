"""Stage local verified dependencies without modifying the source library."""
import json
from pathlib import Path
import shutil
import sys

source, destination = (Path(path).resolve() for path in sys.argv[1:])
destination.mkdir(parents=True, exist_ok=False)
manifest = json.loads(Path('dependencies/manifests/package_manifest.json').read_text())
wheels = destination / 'wheels'
wheels.mkdir()
for wheel in manifest['wheels']:
    shutil.copy2(source / '02_PYTHON_WHEELS/UBUNTU_AMD64/PY310' / wheel['filename'], wheels)
npm = source / '03_NPM/UBUNTU2204_AMD64/humanoid_dashboard_frontend/cache/_cacache'
shutil.copytree(npm, destination / 'npm/_cacache')
node = source / '03_NODEJS/UBUNTU2204_AMD64/node-v24.20.0-linux-x64.tar.xz'
shutil.copy2(node, destination)
