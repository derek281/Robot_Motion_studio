# Offline installation

Target Ubuntu 22.04 AMD64 under WSL2 with Python 3.10 and python3.10-venv. Node 24.20.0 and npm 11.19.0 are the verified frontend toolchain. The bundle includes the local Node archive for machines missing it. Extract it to a user-owned directory and prepend its bin directory to PATH. ROS, graphics drivers and vendor SDKs are separate from the base Studio installation.

## A. Prepare artifacts

Use the artifact library or assemble a verified wheelhouse matching dependencies/manifests/package_manifest.json and both requirements lockfiles. Do online resolution and downloading only on the connected preparation computer. The npm preparation script fetches lockfile URLs for Linux AMD64. Use all reported files and compare the resulting cache against the lockfile integrity values. See REQUIRED_PACKAGES.md for package rules and host-specific APT staging.

On this workspace the existing local library can be staged with `scripts/verify/package-release.sh /path/to/02_OFFLINE_PACKAGE_LIBRARY`. This copies verified dependency files and source to a compressed archive without changing the original cache. Robot models remain separate local inputs.

## B. Transfer

Transfer the archive and its matching .sha256 file. Run `sha256sum -c urms-0.1.0-jammy-amd64.tar.gz.sha256` in the receiving directory. Extract into the Linux filesystem. Verify local model paths before use.

## C. Install

Record the plan in REQUIRED_PACKAGES.md first. From the extracted root run `scripts/install/offline.sh artifacts runtime`. Choose `dev` to include the regression suite. Capture the output under logs and append the outcome to INSTALL_HISTORY.md and REQUIRED_PACKAGES.md. The script checks wheel and npm integrity before installing and uses only the supplied wheelhouse and cache.

## D. Verify

Launch with `scripts/launch/studio.sh`, open localhost:8765 and select a model. For the development profile run `env -u PYTHONPATH .venv/bin/python -m pytest -q`. With the server already running, run `.venv/bin/python scripts/verify/loopback.py` to measure Asimov command/response latency over local WebSocket transport.
