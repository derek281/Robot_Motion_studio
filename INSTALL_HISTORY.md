# Installation history

| Date | Phase | Change | Verification |
|---|---|---|---|
| 2026-12-07 | 01 | Environment inspection only | See Phase 01 test report |
| 2026-12-07 | 02 | Installed the hash-pinned offline Python runtime in .venv | logs/python-install.log and logs/python-isolated-check.log |
| 2026-12-07 | 02 | Installed 19 locked frontend packages from the offline npm cache | logs/npm-install.log and frontend/package-lock.json |
| 2026-12-07 | 03 | Added the native URDF geometry converter and hash-pinned test profile from local wheels | logs/python-dev-install.log |
| 2026-12-07 | 10 | Reproduced offline dependency installation and frontend build in a separate bundle extraction | logs/bundle-clean-install.log |
