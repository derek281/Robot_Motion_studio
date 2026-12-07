"""Add or verify a model in a trusted local Studio catalog."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from simulation.model import Robot

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('catalog', type=Path)
parser.add_argument('identifier')
parser.add_argument('model', type=Path)
parser.add_argument('--name')
parser.add_argument('--version', default='local')
parser.add_argument('--package', action='append', default=[], metavar='NAME=DIRECTORY')
parser.add_argument('--check', action='store_true', help='Compile without changing the catalog')
args = parser.parse_args()
catalog = json.loads(args.catalog.read_text()) if args.catalog.exists() else {}
if not args.check and args.identifier in catalog:
    parser.error('The catalog already contains this identifier. Edit that entry explicitly.')
entry = {
    'name': args.name or args.identifier, 'version': args.version, 'path': str(args.model.resolve()),
    'package_paths': {name: str(Path(path).resolve()) for name, path in
                      (package.split('=', 1) for package in args.package)},
}
robot = Robot(Path(entry['path']), args.identifier, entry)
print(f'{robot.id}: {robot.model.nbody - 1} links, {len(robot.controls)} editable joints, '
      f'{robot.model.nmesh} meshes, checksum {robot.checksum}')
if not args.check:
    catalog[args.identifier] = entry
    args.catalog.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', dir=args.catalog.parent, delete=False) as fp:
        temp = Path(fp.name)
        json.dump(catalog, fp, indent=2)
        fp.write('\n')
    temp.replace(args.catalog)
