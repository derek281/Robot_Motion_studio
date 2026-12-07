"""Write hash-pinned lockfiles from previously verified local pip reports."""
import hashlib
import json
from pathlib import Path
import sys
from urllib.parse import unquote, urlsplit

report_paths = dict(zip(('runtime', 'dev'), sys.argv[1:]))
profiles = {}
manifest = {}
for profile, report_path in report_paths.items():
    entries = json.loads(Path(report_path).read_text())['install']
    packages = []
    for entry in entries:
        name, version = (entry['metadata'][key] for key in ('name', 'version'))
        artifact = entry['download_info']
        url = urlsplit(artifact['url'])
        if url.scheme != 'file':
            raise ValueError(f'Unexpected network artifact for {name}')
        path = Path(unquote(url.path))
        digest = artifact['archive_info']['hashes']['sha256']
        checksum = hashlib.sha256()
        with path.open('rb') as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b''):
                checksum.update(block)
        if checksum.hexdigest() != digest:
            raise ValueError(f'Checksum mismatch: {path}')
        package = dict(name=name, version=version, direct=entry['requested'],
                       filename=path.name, local_path=str(path), sha256=digest,
                       official_url=None, manager='pip')
        manifest[name] = package
        packages.append(package)
    profiles[profile] = sorted(packages, key=lambda package: package['name'].lower())
    lock = 'requirements-lock.txt' if profile == 'runtime' else 'requirements-dev-lock.txt'
    Path(lock).write_text(''.join('{name}=={version} --hash=sha256:{sha256}\n'.format(**p) for p in profiles[profile]))

packages = sorted(manifest.values(), key=lambda package: package['name'].lower())
Path('dependencies/manifests/package_manifest.json').write_text(json.dumps(
    {'platform': 'Ubuntu 22.04 AMD64 WSL2 Python 3.10',
     'profiles': {name: [p['name'] for p in values] for name, values in profiles.items()},
     'wheels': packages}, indent=2) + '\n')
Path('dependencies/manifests/SHA256SUMS').write_text(''.join('{sha256}  {filename}\n'.format(**p) for p in packages))
