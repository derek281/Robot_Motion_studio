# Required packages

Phase 01 inventory, 2026-12-07. Candidates below are provisional. Observed versions describe the current environment and existing dashboard manifests. A release lock and a clean offline installation are pending.

Unless a row specifies otherwise, these records apply to Ubuntu 22.04.5 AMD64 under WSL2. Installation date, original installation log and provenance are unknown for pre-existing software. Artifact URL, filename, storage path, SHA256, download command and offline installation command are pending where absent below. No Phase 01 installation is planned. Verification commands shown were used for inventory or are marked pending.

The local library root is `/mnt/d/01.complete/00.MyProject/robot_project/02_OFFLINE_PACKAGE_LIBRARY`.

| Category | Package, scope and purpose | Required candidate / actual observed | Manager and verification |
|---|---|---|---|
| 1. Windows prerequisites | Windows and browser, required host/UI | Windows 10 Pro x64 per brief, edition/build and browser pending | Host tools, verify Windows build and browser WebGL locally |
| 2. WSL2 prerequisites | Ubuntu userland and WSL kernel, required | Ubuntu 22.04.5 LTS AMD64, WSL2 kernel 5.15.167.4 | Host/WSL, `cat /etc/os-release`, `uname -smr`, `dpkg --print-architecture` |
| 3. Ubuntu APT/DEB | Python runtime and venv, direct dev/runtime | Python 3.10.12, python3.10-venv 3.10.12-1~22.04.18 | dpkg, `python3 --version`, `dpkg-query -W python3.10-venv` |
| 4. Python wheels | FastAPI, Uvicorn, Pydantic, NumPy, SciPy, WebSockets, direct API/numerics candidates | 0.141.1, 0.52.4, 2.13.5, 1.26.4, 1.11.4, 16.1.1 respectively, installed | pip metadata, `python3 -m pip list --format=freeze` |
| 4. Python wheels | Starlette, AnyIO, h11, click, typing_extensions, annotated-doc and annotated-types, observed supporting packages | 1.6.0, 4.14.2, 0.16.0, 8.0.3, 4.16.0, 0.0.5, 0.8.0 respectively, installed. Exact dependency closure and wheel availability pending. | pip metadata |
| 5. Node/npm | Node.js and npm, direct frontend toolchain | 24.20.0 and 11.19.0 installed | Local Node archive candidate, `node --version`, `npm --version` |
| 5. Node/npm | React, React DOM, Three.js, TypeScript, Vite, Vite React plugin, direct frontend candidates | Dashboard lock uses 19.2.8, 19.2.8, 0.185.1, 7.0.2, 8.2.2 and 6.1.1. Dashboard node_modules absent. | npm lock, clean offline cache verification pending |
| 6. ROS 2 | Humble, ros2_control, joint_trajectory_controller and trajectory_msgs, optional runtime integration | Humble present. DEB versions respectively for the three packages are 2.54.0-1jammy.20260612.071949, 2.53.1-1jammy.20260611.085003 and 4.9.1-1jammy.20260605.123343. | APT/dpkg, `dpkg-query -W ros-humble-ros2-control ros-humble-joint-trajectory-controller ros-humble-trajectory-msgs` |
| 7. MuJoCo | Native MuJoCo, direct simulation | 3.10.0 installed and exercised. ROS package manifest for Python runtime pins 3.4.0. | pip, import and run documented smoke test |
| 7. MuJoCo | Browser WASM, dashboard-specific reference | Dashboard locks @mujoco/mujoco 3.12.0, no local dashboard install verified. Omit from proposed Studio baseline with backend-authoritative Three.js. | npm lock |
| 8. Graphics/OpenGL | EGL/GL loaders libegl1 and libgl1, optional for headless backend rendering | Both 1.4.0-1 installed. OSMesa libosmesa6 absent and optional. Browser WebGL qualification pending. | APT/dpkg, `dpkg-query -W libegl1 libgl1 libosmesa6` |
| 9. C/C++ tools | gcc, g++, CMake, optional source/ROS builds | 4:11.2.0-1ubuntu1, 4:11.2.0-1ubuntu1, 3.22.1-1ubuntu1.22.04.2 installed | APT/dpkg, `dpkg-query -W gcc g++ cmake` |
| 10. Manufacturer SDKs | Asimov, Booster and Unitree integrations, optional later | Required versions, availability and licensing pending | Vendor artifacts to be qualified |
| 11. Robot models | Asimov, Booster T2 and Unitree R1/G1/Go1, simulation acceptance inputs | Local candidates found. See test report for geometry and asset issues. Exact versions and redistribution rights pending. | Local model packages, validate with MuJoCo and asset fingerprints |
| 12. Third-party source | Dashboard extraction candidates | Dashboard snapshot recorded in source analysis. Extracted source and licensing manifest pending. | Git |
| 13. Development/testing | Git, pip, pytest, httpx, jsonschema | 2.34.1, 26.2.2, 9.1.1, 0.28.1, 3.2.0 installed. Choose JSON Schema draft and compatible validator before pinning. | Git and pip metadata |
| 14. Optional packages | GLFW and PyOpenGL, rendering diagnostics | 2.10.1 and 3.1.10 installed | pip metadata, renderer smoke test pending |

## Local artifact evidence

The filenames below are relative to the package library. SHA256 values are local observations. Upstream artifact signatures or digests were not checked.

| Local storage path and download filename | SHA256 |
|---|---|
| `03_NODEJS/UBUNTU2204_AMD64/node-v24.20.0-linux-x64.tar.xz` | `2f2c0da162318f0de47665410c7c8c2ed3d36c8f3105de4bbc61176c70a7cbf2` |
| `02_PYTHON_WHEELS/UBUNTU_AMD64/PY310/mujoco-3.10.0-cp310-cp310-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl` | `47a89c371cc171a38eb6c03172aff2f905e54c1261d87b3575a9d77fe3a29a55` |
| `02_PYTHON_WHEELS/UBUNTU_AMD64/PY310/scipy-1.11.4-cp310-cp310-manylinux_2_17_x86_64.manylinux2014_x86_64.whl` | `933baf588daa8dc9a92c20a0be32f56d43faf3d1a60ab11b3f08c356430f6e56` |
| `02_PYTHON_WHEELS/UBUNTU_AMD64/PY310/fastapi-0.141.1-py3-none-any.whl` | `bfb91aa2d334c61cb35ba9a116fc123b3d3df31640b801cf57a7a78ec3f603b3` |

Upstream project references for the hashed artifacts: [Node.js](https://github.com/nodejs/node), [MuJoCo](https://github.com/google-deepmind/mujoco), [SciPy](https://github.com/scipy/scipy), [FastAPI](https://github.com/fastapi/fastapi). Official exact download URLs remain pending verification.

The npm kit at `03_NPM/UBUNTU2204_AMD64/humanoid_dashboard_frontend` has a cache, checksum manifest and lock. Its lock has 129 entries versus 78 in the checked dashboard, with React 19.3.0, Three.js 0.180.0 and Vite 7.3.6. Dashboard equivalents are 19.2.8, 0.185.1 and 8.2.2. Exact Studio cache closure and any missing tarballs are pending baseline selection. The global Python environment reports dependency issues in python-can, Torch, colcon-core and PyNaCl. Use an isolated environment for Studio and leave global packages intact.

## Offline preparation sequence

1. On the connected machine, resolve all selected direct and transitive versions against the target, record URLs and filenames and prepare download scripts for confirmed missing files. Keep DEB sets separate for `UBUNTU2004_ARM64`, `UBUNTU2204_ARM64`, `UBUNTU2404_ARM64` and `UBUNTU2204_AMD64` where applicable. All four directories exist. Package closure and ARM64 support remain unverified.
2. Transfer wheels, npm cache, relevant DEBs/archives and SHA256 manifest. Verify local checksums and architectures.
3. Record the install plan before any installation. Use verified local APT sources, `pip --no-index --find-links`, and `npm ci --offline` against the exact cache. Use Ubuntu 22.04 AMD64 for initial development and testing.
4. Verify versions, imports, dependency closure and build/test results. Immediately append the outcome and log location and synchronize lockfiles and manifests. Keep previous history.

## 15. Complete installation and modification history

| Date | Phase | Event |
|---|---|---|
| 2026-12-07 | 01 | Read-only environment and artifact discovery. No downloads, installations, removals, upgrades or reconfiguration. Initial candidate inventory recorded. |

### Phase 02 offline resolution plan

2026-12-07. Resolve the exact frontend candidates in frontend/package.json from the observed Ubuntu 22.04 AMD64 npm kit. Use only its local cache and a workspace-local copy. Pending operation is offline dependency resolution followed by npm ci only if closure is verified. Resolve Python runtime pins in requirements.txt with pip dry-run, --ignore-installed, --no-index and --only-binary against local PY310 wheels. No Python installation planned until closure is confirmed. Logs under logs/. Candidate provenance and upstream exact digests remain pending.

2026-12-07 Phase 02 result. npm metadata resolution failed in offline-only mode because the cache lacks a React package metadata entry (logs/npm-resolution.log). Python binary dry-run resolved the runtime closure (logs/python-resolution.log). Next planned attempts are lock-seeded npm offline verification and a clean local Python installation from the hash-pinned resolved wheel set. The generated manifest records exact wheel paths, hashes, versions and provenance status. Verify with pip check, imports, and the Studio test suite.

2026-12-07 Phase 02 result. The lock-seeded npm resolution succeeded (logs/npm-lock-seeded.log). Local Python wheel installation completed (logs/python-install.log). The first dependency verification inherited a ROS PYTHONPATH and reported unrelated ROS packages. Rechecking the isolated runtime with PYTHONPATH unset. Frontend installation is planned from the locked local cache after integrity checking all applicable tarballs. Both steps use Linux AMD64.

2026-12-07 Phase 02 result. The isolated Python runtime passes pip check (logs/python-isolated-check.log). The first npm cache integrity check used an incorrect copy layout. It made no install attempt. Corrected the cache path and will verify each applicable locked tarball by digest before npm ci. See logs/npm-missing-artifacts.log and logs/npm-install.log.

2026-12-07 Phase 02 result. All 19 applicable npm tarballs passed local integrity verification and npm ci installed 19 packages with script execution, audit and network disabled (logs/npm-install.log). Exact versions, direct/transitive relationships, resolved artifact URLs and SRI hashes are in frontend/package-lock.json. Frontend build verification follows. No global Python or npm packages were changed.

### Phase 03 asset conversion and verification plan

2026-12-07. Go1 uses COLLADA visuals that MuJoCo does not load directly. Add pycollada 0.9.3 as a direct runtime dependency for URDF COLLADA triangle conversion, preserving the real geometry. Add pytest 9.1.1, httpx 0.28.1 and jsonschema 4.26.0 as direct development dependencies for the regression suite. All four direct Ubuntu AMD64/Python 3.10 wheels were located in PY310. Resolve their transitive closure offline without changing any existing lock entries. Record the hash-pinned artifact plan before installing. Official source/download metadata pending verification.

2026-12-07. The venv bootstrap pip lacks --dry-run. No installation occurred in that attempt. Use the already-installed system pip 26.2.2 for offline artifact resolution only and retain the venv pip for hash-checked installation.

2026-12-07 Phase 03 plan verified. Offline resolution found the full runtime and development closure, keeping every prior locked version. Exact direct and transitive pins, local wheel filenames and SHA256 values are in requirements-lock.txt, requirements-dev-lock.txt and dependencies/manifests/. Wheel hashes passed verification before installation. Install the development profile into the local Studio venv with --require-hashes --no-index --only-binary=:all:, then verify with isolated pip check and the regression suite. Logs are logs/python-dev-resolved.log and logs/python-dev-install.log.

2026-12-07 Phase 03 result. Installed the hash-pinned development profile using local PY310 wheels. The isolated environment passed pip check (logs/python-dev-install.log). This added pycollada and test tools plus their resolved local dependencies. Prior runtime pins were retained. No system packages changed.

### Phase 10 clean install verification plan

2026-12-07. Reinstall the unchanged hash-pinned development profile and the already verified 19 locked npm packages into a temporary extraction of the release bundle. Installation uses local files only. Record output in logs/bundle-clean-install.log. No package changes are expected in the active workspace.

2026-12-07 Phase 10 result. A fresh Ubuntu 22.04 AMD64 WSL2 bundle extraction installed the development profile from its wheels and npm cache, passed pip check and built the frontend. See logs/bundle-clean-install.log. The active environment was unchanged by this verification.
